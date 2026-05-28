"""Promote-only manga LP Learning RAG ingestion.

This module executes the real local ingestion only from a validated
promote-only dry-run package. It never reads harvest raw candidates directly.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.core.vector_store import LanceDBVectorStore
from marketing_agentic_rag_os.rag.manga_lp_learning import record_promoted_learning_events
from marketing_agentic_rag_os.rag.manga_lp_learning_curation import PROMOTE_FINAL
from marketing_agentic_rag_os.rag.manga_lp_learning_promote_dry_run import (
    PROMOTE_ONLY_DRY_RUN_SCHEMA_VERSION,
    _event_payload,
)
from marketing_agentic_rag_os.rag.search import SearchRequest, search_rag


PROMOTE_ONLY_INGEST_SCHEMA_VERSION = "manga-lp-promote-only-ingest-v1"


@dataclass(frozen=True)
class MangaLPPromoteOnlyIngestResult:
    ingest_report: dict[str, Any]
    created_records_manifest: dict[str, Any]
    search_validation_report: dict[str, Any]
    output_paths: dict[str, str]


def run_manga_lp_promote_only_ingest(
    *,
    dry_run_dir: Path,
    output_dir: Path,
    config: RuntimeConfig,
    commit: bool = False,
    approval_mode: str = "delegated_to_agent",
) -> MangaLPPromoteOnlyIngestResult:
    """Execute promote-only local RAG ingest from a dry-run package."""

    output_dir.mkdir(parents=True, exist_ok=True)
    plan = _load_json(dry_run_dir / "promote_only_ingest_plan.json")
    preview = _load_json(dry_run_dir / "promote_only_chunks.preview.json")
    curation_dir = Path(plan["input_curation_dir"])
    curated_candidates = _load_jsonl(curation_dir / "curated_learning_candidates.jsonl")
    promote_final = [item for item in curated_candidates if item.get("final_decision") == PROMOTE_FINAL]
    _validate_plan(plan, preview, promote_final)

    project_id = str(plan["project_id"])
    product_id = str(plan["product_id"])
    events = [_event_payload(item, project_id=project_id, product_id=product_id) for item in promote_final]
    if not commit:
        ingest_report = _not_committed_report(plan=plan, preview=preview, config=config, approval_mode=approval_mode)
        manifest = _empty_manifest(plan)
        search_report = _not_committed_search_report()
    else:
        result = record_promoted_learning_events(
            project_id=project_id,
            product_id=product_id,
            events=events,
            config=config,
        )
        ingest_report = _ingest_report(
            plan=plan,
            preview=preview,
            result=result.promotion_report,
            config=config,
            approval_mode=approval_mode,
        )
        manifest = _created_records_manifest(plan=plan, preview=preview, result=result.promotion_report)
        search_report = _search_validation_report(project_id=project_id, product_id=product_id, config=config)

    output_paths = _write_outputs(
        output_dir=output_dir,
        ingest_report=ingest_report,
        manifest=manifest,
        search_report=search_report,
    )
    return MangaLPPromoteOnlyIngestResult(
        ingest_report=ingest_report,
        created_records_manifest=manifest,
        search_validation_report=search_report,
        output_paths=output_paths,
    )


def _validate_plan(plan: dict[str, Any], preview: list[dict[str, Any]], promote_final: list[dict[str, Any]]) -> None:
    if plan.get("schema_version") != PROMOTE_ONLY_DRY_RUN_SCHEMA_VERSION:
        raise ValueError("unsupported promote-only dry-run schema")
    if plan.get("status") != "dry_run_ready":
        raise ValueError(f"dry-run plan is not ready: {plan.get('status')}")
    if plan.get("rag_ingest_performed") is not False:
        raise ValueError("dry-run plan must not already mark RAG ingest as performed")
    if plan.get("raw_archived_session_jsonl_read") is not False:
        raise ValueError("dry-run plan unexpectedly read raw archived session jsonl")
    if int(plan.get("blocked_event_count", -1)) != 0:
        raise ValueError("dry-run plan has blocked events")
    if int(plan.get("input_promote_final_count", -1)) != len(promote_final):
        raise ValueError("curation promote_final count differs from dry-run plan")
    if int(plan.get("planned_chunk_count", -1)) != len(preview):
        raise ValueError("preview chunk count differs from dry-run plan")
    planned_event_ids = {str(item.get("event_id")) for item in preview}
    curated_event_ids = {str(item.get("curated_id")) for item in promote_final}
    if planned_event_ids != curated_event_ids:
        raise ValueError("dry-run preview event ids do not match curated promote_final ids")
    for item in preview:
        if item.get("rag_ingest_performed") is not False:
            raise ValueError("dry-run preview unexpectedly marks RAG ingest as performed")
        if item.get("metadata", {}).get("curation_decision") != PROMOTE_FINAL:
            raise ValueError("dry-run preview contains a non-promote_final item")


def _ingest_report(
    *,
    plan: dict[str, Any],
    preview: list[dict[str, Any]],
    result: dict[str, Any],
    config: RuntimeConfig,
    approval_mode: str,
) -> dict[str, Any]:
    return {
        "status": "completed",
        "schema_version": PROMOTE_ONLY_INGEST_SCHEMA_VERSION,
        "approval_mode": approval_mode,
        "human_approval_required": False,
        "project_id": plan["project_id"],
        "product_id": plan["product_id"],
        "data_dir": str(config.data_dir),
        "embedding_space": config.embedding_space,
        "runtime_profile": config.runtime_profile,
        "input_promote_final_count": plan["input_promote_final_count"],
        "planned_chunk_count": len(preview),
        "promoted_count": result["promoted_count"],
        "held_count": result["held_count"],
        "rejected_count": result["rejected_count"],
        "chunk_count": result["chunk_count"],
        "learning_record_count": result["learning_record_count"],
        "insight_count": result["insight_count"],
        "rag_ingest_performed": True,
        "raw_archived_session_jsonl_read": False,
        "mcp_api_public_url_or_image_generation_performed": False,
        "input_curation_dir": str(plan["input_curation_dir"]),
    }


def _not_committed_report(
    *,
    plan: dict[str, Any],
    preview: list[dict[str, Any]],
    config: RuntimeConfig,
    approval_mode: str,
) -> dict[str, Any]:
    return {
        "status": "not_committed",
        "schema_version": PROMOTE_ONLY_INGEST_SCHEMA_VERSION,
        "approval_mode": approval_mode,
        "human_approval_required": False,
        "project_id": plan["project_id"],
        "product_id": plan["product_id"],
        "data_dir": str(config.data_dir),
        "embedding_space": config.embedding_space,
        "runtime_profile": config.runtime_profile,
        "input_promote_final_count": plan["input_promote_final_count"],
        "planned_chunk_count": len(preview),
        "rag_ingest_performed": False,
        "raw_archived_session_jsonl_read": False,
        "mcp_api_public_url_or_image_generation_performed": False,
    }


def _created_records_manifest(
    *,
    plan: dict[str, Any],
    preview: list[dict[str, Any]],
    result: dict[str, Any],
) -> dict[str, Any]:
    return {
        "status": "completed",
        "schema_version": PROMOTE_ONLY_INGEST_SCHEMA_VERSION,
        "project_id": plan["project_id"],
        "product_id": plan["product_id"],
        "source_ids": sorted({item["planned_source_id"] for item in preview}),
        "chunk_ids": [item["planned_chunk_id"] for item in preview],
        "learning_record_ids": [item["planned_learning_record_id"] for item in preview],
        "insight_ids": [item["planned_insight_id"] for item in preview],
        "promotion_decisions": result["decisions"],
        "rollback_order": ["vectors", "insights", "learning_records", "chunks", "source"],
    }


def _empty_manifest(plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": "not_committed",
        "schema_version": PROMOTE_ONLY_INGEST_SCHEMA_VERSION,
        "project_id": plan["project_id"],
        "product_id": plan["product_id"],
        "source_ids": [],
        "chunk_ids": [],
        "learning_record_ids": [],
        "insight_ids": [],
        "rollback_order": [],
    }


def _search_validation_report(*, project_id: str, product_id: str, config: RuntimeConfig) -> dict[str, Any]:
    queries = [
        ("golden_circle", "WHY HOW WHAT Golden Circle manga LP", "manga_lp_belief_shift"),
        ("paradigm_shift", "N1 old belief new cognition paradigm shift", "manga_lp_belief_shift"),
        ("dpro_boundary", "DPro market_observation only not CVR sales proof", "marketing_strategy"),
        ("gemini_script", "Gemini script excellence dialogue CTA resistance", "manga_lp_script_excellence"),
    ]
    results: list[dict[str, Any]] = []
    for name, query, domain in queries:
        response = search_rag(
            SearchRequest(
                query=query,
                project_id=project_id,
                product_id=product_id,
                domain=domain,
                top_k=3,
                allow_keyword_fallback=True,
            ),
            config=config,
            log_tool_call=False,
        )
        results.append(
            {
                "name": name,
                "query": query,
                "domain": domain,
                "chunk_count": len(response.useful_chunks),
                "top_chunk_ids": [chunk["chunk_id"] for chunk in response.useful_chunks],
                "top_domains": [chunk["domain"] for chunk in response.useful_chunks],
                "answer": response.answer,
            }
        )
    return {
        "status": "PASS" if all(item["chunk_count"] > 0 for item in results) else "REVIEW",
        "project_id": project_id,
        "product_id": product_id,
        "query_count": len(results),
        "passed_query_count": sum(1 for item in results if item["chunk_count"] > 0),
        "results": results,
    }


def _not_committed_search_report() -> dict[str, Any]:
    return {
        "status": "not_committed",
        "query_count": 0,
        "passed_query_count": 0,
        "results": [],
    }


def _write_outputs(
    *,
    output_dir: Path,
    ingest_report: dict[str, Any],
    manifest: dict[str, Any],
    search_report: dict[str, Any],
) -> dict[str, str]:
    paths = {
        "promote_ingest_report": output_dir / "promote_ingest_report.json",
        "created_records_manifest": output_dir / "created_records_manifest.json",
        "search_validation_report": output_dir / "search_validation_report.json",
        "promote_ingest_audit": output_dir / "promote_ingest_audit.md",
    }
    _write_json(paths["promote_ingest_report"], ingest_report)
    _write_json(paths["created_records_manifest"], manifest)
    _write_json(paths["search_validation_report"], search_report)
    paths["promote_ingest_audit"].write_text(_audit_markdown(ingest_report, manifest, search_report), encoding="utf-8")
    return {key: str(value) for key, value in paths.items()}


def _audit_markdown(
    ingest_report: dict[str, Any],
    manifest: dict[str, Any],
    search_report: dict[str, Any],
) -> str:
    lines = [
        "# Manga LP Promote-Only Ingest Audit",
        "",
        f"- Status: {ingest_report['status']}",
        f"- RAG ingest performed: {str(ingest_report['rag_ingest_performed']).lower()}",
        f"- Project: `{ingest_report['project_id']}`",
        f"- Product: `{ingest_report['product_id']}`",
        f"- Data dir: `{ingest_report['data_dir']}`",
        f"- Promoted: {ingest_report.get('promoted_count', 0)}",
        f"- Held: {ingest_report.get('held_count', 0)}",
        f"- Rejected: {ingest_report.get('rejected_count', 0)}",
        f"- Chunks: {ingest_report.get('chunk_count', 0)}",
        f"- Learning records: {ingest_report.get('learning_record_count', 0)}",
        f"- Insights: {ingest_report.get('insight_count', 0)}",
        "",
        "## Search Validation",
        "",
        f"- Status: {search_report['status']}",
        f"- Passed queries: {search_report['passed_query_count']} / {search_report['query_count']}",
        "",
        "## Rollback Manifest",
        "",
        f"- Source ids: {len(manifest['source_ids'])}",
        f"- Chunk ids: {len(manifest['chunk_ids'])}",
        f"- Learning record ids: {len(manifest['learning_record_ids'])}",
        f"- Insight ids: {len(manifest['insight_ids'])}",
    ]
    return "\n".join(lines).rstrip() + "\n"


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def count_ingested_records(*, project_id: str, product_id: str, config: RuntimeConfig) -> dict[str, int]:
    """Return local store/vector counts for the promoted manga LP learning scope."""

    with SQLiteMetadataStore(config) as store:
        chunks = store.chunks.list_all(project_id, product_id)
        records = store.learning_records.list_all(project_id, product_id)
        insights = store.insights.list_all(project_id, product_id)
        sources = store.sources.list_all(project_id, product_id)
    vectors = LanceDBVectorStore(config).list_chunk_vectors(project_id, product_id)
    return {
        "sources": len(sources),
        "chunks": len(chunks),
        "learning_records": len(records),
        "insights": len(insights),
        "vectors": len(vectors),
    }
