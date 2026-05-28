"""Local source ingestion for Milestone 3."""

from __future__ import annotations

import shutil
import time
from dataclasses import asdict, dataclass, replace
import json
from json import JSONDecodeError
from pathlib import Path

from marketing_agentic_rag_os.config import RuntimeConfig, canonical_embedding_space, validate_embedding_runtime
from marketing_agentic_rag_os.core.hashes import content_hash, file_content_hash
from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.core.models import AgentRun, Asset, Chunk, Source, ToolCallLog
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.core.timestamps import utc_now
from marketing_agentic_rag_os.core.vector_store import LanceDBVectorStore
from marketing_agentic_rag_os.embeddings import EmbeddingProvider, FakeEmbeddingProvider, GeminiEmbeddingProvider
from marketing_agentic_rag_os.rag.chunking import (
    MarketingChunk,
    chunk_html_source,
    chunk_json_source,
    chunk_markdown_source,
    chunk_text_source,
)


SUPPORTED_SUFFIXES = {".txt", ".md", ".markdown", ".html", ".htm", ".json"}
DPRO_WRAPPER_KEYS = {"creatives", "items", "data", "results", "result", "content", "pages"}
DPRO_CREATIVE_KEYS = {
    "ad_all_sentence",
    "ad_sentence",
    "ad_start_sentence",
    "catch_copy",
    "headline",
    "transition_url",
    "cost",
    "cost_difference",
    "advertiser_name",
    "product_name",
    "genre_name",
    "media_refs",
    "play_count_difference",
    "digg_count_difference",
}


@dataclass(frozen=True)
class IngestionResult:
    source_id: str
    project_id: str
    product_id: str
    source_type: str
    locator: str
    raw_path: str
    content_hash: str
    created_source: bool
    duplicate_source: bool
    chunk_ids: list[str]
    chunk_count: int
    skipped_duplicate_chunk_count: int
    embedding_provider: str
    embedding_model: str
    embedding_dim: int
    asset_id: str | None = None


def ingest_local_file(
    *,
    project_id: str,
    product_id: str,
    path: str | Path,
    domain: str | None = None,
    ownership: str = "owned",
    modality: str | None = None,
    asset_type: str | None = None,
    usage_hint: str | None = None,
    reuse_permission: str | None = None,
    metadata_path: str | Path | None = None,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    vector_store: LanceDBVectorStore | None = None,
    embedding_provider: EmbeddingProvider | None = None,
) -> IngestionResult:
    runtime_config = config or RuntimeConfig.from_env()
    validate_embedding_runtime(runtime_config, operation="ingest_sources")
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    vectors = vector_store or LanceDBVectorStore(runtime_config)
    provider = embedding_provider or _embedding_provider_from_config(runtime_config)

    try:
        result = _ingest_local_file(
            project_id=project_id,
            product_id=product_id,
            path=Path(path),
            domain=domain,
            ownership=ownership,
            modality=modality,
            asset_type=asset_type,
            usage_hint=usage_hint,
            reuse_permission=reuse_permission,
            metadata_path=Path(metadata_path) if metadata_path is not None else None,
            config=runtime_config,
            store=metadata_store,
            vector_store=vectors,
            embedding_provider=provider,
        )
        _log_ingest(metadata_store, result, status="success")
        return result
    except Exception as exc:
        _log_ingest_error(metadata_store, project_id, product_id, Path(path), exc)
        raise
    finally:
        if close_store:
            metadata_store.close()


def _ingest_local_file(
    *,
    project_id: str,
    product_id: str,
    path: Path,
    domain: str | None,
    ownership: str,
    modality: str | None,
    asset_type: str | None,
    usage_hint: str | None,
    reuse_permission: str | None,
    metadata_path: Path | None,
    config: RuntimeConfig,
    store: SQLiteMetadataStore,
    vector_store: LanceDBVectorStore,
    embedding_provider: EmbeddingProvider,
) -> IngestionResult:
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"Local source file not found: {path}")

    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(f"Unsupported source type for local ingestion: {suffix}")

    source_hash = file_content_hash(path)
    source_type = _source_type_from_suffix(suffix)
    resolved_domain = domain or _infer_domain(path, source_type)
    metadata = _read_metadata(metadata_path)
    source_text = path.read_text(encoding="utf-8")
    legacy_dpro_marker = _legacy_dpro_market_marker(source_text, source_type, resolved_domain)
    existing_source = _find_existing_source(store, project_id, product_id, source_hash)
    provider_name = embedding_provider.provider_name
    model_name = embedding_provider.model_name
    dim = embedding_provider.dimension

    if existing_source is not None:
        existing_chunks = [chunk for chunk in store.chunks.list(project_id, product_id) if chunk.source_id == existing_source.source_id]
        if legacy_dpro_marker:
            existing_chunks = _apply_legacy_dpro_marker_to_existing_chunks(store, existing_chunks, legacy_dpro_marker)
        if config.vector_space_strict:
            coverage = vector_store.audit_chunk_vector_coverage(existing_chunks)
            if not coverage["ok"]:
                raise RuntimeError(
                    "canonical vector missing / run reembed-vectors "
                    f"(active_vector_table={coverage['active_vector_table']}, "
                    f"total_chunks={coverage['total_chunks']}, "
                    f"missing_vectors={coverage['missing_vectors']}, "
                    f"stale_vectors={coverage['stale_vectors']})"
                )
        asset = _create_asset_if_needed(
            store=store,
            source=existing_source,
            domain=resolved_domain,
            path=path,
            metadata=metadata,
            asset_type=asset_type,
            usage_hint=usage_hint,
            reuse_permission=reuse_permission,
        )
        return IngestionResult(
            source_id=existing_source.source_id,
            project_id=project_id,
            product_id=product_id,
            source_type=existing_source.source_type,
            locator=existing_source.locator,
            raw_path=existing_source.raw_path,
            content_hash=existing_source.content_hash,
            created_source=False,
            duplicate_source=True,
            chunk_ids=[chunk.chunk_id for chunk in existing_chunks],
            chunk_count=len(existing_chunks),
            skipped_duplicate_chunk_count=len(existing_chunks),
            embedding_provider=provider_name,
            embedding_model=model_name,
            embedding_dim=dim,
            asset_id=asset.asset_id if asset is not None else _existing_asset_id(store, existing_source.source_id),
        )

    raw_path = _copy_raw_file(config, project_id, product_id, source_hash, path)
    source = store.sources.create(
        Source(
            project_id=project_id,
            product_id=product_id,
            source_type=source_type,
            ownership=ownership,
            locator=str(path),
            raw_path=str(raw_path),
            content_hash=source_hash,
        )
    )

    marketing_chunks = _chunk_source(source_text, source_type, resolved_domain, modality)
    chunk_ids: list[str] = []
    skipped = 0
    existing_chunks = store.chunks.list(project_id, product_id)

    for index, marketing_chunk in enumerate(marketing_chunks):
        chunk_hash = content_hash(marketing_chunk.text)
        existing_chunk = _find_existing_chunk(existing_chunks, source.source_id, chunk_hash)
        if existing_chunk is not None:
            chunk_ids.append(existing_chunk.chunk_id)
            skipped += 1
            continue

        chunk_metadata = {**metadata, **marketing_chunk.metadata, **legacy_dpro_marker}
        chunk_evidence_refs = {**marketing_chunk.evidence_refs, **_legacy_dpro_evidence_warning(legacy_dpro_marker)}
        chunk = _make_chunk(
            source=source,
            marketing_chunk=marketing_chunk,
            index=index,
            embedding_provider=embedding_provider,
            content_hash_value=chunk_hash,
            metadata=chunk_metadata,
            evidence_refs=chunk_evidence_refs,
        )
        created_chunk = store.chunks.create(chunk)
        vector = embedding_provider.embed_text(created_chunk.text)
        vector_store.upsert_chunk_vector(
            chunk_id=created_chunk.chunk_id,
            source_id=source.source_id,
            project_id=project_id,
            product_id=product_id,
            domain=created_chunk.domain,
            chunk_type=created_chunk.chunk_type,
            text=created_chunk.text,
            vector=vector,
            embedding_provider=created_chunk.embedding_provider,
            embedding_model=created_chunk.embedding_model,
            embedding_dim=created_chunk.embedding_dim or len(vector),
            schema_version=created_chunk.schema_version,
            content_hash=created_chunk.content_hash,
            created_at=created_chunk.created_at,
        )
        chunk_ids.append(created_chunk.chunk_id)

    asset = _create_asset_if_needed(
        store=store,
        source=source,
        domain=resolved_domain,
        path=path,
        metadata=metadata,
        asset_type=asset_type,
        usage_hint=usage_hint,
        reuse_permission=reuse_permission,
    )

    return IngestionResult(
        source_id=source.source_id,
        project_id=project_id,
        product_id=product_id,
        source_type=source.source_type,
        locator=source.locator,
        raw_path=source.raw_path,
        content_hash=source.content_hash,
        created_source=True,
        duplicate_source=False,
        chunk_ids=chunk_ids,
        chunk_count=len(chunk_ids),
        skipped_duplicate_chunk_count=skipped,
        embedding_provider=provider_name,
        embedding_model=model_name,
        embedding_dim=dim,
        asset_id=asset.asset_id if asset is not None else None,
    )


def _embedding_provider_from_config(config: RuntimeConfig) -> EmbeddingProvider:
    if config.embedding_provider == "fake":
        return FakeEmbeddingProvider(dimension=config.embedding_dim)
    if config.embedding_provider == "gemini":
        return GeminiEmbeddingProvider(model_name=config.embedding_model, dimension=config.embedding_dim)
    raise ValueError(f"Unsupported embedding provider: {config.embedding_provider}")


def _source_type_from_suffix(suffix: str) -> str:
    if suffix == ".txt":
        return "text"
    if suffix in {".md", ".markdown"}:
        return "markdown"
    if suffix in {".html", ".htm"}:
        return "html"
    if suffix == ".json":
        return "json"
    return "unknown"


def _infer_domain(path: Path, source_type: str) -> str:
    name = path.name.lower()
    if "product" in name:
        return "product"
    if source_type == "html" and "lp" in name:
        return "lp"
    return "unknown"


def _copy_raw_file(config: RuntimeConfig, project_id: str, product_id: str, source_hash: str, path: Path) -> Path:
    raw_dir = config.raw_dir / _safe_path_part(project_id) / _safe_path_part(product_id) / source_hash[:16]
    raw_dir.mkdir(parents=True, exist_ok=True)
    destination = raw_dir / path.name
    shutil.copy2(path, destination)
    return destination


def _safe_path_part(value: str) -> str:
    return "".join(character if character.isalnum() or character in {"-", "_"} else "_" for character in value)


def _chunk_source(text: str, source_type: str, domain: str, modality: str | None = None) -> list[MarketingChunk]:
    if source_type == "markdown":
        chunks = chunk_markdown_source(text, domain)
    elif source_type == "html":
        chunks = chunk_html_source(text, domain)
    elif source_type == "json":
        chunks = chunk_json_source(text, domain)
    else:
        chunks = chunk_text_source(text, domain)
    if modality is None:
        return chunks
    return [MarketingChunk(chunk.text, chunk.chunk_type, chunk.domain, modality) for chunk in chunks]


def _make_chunk(
    *,
    source: Source,
    marketing_chunk: MarketingChunk,
    index: int,
    embedding_provider: EmbeddingProvider,
    content_hash_value: str,
    metadata: dict[str, object] | None = None,
    evidence_refs: dict[str, object] | None = None,
) -> Chunk:
    chunk_id = stable_id("chk", source.source_id, index, content_hash_value)
    chunk_metadata = dict(metadata or {})
    if (
        embedding_provider.provider_name == "gemini"
        and embedding_provider.model_name == "gemini-embedding-2"
        and embedding_provider.dimension == 3072
        and embedding_provider.schema_version == "1"
    ):
        chunk_metadata["canonical_embedding_space"] = canonical_embedding_space()
    return Chunk(
        chunk_id=chunk_id,
        source_id=source.source_id,
        project_id=source.project_id,
        product_id=source.product_id,
        domain=marketing_chunk.domain,
        modality=marketing_chunk.modality,
        chunk_type=marketing_chunk.chunk_type,
        text=marketing_chunk.text,
        embedding_provider=embedding_provider.provider_name,
        embedding_model=embedding_provider.model_name,
        embedding_dim=embedding_provider.dimension,
        schema_version=embedding_provider.schema_version,
        content_hash=content_hash_value,
        metadata=chunk_metadata,
        evidence_refs=dict(evidence_refs or {}),
    )


def _legacy_dpro_market_marker(text: str, source_type: str, domain: str) -> dict[str, object]:
    if domain != "market":
        return {}

    if source_type == "json":
        try:
            payload = json.loads(text)
        except JSONDecodeError:
            return {}
        shape = _dpro_like_json_shape(payload)
    else:
        shape = _dpro_like_text_shape(text)

    if not shape:
        return {}
    return {
        "dpro_like_legacy_market": True,
        "market_creative_score_missing": True,
        "recommended_ingest_kind": "dpro_mcp_json",
        "source_shape_detected": shape,
        "normalization_warnings": [
            "DPro-like JSON was ingested through generic domain=market. Re-ingest saved DPro MCP JSON with ingest_kind=\"dpro_mcp_json\" to attach market creative scores.",
        ],
    }


def _legacy_dpro_evidence_warning(marker: dict[str, object]) -> dict[str, object]:
    if not marker:
        return {}
    return {
        "score_policy": "DPro cost and cost_difference are market exposure proxies, not sales or outcome proof.",
        "warnings": [
            {
                "code": "market_creative_score_missing",
                "basis_type": "legacy_market_ingest",
                "message": "DPro-like market JSON is unscored because it was not ingested with ingest_kind=\"dpro_mcp_json\".",
                "recommended_ingest_kind": "dpro_mcp_json",
            }
        ],
    }


def _apply_legacy_dpro_marker_to_existing_chunks(
    store: SQLiteMetadataStore,
    chunks: list[Chunk],
    marker: dict[str, object],
) -> list[Chunk]:
    evidence_warning = _legacy_dpro_evidence_warning(marker)
    updated_chunks: list[Chunk] = []
    for chunk in chunks:
        if chunk.metadata.get("market_creative_score_missing") is True:
            updated_chunks.append(chunk)
            continue
        updated = replace(
            chunk,
            metadata={**chunk.metadata, **marker},
            evidence_refs={**chunk.evidence_refs, **evidence_warning},
        )
        store.chunks.update(updated)
        updated_chunks.append(updated)
    return updated_chunks


def _dpro_like_json_shape(payload: object) -> str:
    keys = _collect_json_keys(payload)
    lower_text = json.dumps(payload, ensure_ascii=False, default=str).lower()

    wrapper_hit = bool(keys & DPRO_WRAPPER_KEYS)
    creative_key_hit = bool(keys & DPRO_CREATIVE_KEYS)
    if wrapper_hit and creative_key_hit:
        return "dpro_mcp_like_json"

    if _dpro_like_text_shape(lower_text):
        return "dpro_market_summary_json"
    return ""


def _dpro_like_text_shape(text: str) -> str:
    lower_text = text.lower()
    text_markers = (
        "dpro" in lower_text
        and (
            "cost_difference" in lower_text
            or "creative report" in lower_text
            or "creative reports" in lower_text
            or "dpro 300 cr" in lower_text
            or "300 cr" in lower_text
        )
    )
    return "dpro_market_summary_text" if text_markers else ""


def _collect_json_keys(payload: object, *, max_items: int = 500) -> set[str]:
    keys: set[str] = set()
    stack = [payload]
    seen = 0
    while stack and seen < max_items:
        current = stack.pop()
        seen += 1
        if isinstance(current, dict):
            keys.update(str(key) for key in current.keys())
            stack.extend(current.values())
        elif isinstance(current, list):
            stack.extend(current[:max_items])
    return keys


def _read_metadata(metadata_path: Path | None) -> dict[str, object]:
    if metadata_path is None:
        return {}
    if not metadata_path.exists() or not metadata_path.is_file():
        raise FileNotFoundError(f"Metadata file not found: {metadata_path}")
    with metadata_path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError("metadata_path must point to a JSON object")
    return payload


def _create_asset_if_needed(
    *,
    store: SQLiteMetadataStore,
    source: Source,
    domain: str,
    path: Path,
    metadata: dict[str, object],
    asset_type: str | None,
    usage_hint: str | None,
    reuse_permission: str | None,
) -> Asset | None:
    resolved_asset_type = str(asset_type or metadata.get("asset_type") or "")
    if domain != "creative_asset" and not resolved_asset_type and not usage_hint and not reuse_permission:
        return None

    existing_asset_id = _existing_asset_id(store, source.source_id)
    if existing_asset_id:
        return store.assets.get(existing_asset_id)

    best_for = metadata.get("best_for", [])
    if isinstance(best_for, str):
        best_for = [best_for]
    if not isinstance(best_for, list):
        best_for = []

    return store.assets.create(
        Asset(
            project_id=source.project_id,
            product_id=source.product_id,
            source_id=source.source_id,
            asset_type=resolved_asset_type or "owned_asset",
            file_path=str(metadata.get("file_path") or metadata.get("source_locator") or path),
            usage_hint=str(usage_hint or metadata.get("usage_hint") or "Use as owned creative evidence when it supports trust, proof, authority, brand recognition, or visual explanation."),
            reuse_permission=str(reuse_permission or metadata.get("reuse_permission") or "owned"),
            best_for=[str(item) for item in best_for],
        )
    )


def _existing_asset_id(store: SQLiteMetadataStore, source_id: str) -> str | None:
    for asset in store.assets.list_all():
        if asset.source_id == source_id:
            return asset.asset_id
    return None


def _find_existing_source(
    store: SQLiteMetadataStore,
    project_id: str,
    product_id: str,
    source_hash: str,
) -> Source | None:
    for source in store.sources.list(project_id, product_id):
        if source.content_hash == source_hash:
            return source
    return None


def _find_existing_chunk(chunks: list[Chunk], source_id: str, chunk_hash: str) -> Chunk | None:
    for chunk in chunks:
        if chunk.source_id == source_id and chunk.content_hash == chunk_hash:
            return chunk
    return None


def _log_ingest(store: SQLiteMetadataStore, result: IngestionResult, status: str) -> None:
    run_nonce = str(time.time_ns())
    agent_run = store.agent_runs.create(
        AgentRun(
            agent_run_id=stable_id("agr", "ingest_sources", result.source_id, status, run_nonce),
            project_id=result.project_id,
            product_id=result.product_id,
            agent_name="marag",
            task="ingest_sources",
            status=status,
        )
    )
    store.tool_call_logs.create(
        ToolCallLog(
            tool_call_log_id=stable_id("tcl", "ingest_sources", result.source_id, status, run_nonce),
            project_id=result.project_id,
            product_id=result.product_id,
            agent_run_id=agent_run.agent_run_id,
            tool_name="ingest_sources",
            request_json={"locator": result.locator, "source_type": result.source_type},
            response_json=asdict(result),
            status=status,
        )
    )


def _log_ingest_error(store: SQLiteMetadataStore, project_id: str, product_id: str, path: Path, exc: Exception) -> None:
    run_nonce = str(time.time_ns())
    agent_run = store.agent_runs.create(
        AgentRun(
            agent_run_id=stable_id("agr", "ingest_sources", str(path), "error", run_nonce),
            project_id=project_id,
            product_id=product_id,
            agent_name="marag",
            task="ingest_sources",
            status="error",
        )
    )
    store.tool_call_logs.create(
        ToolCallLog(
            tool_call_log_id=stable_id("tcl", "ingest_sources", str(path), "error", run_nonce),
            project_id=project_id,
            product_id=product_id,
            agent_run_id=agent_run.agent_run_id,
            tool_name="ingest_sources",
            request_json={"locator": str(path)},
            response_json={"error": str(exc)},
            status="error",
        )
    )
