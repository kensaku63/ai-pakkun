"""Dry-run promote-only manga LP learning ingestion.

This module turns curated `promote_final` candidates into an ingest plan and
preview artifacts. It never writes to the metadata store or vector store.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.core.hashes import content_hash
from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.rag.manga_lp_learning import (
    PROMOTE,
    judge_learning_event,
    promoted_learning_chunk,
)
from marketing_agentic_rag_os.rag.manga_lp_learning_curation import PROMOTE_FINAL


PROMOTE_ONLY_DRY_RUN_SCHEMA_VERSION = "manga-lp-promote-only-dry-run-v1"
CURATED_SESSION_ID = "curated_manga_lp_learning"

BLOCKED_CLUSTER_IDS = {
    "golden_circle.why_how_what_sequence",
    "belief_shift.n1_paradigm_shift",
    "safety.no_post_overlay_static_surfaces",
    "safety.dpro_market_observation_only",
    "safety.competitor_structure_only",
}

GLOBAL_BLOCKED_SAFETY_RULES = (
    "secret_shape",
    "private_client_data",
    "raw_competitor_text",
    "dpro_outcome_proof",
    "post_overlay_persuasive_copy",
)


@dataclass(frozen=True)
class MangaLPPromoteOnlyDryRunResult:
    ingest_plan: dict[str, Any]
    chunk_preview: list[dict[str, Any]]
    ingest_diff_preview: dict[str, Any]
    rollback_manifest: dict[str, Any]
    blocked_rule_manifest: dict[str, Any]
    dry_run_report: dict[str, Any]
    output_paths: dict[str, str]


def run_manga_lp_promote_only_dry_run(
    *,
    curation_dir: Path,
    output_dir: Path,
    project_id: str = "manga-lp-learning-os",
    product_id: str = "cross-project-learning",
) -> MangaLPPromoteOnlyDryRunResult:
    """Build a promote-only ingest preview from curated candidates."""

    output_dir.mkdir(parents=True, exist_ok=True)
    curated_candidates = _load_jsonl(curation_dir / "curated_learning_candidates.jsonl")
    promote_final = [item for item in curated_candidates if item.get("final_decision") == PROMOTE_FINAL]
    non_final = [item for item in curated_candidates if item.get("final_decision") != PROMOTE_FINAL]

    events = [_event_payload(item, project_id=project_id, product_id=product_id) for item in promote_final]
    preview: list[dict[str, Any]] = []
    blocked_events: list[dict[str, Any]] = []
    for event in events:
        decision, reason = judge_learning_event(event)
        if decision != PROMOTE:
            blocked_events.append(
                {
                    "event_id": event["event_id"],
                    "cluster_id": event["metadata"]["cluster_id"],
                    "decision": decision,
                    "reason": reason,
                }
            )
            continue
        chunk = promoted_learning_chunk(event)
        if chunk is None:
            blocked_events.append(
                {
                    "event_id": event["event_id"],
                    "cluster_id": event["metadata"]["cluster_id"],
                    "decision": "no_chunk",
                    "reason": "promoted_learning_chunk_returned_none",
                }
            )
            continue
        values = _chunk_preview(chunk, event, project_id=project_id, product_id=product_id)
        preview.append(values)

    ingest_plan = _ingest_plan(
        project_id=project_id,
        product_id=product_id,
        curation_dir=curation_dir,
        promote_final=promote_final,
        preview=preview,
        blocked_events=blocked_events,
        non_final=non_final,
    )
    ingest_diff_preview = _ingest_diff_preview(preview)
    rollback_manifest = _rollback_manifest(preview)
    blocked_rule_manifest = _blocked_rule_manifest(promote_final)
    dry_run_report = _dry_run_report(
        promote_final=promote_final,
        preview=preview,
        blocked_events=blocked_events,
        non_final=non_final,
        ingest_plan=ingest_plan,
    )
    output_paths = _write_outputs(
        output_dir=output_dir,
        ingest_plan=ingest_plan,
        chunk_preview=preview,
        ingest_diff_preview=ingest_diff_preview,
        rollback_manifest=rollback_manifest,
        blocked_rule_manifest=blocked_rule_manifest,
        dry_run_report=dry_run_report,
    )
    return MangaLPPromoteOnlyDryRunResult(
        ingest_plan=ingest_plan,
        chunk_preview=preview,
        ingest_diff_preview=ingest_diff_preview,
        rollback_manifest=rollback_manifest,
        blocked_rule_manifest=blocked_rule_manifest,
        dry_run_report=dry_run_report,
        output_paths=output_paths,
    )


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _event_payload(item: dict[str, Any], *, project_id: str, product_id: str) -> dict[str, Any]:
    rule_strength = "blocked" if item["cluster_id"] in BLOCKED_CLUSTER_IDS else "qa_gate"
    return {
        "event_id": item["curated_id"],
        "session_id": CURATED_SESSION_ID,
        "project_id": project_id,
        "product_id": product_id,
        "event_type": item["event_type"],
        "stage": item["stage"],
        "concrete_observation": " | ".join(item.get("representative_observations", [])[:3]),
        "abstract_rule": item["abstract_rule"],
        "prompt_update": item["prompt_update"],
        "qa_update": item["qa_update"],
        "next_run_prevention": item["next_run_prevention"],
        "evidence_refs": item.get("evidence_refs", []),
        "promotion_decision": PROMOTE,
        "decision_reason": item.get("decision_reason", "curated_promote_final"),
        "metadata": {
            "domain": item["suggested_domain"],
            "chunk_type": item["suggested_chunk_type"],
            "curation_decision": PROMOTE_FINAL,
            "cluster_id": item["cluster_id"],
            "category": item["category"],
            "input_event_ids": item.get("input_event_ids", []),
            "merged_count": item.get("merged_count", 1),
            "rule_strength": rule_strength,
            "blocked_if_failed": rule_strength == "blocked",
            "dry_run_only": True,
            "rag_ingest_performed": False,
            "promote_only_dry_run_schema_version": PROMOTE_ONLY_DRY_RUN_SCHEMA_VERSION,
        },
    }


def _chunk_preview(chunk: Any, event: dict[str, Any], *, project_id: str, product_id: str) -> dict[str, Any]:
    source_id = _source_id(project_id, product_id)
    chunk_id = stable_id("chk", source_id, chunk.event_id, chunk.domain, chunk.chunk_type, content_hash(chunk.text))
    learning_record_id = stable_id("lrn", project_id, product_id, chunk.event_id, chunk.domain, chunk.chunk_type)
    insight_id = stable_id("ins", project_id, product_id, chunk.event_id, chunk.chunk_type, "creative_principle")
    metadata = dict(chunk.metadata)
    metadata.update(
        {
            "project_id": project_id,
            "product_id": product_id,
            "planned_source_id": source_id,
            "planned_chunk_id": chunk_id,
            "planned_learning_record_id": learning_record_id,
            "planned_insight_id": insight_id,
            "dry_run_only": True,
            "rag_ingest_performed": False,
        }
    )
    return {
        "event_id": chunk.event_id,
        "cluster_id": event["metadata"]["cluster_id"],
        "category": event["metadata"]["category"],
        "domain": chunk.domain,
        "chunk_type": chunk.chunk_type,
        "rule_strength": event["metadata"]["rule_strength"],
        "blocked_if_failed": event["metadata"]["blocked_if_failed"],
        "text": chunk.text,
        "metadata": metadata,
        "evidence_refs": chunk.evidence_refs,
        "planned_source_id": source_id,
        "planned_chunk_id": chunk_id,
        "planned_learning_record_id": learning_record_id,
        "planned_insight_id": insight_id,
        "would_create": True,
        "created_now": False,
        "rag_ingest_performed": False,
    }


def _source_id(project_id: str, product_id: str) -> str:
    return stable_id("src", project_id, product_id, "manga_lp_learning_events", [CURATED_SESSION_ID])


def _ingest_plan(
    *,
    project_id: str,
    product_id: str,
    curation_dir: Path,
    promote_final: list[dict[str, Any]],
    preview: list[dict[str, Any]],
    blocked_events: list[dict[str, Any]],
    non_final: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "status": "dry_run_ready" if not blocked_events and not non_final else "dry_run_needs_review",
        "schema_version": PROMOTE_ONLY_DRY_RUN_SCHEMA_VERSION,
        "project_id": project_id,
        "product_id": product_id,
        "input_curation_dir": str(curation_dir),
        "input_promote_final_count": len(promote_final),
        "planned_chunk_count": len(preview),
        "blocked_event_count": len(blocked_events),
        "non_promote_final_input_count": len(non_final),
        "rag_ingest_performed": False,
        "raw_archived_session_jsonl_read": False,
        "execution_policy": {
            "promote_only": True,
            "allow_hold_or_reject": False,
            "write_metadata_store": False,
            "write_vector_store": False,
            "require_human_approval_before_real_ingest": True,
        },
        "recommended_next_command": (
            "After human approval, run a separate promote-only ingest command that accepts this dry-run plan. "
            "Do not ingest directly from harvest output."
        ),
    }


def _ingest_diff_preview(preview: list[dict[str, Any]]) -> dict[str, Any]:
    domains: dict[str, int] = {}
    strengths: dict[str, int] = {}
    for item in preview:
        domains[item["domain"]] = domains.get(item["domain"], 0) + 1
        strengths[item["rule_strength"]] = strengths.get(item["rule_strength"], 0) + 1
    return {
        "status": "preview_only",
        "rag_ingest_performed": False,
        "would_create_counts": {
            "sources": 1 if preview else 0,
            "chunks": len(preview),
            "learning_records": len(preview),
            "insights": len(preview),
            "vectors": len(preview),
        },
        "domain_counts": domains,
        "rule_strength_counts": strengths,
        "planned_chunk_ids": [item["planned_chunk_id"] for item in preview],
    }


def _rollback_manifest(preview: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "status": "dry_run_rollback_plan_only",
        "rag_ingest_performed": False,
        "delete_order_if_real_ingest_is_rolled_back": ["vectors", "insights", "learning_records", "chunks", "source"],
        "planned_source_ids": sorted({item["planned_source_id"] for item in preview}),
        "planned_chunk_ids": [item["planned_chunk_id"] for item in preview],
        "planned_learning_record_ids": [item["planned_learning_record_id"] for item in preview],
        "planned_insight_ids": [item["planned_insight_id"] for item in preview],
    }


def _blocked_rule_manifest(promote_final: list[dict[str, Any]]) -> dict[str, Any]:
    cluster_lookup = {item["cluster_id"]: item for item in promote_final}
    blocked_clusters = [
        {
            "cluster_id": cluster_id,
            "curated_id": cluster_lookup[cluster_id]["curated_id"],
            "category": cluster_lookup[cluster_id]["category"],
            "block_reason": _block_reason(cluster_id),
        }
        for cluster_id in sorted(BLOCKED_CLUSTER_IDS)
        if cluster_id in cluster_lookup
    ]
    return {
        "status": "blocked_rule_preview",
        "rag_ingest_performed": False,
        "blocked_cluster_count": len(blocked_clusters),
        "blocked_clusters": blocked_clusters,
        "global_blocked_safety_rules": list(GLOBAL_BLOCKED_SAFETY_RULES),
        "policy": "Core belief, evidence-boundary, post-overlay, competitor-copy, and secret/private-data failures stop production.",
    }


def _block_reason(cluster_id: str) -> str:
    reasons = {
        "golden_circle.why_how_what_sequence": "Manga LP script does not move WHY -> HOW -> WHAT.",
        "belief_shift.n1_paradigm_shift": "N1 does not experience a clear old-belief to new-cognition shift.",
        "safety.no_post_overlay_static_surfaces": "Static manga LP uses persuasive post-overlay text instead of Image2-complete panels.",
        "safety.dpro_market_observation_only": "DPro market observation is treated as CVR, sales, revenue, No.1, or outcome proof.",
        "safety.competitor_structure_only": "Competitor/reference material is copied as raw wording, scene, offer, or CTA.",
    }
    return reasons.get(cluster_id, "Core production safety or quality gate failed.")


def _dry_run_report(
    *,
    promote_final: list[dict[str, Any]],
    preview: list[dict[str, Any]],
    blocked_events: list[dict[str, Any]],
    non_final: list[dict[str, Any]],
    ingest_plan: dict[str, Any],
) -> dict[str, Any]:
    return {
        "status": ingest_plan["status"],
        "schema_version": PROMOTE_ONLY_DRY_RUN_SCHEMA_VERSION,
        "input_promote_final_count": len(promote_final),
        "planned_chunk_count": len(preview),
        "blocked_event_count": len(blocked_events),
        "non_promote_final_input_count": len(non_final),
        "rag_ingest_performed": False,
        "raw_archived_session_jsonl_read": False,
        "mcp_api_public_url_or_image_generation_performed": False,
        "human_approval_required_before_real_ingest": True,
        "blocked_events": blocked_events,
        "top20": [
            {
                "event_id": item["event_id"],
                "cluster_id": item["cluster_id"],
                "domain": item["domain"],
                "rule_strength": item["rule_strength"],
            }
            for item in preview[:20]
        ],
    }


def _write_outputs(
    *,
    output_dir: Path,
    ingest_plan: dict[str, Any],
    chunk_preview: list[dict[str, Any]],
    ingest_diff_preview: dict[str, Any],
    rollback_manifest: dict[str, Any],
    blocked_rule_manifest: dict[str, Any],
    dry_run_report: dict[str, Any],
) -> dict[str, str]:
    paths = {
        "promote_only_ingest_plan": output_dir / "promote_only_ingest_plan.json",
        "promote_only_chunks_preview": output_dir / "promote_only_chunks.preview.json",
        "ingest_diff_preview": output_dir / "ingest_diff_preview.json",
        "rollback_manifest": output_dir / "rollback_manifest.json",
        "blocked_rule_manifest": output_dir / "blocked_rule_manifest.json",
        "promote_only_ingest_review": output_dir / "promote_only_ingest_review.md",
        "dry_run_report": output_dir / "dry_run_report.json",
    }
    _write_json(paths["promote_only_ingest_plan"], ingest_plan)
    _write_json(paths["promote_only_chunks_preview"], chunk_preview)
    _write_json(paths["ingest_diff_preview"], ingest_diff_preview)
    _write_json(paths["rollback_manifest"], rollback_manifest)
    _write_json(paths["blocked_rule_manifest"], blocked_rule_manifest)
    _write_json(paths["dry_run_report"], dry_run_report)
    paths["promote_only_ingest_review"].write_text(
        _review_markdown(ingest_plan, ingest_diff_preview, blocked_rule_manifest, dry_run_report),
        encoding="utf-8",
    )
    return {key: str(value) for key, value in paths.items()}


def _review_markdown(
    ingest_plan: dict[str, Any],
    diff_preview: dict[str, Any],
    blocked_rule_manifest: dict[str, Any],
    dry_run_report: dict[str, Any],
) -> str:
    lines = [
        "# Manga LP Promote-Only Ingest Dry Run",
        "",
        "Status: dry run only. RAG ingest was not performed.",
        "",
        "## Summary",
        "",
        f"- Input promote_final candidates: {dry_run_report['input_promote_final_count']}",
        f"- Planned chunks: {dry_run_report['planned_chunk_count']}",
        f"- Blocked events: {dry_run_report['blocked_event_count']}",
        f"- Raw archived session jsonl read: {str(dry_run_report['raw_archived_session_jsonl_read']).lower()}",
        f"- RAG ingest performed: {str(dry_run_report['rag_ingest_performed']).lower()}",
        "",
        "## Would Create",
        "",
        f"- Sources: {diff_preview['would_create_counts']['sources']}",
        f"- Chunks: {diff_preview['would_create_counts']['chunks']}",
        f"- Learning records: {diff_preview['would_create_counts']['learning_records']}",
        f"- Insights: {diff_preview['would_create_counts']['insights']}",
        f"- Vectors: {diff_preview['would_create_counts']['vectors']}",
        "",
        "## BLOCKED Rules",
        "",
    ]
    for item in blocked_rule_manifest["blocked_clusters"]:
        lines.append(f"- `{item['cluster_id']}`: {item['block_reason']}")
    lines.extend(
        [
            "",
            "## Human Approval Gate",
            "",
            f"- Require human approval before real ingest: {str(ingest_plan['execution_policy']['require_human_approval_before_real_ingest']).lower()}",
            "- Ingest only from this promote-only plan, not from raw harvest output.",
        ]
    )
    return "\n".join(lines).rstrip() + "\n"


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
