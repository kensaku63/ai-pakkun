"""Search over ingested local RAG records."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig, validate_embedding_runtime
from marketing_agentic_rag_os.core.models import Chunk, CreativeOutcome, Hypothesis, Insight
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.core.vector_store import LanceDBVectorStore
from marketing_agentic_rag_os.embeddings import EmbeddingProvider, FakeEmbeddingProvider, GeminiEmbeddingProvider
from marketing_agentic_rag_os.rag.outcome_policy import (
    OWNED_OUTCOME_VALIDATED,
    VALIDATED_OUTCOME_SOURCES,
    evidence_profile_for_ids,
    learning_insight_record_id,
    learning_insight_evidence_status,
    learning_insight_validation_source,
    outcome_validation_source,
)
from marketing_agentic_rag_os.rag.evidence import _log_tool_call, chunk_evidence
from marketing_agentic_rag_os.rag.market_scoring import is_unscored_dpro_like_market_chunk
from marketing_agentic_rag_os.rag.dpro_spend_weighting import redact_internal_dpro_fields


DEFAULT_TARGET_TYPES = ["chunks", "insights", "hypotheses", "learnings", "creative_outcomes"]


@dataclass(frozen=True)
class SearchRequest:
    query: str
    project_id: str | None = None
    product_id: str | None = None
    domain: str | None = None
    source_type: str | None = None
    ownership: str | None = None
    modality: str | None = None
    chunk_type: str | None = None
    target_types: list[str] | None = None
    top_k: int = 5
    include_logs: bool = False
    allow_keyword_fallback: bool = False


@dataclass(frozen=True)
class SearchResponse:
    answer: str
    useful_chunks: list[dict[str, Any]]
    useful_insights: list[dict[str, Any]]
    useful_hypotheses: list[dict[str, Any]]
    useful_learnings: list[dict[str, Any]]
    useful_creative_outcomes: list[dict[str, Any]]
    evidence: list[dict[str, Any]]
    confidence: float
    missing_info: list[str]
    recommended_next_action: str | None


def search_rag(
    request: SearchRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    vector_store: LanceDBVectorStore | None = None,
    embedding_provider: EmbeddingProvider | None = None,
    log_tool_call: bool = True,
) -> SearchResponse:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    vectors = vector_store or LanceDBVectorStore(runtime_config)
    provider = embedding_provider or _embedding_provider_from_config(runtime_config)

    try:
        response = _search_rag(request, runtime_config, metadata_store, vectors, provider)
        if log_tool_call:
            _log_tool_call(
                metadata_store,
                "search_rag",
                asdict(request),
                {
                    "chunk_count": len(response.useful_chunks),
                    "insight_count": len(response.useful_insights),
                    "hypothesis_count": len(response.useful_hypotheses),
                    "learning_count": len(response.useful_learnings),
                    "creative_outcome_count": len(response.useful_creative_outcomes),
                },
                "success",
            )
        return response
    except Exception as exc:
        if log_tool_call:
            _log_tool_call(metadata_store, "search_rag", asdict(request), {"error": str(exc)}, "error")
        raise
    finally:
        if close_store:
            metadata_store.close()


def _search_rag(
    request: SearchRequest,
    config: RuntimeConfig,
    store: SQLiteMetadataStore,
    vector_store: LanceDBVectorStore,
    embedding_provider: EmbeddingProvider,
) -> SearchResponse:
    if not request.query.strip():
        raise ValueError("search query must not be empty")
    if request.top_k <= 0:
        raise ValueError("top_k must be greater than zero")

    target_types = request.target_types or DEFAULT_TARGET_TYPES
    missing_info: list[str] = []
    if request.include_logs:
        missing_info.append("include_logs=true is not supported in Milestone 4; raw logs are excluded from default search.")

    source_by_id = {source.source_id: source for source in store.sources.list_all(request.project_id, request.product_id)}
    useful_chunks: list[dict[str, Any]] = []
    evidence: list[dict[str, Any]] = []

    if "chunks" in target_types:
        chunks = _filtered_chunks(request, store, source_by_id)
        useful_chunks = _search_chunks(request, config, chunks, store, vector_store, embedding_provider, missing_info)
        evidence = [chunk_evidence(store.chunks.get(item["chunk_id"]), store) for item in useful_chunks if store.chunks.get(item["chunk_id"]) is not None]

    useful_insights = _search_insights(request, store, target_types)
    useful_hypotheses = _search_hypotheses(request, store, target_types)
    useful_learnings = _search_learnings(request, store, target_types)
    useful_creative_outcomes = _search_creative_outcomes(request, store, target_types)

    total = (
        len(useful_chunks)
        + len(useful_insights)
        + len(useful_hypotheses)
        + len(useful_learnings)
        + len(useful_creative_outcomes)
    )
    if total:
        answer = f"Found {len(useful_chunks)} useful chunks. Use get_evidence for source details."
        confidence = min(1.0, 0.35 + 0.1 * total)
        next_action = "Use get_evidence with a returned ID to inspect source details."
    else:
        answer = "Found 0 useful chunks."
        confidence = 0.0
        next_action = "Ingest more local sources or broaden filters."
        missing_info.append("No matching records found for query and filters.")

    return SearchResponse(
        answer=answer,
        useful_chunks=useful_chunks,
        useful_insights=useful_insights,
        useful_hypotheses=useful_hypotheses,
        useful_learnings=useful_learnings,
        useful_creative_outcomes=useful_creative_outcomes,
        evidence=evidence,
        confidence=confidence,
        missing_info=missing_info,
        recommended_next_action=next_action,
    )


def _search_chunks(
    request: SearchRequest,
    config: RuntimeConfig,
    chunks: list[Chunk],
    store: SQLiteMetadataStore,
    vector_store: LanceDBVectorStore,
    embedding_provider: EmbeddingProvider,
    missing_info: list[str],
) -> list[dict[str, Any]]:
    chunk_by_id = {chunk.chunk_id: chunk for chunk in chunks}
    scores: dict[str, dict[str, Any]] = {}
    diagnostic_keyword_allowed = request.allow_keyword_fallback or config.allow_keyword_fallback

    if config.vector_space_strict:
        validate_embedding_runtime(config, operation="search_rag", require_api_key=not diagnostic_keyword_allowed)
        coverage = vector_store.audit_chunk_vector_coverage(chunks)
        if not coverage["ok"]:
            message = (
                "canonical vector missing / run reembed-vectors "
                f"(active_vector_table={coverage['active_vector_table']}, "
                f"total_chunks={coverage['total_chunks']}, "
                f"missing_vectors={coverage['missing_vectors']}, "
                f"stale_vectors={coverage['stale_vectors']})"
            )
            if not diagnostic_keyword_allowed:
                raise RuntimeError(message)
            missing_info.append(message)
            return _keyword_diagnostic_results(request, chunks, store)

    try:
        query_vector = embedding_provider.embed_text(request.query)
        vector_rows = vector_store.search_by_vector(query_vector, request.project_id, request.product_id, top_k=max(request.top_k * 5, 20))
        for row in vector_rows:
            chunk = chunk_by_id.get(row["chunk_id"])
            if chunk is None:
                continue
            distance = float(row.get("_distance", 0.0))
            score = 1.0 / (1.0 + max(distance, 0.0))
            _merge_chunk_score(scores, chunk, score, "vector")
    except Exception as exc:
        if not diagnostic_keyword_allowed:
            raise
        missing_info.append(f"canonical vector missing / run reembed-vectors. Diagnostic keyword fallback used. Reason: {exc}")
        return _keyword_diagnostic_results(request, chunks, store)

    if not config.vector_space_strict:
        for chunk in chunks:
            score = _keyword_score(request.query, chunk.text, chunk.chunk_type)
            if score > 0:
                _merge_chunk_score(scores, chunk, score, "keyword")

    ranked = sorted(scores.values(), key=lambda item: (-item["score"], item["chunk_id"]))
    results: list[dict[str, Any]] = []
    for item in ranked[: request.top_k]:
        chunk = store.chunks.get(item["chunk_id"])
        if chunk is None:
            continue
        source = store.sources.get(chunk.source_id)
        result = {
            "chunk_id": chunk.chunk_id,
            "source_id": chunk.source_id,
            "project_id": chunk.project_id,
            "product_id": chunk.product_id,
            "domain": chunk.domain,
            "modality": chunk.modality,
            "chunk_type": chunk.chunk_type,
            "text": chunk.text,
            "score": round(float(item["score"]), 6),
            "match_type": item["match_type"],
            "confidence": round(min(1.0, float(item["score"])), 6),
            "source_locator": source.locator if source is not None else "",
            "raw_path": source.raw_path if source is not None else "",
        }
        _attach_embedding_space(result, chunk)
        if chunk.evidence_metadata:
            evidence_metadata = redact_internal_dpro_fields(chunk.evidence_metadata)
            result["evidence_metadata"] = evidence_metadata
            for key in (
                "evidence_origin",
                "evidence_kind",
                "trust_tier",
                "performance_proxy_strength",
                "commercial_signal_tier",
                "dpro_spend_tier_code",
                "dpro_reference_weight",
                "strategy_priority_weight",
                "public_safe_label",
                "claim_policy",
                "reuse_permission",
                "usage_policy",
                "not_direct_cvr_proof",
            ):
                if key in evidence_metadata:
                    result[key] = evidence_metadata[key]
        if is_unscored_dpro_like_market_chunk(chunk):
            warnings = chunk.evidence_refs.get("warnings", []) if isinstance(chunk.evidence_refs, dict) else []
            result.update(
                {
                    "market_creative_score_missing": True,
                    "recommended_ingest_kind": chunk.metadata.get("recommended_ingest_kind", "dpro_mcp_json"),
                    "warnings": warnings
                    or [
                        {
                            "code": "market_creative_score_missing",
                            "message": "DPro-like market source is unscored; re-ingest with ingest_kind=\"dpro_mcp_json\" before using it for strategy or copy.",
                        }
                    ],
                }
            )
        results.append(result)
    return results


def _keyword_diagnostic_results(
    request: SearchRequest,
    chunks: list[Chunk],
    store: SQLiteMetadataStore,
) -> list[dict[str, Any]]:
    scored: list[dict[str, Any]] = []
    for chunk in chunks:
        score = _keyword_score(request.query, chunk.text, chunk.chunk_type)
        if score <= 0:
            continue
        scored.append({"chunk_id": chunk.chunk_id, "score": min(0.35, score / 10.0), "match_type": "keyword_diagnostic"})

    results: list[dict[str, Any]] = []
    for item in sorted(scored, key=lambda value: (-value["score"], value["chunk_id"]))[: request.top_k]:
        chunk = store.chunks.get(item["chunk_id"])
        if chunk is None:
            continue
        source = store.sources.get(chunk.source_id)
        result = {
            "chunk_id": chunk.chunk_id,
            "source_id": chunk.source_id,
            "project_id": chunk.project_id,
            "product_id": chunk.product_id,
            "domain": chunk.domain,
            "modality": chunk.modality,
            "chunk_type": chunk.chunk_type,
            "text": chunk.text,
            "score": round(float(item["score"]), 6),
            "match_type": "keyword_diagnostic",
            "confidence": 0.25,
            "source_locator": source.locator if source is not None else "",
            "raw_path": source.raw_path if source is not None else "",
        }
        _attach_embedding_space(result, chunk)
        results.append(result)
    return results


def _attach_embedding_space(result: dict[str, Any], chunk: Chunk) -> None:
    result["embedding_provider"] = chunk.embedding_provider
    result["embedding_model"] = chunk.embedding_model
    result["embedding_dim"] = chunk.embedding_dim
    result["schema_version"] = chunk.schema_version
    metadata = chunk.metadata if isinstance(chunk.metadata, dict) else {}
    if metadata:
        public_metadata = redact_internal_dpro_fields(metadata)
        result["metadata"] = public_metadata
    if isinstance(chunk.evidence_refs, dict) and chunk.evidence_refs:
        result["evidence_refs"] = redact_internal_dpro_fields(chunk.evidence_refs)
    public_metadata = result.get("metadata", {})
    if isinstance(public_metadata.get("canonical_embedding_space"), dict):
        result["canonical_embedding_space"] = public_metadata["canonical_embedding_space"]
    if isinstance(public_metadata.get("previous_embedding_space"), dict):
        result["previous_embedding_space"] = public_metadata["previous_embedding_space"]


def _filtered_chunks(
    request: SearchRequest,
    store: SQLiteMetadataStore,
    source_by_id: dict[str, Any],
) -> list[Chunk]:
    chunks = store.chunks.list_all(request.project_id, request.product_id)
    filtered: list[Chunk] = []
    for chunk in chunks:
        source = source_by_id.get(chunk.source_id)
        if request.domain is not None and chunk.domain != request.domain:
            continue
        if request.modality is not None and chunk.modality != request.modality:
            continue
        if request.chunk_type is not None and chunk.chunk_type != request.chunk_type:
            continue
        if request.source_type is not None and (source is None or source.source_type != request.source_type):
            continue
        if request.ownership is not None and (source is None or source.ownership != request.ownership):
            continue
        filtered.append(chunk)
    return filtered


def _merge_chunk_score(scores: dict[str, dict[str, Any]], chunk: Chunk, score: float, match_type: str) -> None:
    existing = scores.get(chunk.chunk_id)
    if existing is None or score > existing["score"]:
        scores[chunk.chunk_id] = {"chunk_id": chunk.chunk_id, "score": score, "match_type": match_type}


def _keyword_score(query: str, text: str, chunk_type: str = "") -> float:
    query_lower = query.lower()
    text_lower = text.lower()
    tokens = [token for token in query_lower.split() if token]
    if not tokens:
        return 0.0

    score = 0.0
    if query_lower in text_lower:
        score += 3.0
    score += sum(1.0 for token in tokens if token in text_lower)
    if score and chunk_type in {"heading", "hook", "proof", "cta"}:
        score += 0.25
    return score


def _search_insights(request: SearchRequest, store: SQLiteMetadataStore, target_types: list[str]) -> list[dict[str, Any]]:
    if "insights" not in target_types:
        return []
    results = []
    for insight in store.insights.list_all(request.project_id, request.product_id):
        if "learning" in insight.insight_type.lower():
            continue
        score = _keyword_score(request.query, f"{insight.insight_type} {insight.insight_text}")
        if score > 0:
            data = asdict(insight)
            data["score"] = round(score, 6)
            results.append(data)
    return sorted(results, key=lambda item: (-item["score"], item["insight_id"]))[: request.top_k]


def _search_learnings(request: SearchRequest, store: SQLiteMetadataStore, target_types: list[str]) -> list[dict[str, Any]]:
    if "learnings" not in target_types:
        return []
    results = []
    for insight in store.insights.list_all(request.project_id, request.product_id):
        if "learning" not in insight.insight_type.lower():
            continue
        score = _keyword_score(request.query, f"{insight.insight_type} {insight.insight_text}")
        if score > 0:
            data = asdict(insight)
            data["score"] = round(score, 6)
            status = learning_insight_evidence_status(insight, store)
            validation_source = learning_insight_validation_source(insight, store)
            data["learning_evidence_status"] = status
            data["outcome_validation_source"] = validation_source
            data["owned_outcome_validated"] = status == OWNED_OUTCOME_VALIDATED and validation_source in VALIDATED_OUTCOME_SOURCES
            if learning_record_id := learning_insight_record_id(insight):
                data["learning_record_id"] = learning_record_id
            results.append(data)
    return sorted(results, key=lambda item: (-item["score"], item["insight_id"]))[: request.top_k]


def _search_hypotheses(request: SearchRequest, store: SQLiteMetadataStore, target_types: list[str]) -> list[dict[str, Any]]:
    if "hypotheses" not in target_types:
        return []
    results = []
    for hypothesis in store.hypotheses.list_all(request.project_id, request.product_id):
        score = _keyword_score(request.query, f"{hypothesis.hypothesis_type} {hypothesis.hypothesis_text}")
        if score > 0:
            data = asdict(hypothesis)
            data["score"] = round(score, 6)
            results.append(data)
    return sorted(results, key=lambda item: (-item["score"], item["hypothesis_id"]))[: request.top_k]


def _search_creative_outcomes(request: SearchRequest, store: SQLiteMetadataStore, target_types: list[str]) -> list[dict[str, Any]]:
    if "creative_outcomes" not in target_types:
        return []
    results = []
    for outcome in store.creative_outcomes.list_all(request.project_id, request.product_id):
        score = _keyword_score(request.query, f"{outcome.output_type} {outcome.outcome_text}")
        if score > 0:
            validation_source = outcome_validation_source(
                outcome.metrics,
                profile=evidence_profile_for_ids(store, outcome.supporting_chunk_ids),
            )
            data = asdict(outcome)
            data["score"] = round(score, 6)
            data["outcome_validation_source"] = validation_source
            data["owned_outcome_validated"] = validation_source in VALIDATED_OUTCOME_SOURCES
            results.append(data)
    return sorted(results, key=lambda item: (-item["score"], item["creative_outcome_id"]))[: request.top_k]


def _embedding_provider_from_config(config: RuntimeConfig) -> EmbeddingProvider:
    if config.embedding_provider == "fake":
        return FakeEmbeddingProvider(dimension=config.embedding_dim)
    if config.embedding_provider == "gemini":
        return GeminiEmbeddingProvider(model_name=config.embedding_model, dimension=config.embedding_dim)
    raise ValueError(f"Unsupported embedding provider: {config.embedding_provider}")
