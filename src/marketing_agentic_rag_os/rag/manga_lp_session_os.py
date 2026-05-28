"""Session lifecycle helpers for the manga LP Learning RAG OS."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.manga_lp_learning_harvest import (
    build_learning_score_report,
    build_next_harvest_targets,
    build_promotion_report,
    build_promoted_rag_chunks_preview,
    harvest_learning_candidates,
    write_harvest_outputs,
)
from marketing_agentic_rag_os.rag.manga_lp_self_refine import (
    run_manga_lp_self_refine,
)
from marketing_agentic_rag_os.rag.manga_lp_stage_brief import (
    MangaLPStageBriefRequest,
    build_all_manga_lp_stage_briefs,
    write_all_manga_lp_stage_brief_outputs,
)


SESSION_SOURCE_GLOBS = (
    "final_decision.md",
    "qa-report.md",
    "owner_feedback_abstraction_log.md",
    "panel_intent_map.json",
    "*audit*.json",
    "multilingual_comparison_qa_report.json",
    "squad_beyond_mcp_upload_gate.json",
    "manga_lp_self_refine/manga_lp_self_refine_report.json",
    "manga_lp_self_refine/manga_lp_self_refine_review.md",
    "manga_lp_self_refine/learning_candidates_dry_run.jsonl",
    "**/final_decision.md",
    "**/qa-report.md",
    "**/owner_feedback_abstraction_log.md",
    "**/panel_intent_map.json",
    "**/*audit*.json",
    "**/multilingual_comparison_qa_report.json",
    "**/squad_beyond_mcp_upload_gate.json",
)


@dataclass(frozen=True)
class MangaLPSessionStartResult:
    manifest: dict[str, Any]
    output_paths: dict[str, Any]


@dataclass(frozen=True)
class MangaLPSessionFinishResult:
    source_index: dict[str, Any]
    promotion_report: dict[str, Any]
    knowledge_manifest: dict[str, Any]
    output_paths: dict[str, str]


def start_manga_lp_session(
    *,
    project_id: str,
    product_id: str,
    output_dir: Path,
    learning_project_id: str = "manga-lp-learning-os",
    learning_product_id: str = "cross-project-learning",
    config: RuntimeConfig | None = None,
) -> MangaLPSessionStartResult:
    """Create the production stage briefs that should be read before manga LP work starts."""

    output_dir.mkdir(parents=True, exist_ok=True)
    briefs = build_all_manga_lp_stage_briefs(
        MangaLPStageBriefRequest(
            project_id=project_id,
            product_id=product_id,
            learning_project_id=learning_project_id,
            learning_product_id=learning_product_id,
        ),
        config=config,
    )
    stage_brief_paths = write_all_manga_lp_stage_brief_outputs(briefs=briefs, output_dir=output_dir / "stage_briefs")
    manifest = {
        "status": _overall_status([brief.status for brief in briefs]),
        "project_id": project_id,
        "product_id": product_id,
        "learning_project_id": learning_project_id,
        "learning_product_id": learning_product_id,
        "stage_count": len(briefs),
        "pass_count": sum(1 for brief in briefs if brief.status == "PASS"),
        "review_count": sum(1 for brief in briefs if brief.status == "REVIEW"),
        "blocked_count": sum(1 for brief in briefs if brief.status == "BLOCKED"),
        "must_read_before_production": [
            "stage_briefs/all_stage_briefs.json",
            "stage_briefs/all_stage_brief.md",
        ],
        "next_step": "Use stage briefs before Gemini scripting, Image2 prompt assembly, QA, regeneration, localization, or Squad beyond upload.",
    }
    manifest_path = output_dir / "session_start_manifest.json"
    review_path = output_dir / "session_start_review.md"
    _write_json(manifest_path, manifest)
    review_path.write_text(_start_review_markdown(manifest), encoding="utf-8")
    return MangaLPSessionStartResult(
        manifest=manifest,
        output_paths={
            "session_start_manifest": str(manifest_path),
            "session_start_review": str(review_path),
            "stage_briefs": stage_brief_paths,
        },
    )


def finish_manga_lp_session(
    *,
    repo_root: Path,
    session_dir: Path,
    output_dir: Path,
    max_candidates_per_source: int = 12,
) -> MangaLPSessionFinishResult:
    """Harvest session-local learning candidates without ingesting them into RAG."""

    repo = repo_root.resolve()
    session = session_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    source_index = build_session_learning_source_index(repo_root=repo, session_dir=session)
    candidates = harvest_learning_candidates(
        source_index["sources"],
        repo_root=repo,
        max_candidates_per_source=max_candidates_per_source,
    )
    score_report = build_learning_score_report(candidates)
    promotion_report = build_promotion_report(candidates, source_index)
    promoted_preview = build_promoted_rag_chunks_preview(candidates)
    rejected_safety = [
        {
            "event_id": candidate.event_id,
            "source_path": candidate.source_path,
            "safety_flags": candidate.safety_flags,
            "decision_reason": candidate.decision_reason,
            "concrete_observation": candidate.concrete_observation,
        }
        for candidate in candidates
        if candidate.proposed_decision == "reject" and candidate.safety_flags
    ]
    next_targets = build_next_harvest_targets(source_index, candidates)
    output_paths = write_harvest_outputs(
        output_dir=output_dir,
        source_index=source_index,
        candidates=candidates,
        score_report=score_report,
        promotion_report=promotion_report,
        promoted_preview=promoted_preview,
        rejected_safety=rejected_safety,
        next_targets=next_targets,
    )
    knowledge_manifest = build_session_knowledge_manifest(
        session_dir=session,
        repo_root=repo,
        source_index=source_index,
        candidates=candidates,
        promotion_report=promotion_report,
    )
    manifest_path = output_dir / "session_knowledge_manifest.json"
    manifest_review_path = output_dir / "session_knowledge_manifest.md"
    _write_json(manifest_path, knowledge_manifest)
    manifest_review_path.write_text(_session_knowledge_manifest_markdown(knowledge_manifest), encoding="utf-8")
    output_paths["session_knowledge_manifest"] = str(manifest_path)
    output_paths["session_knowledge_manifest_review"] = str(manifest_review_path)
    session_report_path = output_dir / "session_learning_capture_report.md"
    session_report_path.write_text(_finish_review_markdown(source_index, promotion_report, knowledge_manifest), encoding="utf-8")
    output_paths["session_learning_capture_report"] = str(session_report_path)
    return MangaLPSessionFinishResult(
        source_index=source_index,
        promotion_report=promotion_report,
        knowledge_manifest=knowledge_manifest,
        output_paths=output_paths,
    )


def build_session_learning_source_index(*, repo_root: Path, session_dir: Path) -> dict[str, Any]:
    """Index only the current session deliverable files and skip raw archives."""

    repo = repo_root.resolve()
    session = session_dir.resolve()
    sources: list[dict[str, Any]] = []
    seen: set[Path] = set()
    skipped: list[str] = []
    for pattern in SESSION_SOURCE_GLOBS:
        for path in sorted(session.glob(pattern)):
            if path in seen or not path.is_file():
                continue
            seen.add(path)
            if _is_raw_jsonl(path):
                skipped.append(_display_path(path, repo))
                continue
            sources.append(
                {
                    "source_id": f"session-source-{len(sources) + 1}",
                    "tier": 2,
                    "source_type": _source_type(path),
                    "path": _display_path(path, repo),
                    "reason": "matched current manga LP session deliverable",
                    "related_score": 40,
                    "skipped_reason": "",
                }
            )
    return {
        "status": "completed",
        "scope": "session_dir_only",
        "session_dir": _display_path(session, repo),
        "raw_archived_session_jsonl_read": False,
        "source_count": len(sources),
        "sources": sources,
        "skipped_raw_archived_session_refs": skipped,
    }


def build_session_knowledge_manifest(
    *,
    session_dir: Path,
    repo_root: Path,
    source_index: dict[str, Any],
    candidates: list[Any],
    promotion_report: dict[str, Any],
) -> dict[str, Any]:
    """Summarize closeout learning capture so the next session can use it safely."""

    promote_candidates = [candidate for candidate in candidates if candidate.proposed_decision == "promote"]
    rejected_safety_count = sum(1 for candidate in candidates if candidate.proposed_decision == "reject" and candidate.safety_flags)
    status = "PASS"
    archive_recommendation = "ARCHIVE_OK"
    if source_index.get("source_count", 0) == 0:
        status = "REVIEW"
        archive_recommendation = "HOLD_OPEN"
    elif promotion_report.get("candidate_count", 0) == 0:
        status = "REVIEW"
        archive_recommendation = "HOLD_OPEN"
    elif rejected_safety_count:
        status = "REVIEW"
        archive_recommendation = "HOLD_OPEN"

    top_promote = [
        {
            "event_id": candidate.event_id,
            "stage": candidate.stage,
            "event_type": candidate.event_type,
            "source_path": candidate.source_path,
            "source_line": candidate.source_line,
            "total_score": sum(candidate.scores.values()),
            "abstract_rule": candidate.abstract_rule,
            "prompt_update": candidate.prompt_update,
            "qa_update": candidate.qa_update,
            "next_run_prevention": candidate.next_run_prevention,
            "evidence_refs": candidate.evidence_refs,
        }
        for candidate in promote_candidates[:20]
    ]
    return {
        "status": status,
        "archive_recommendation": archive_recommendation,
        "scope": source_index.get("scope", "session_dir_only"),
        "session_dir": source_index.get("session_dir", ""),
        "rag_ingest_performed": False,
        "raw_archived_session_jsonl_read": False,
        "self_refine": _self_refine_manifest(session_dir=session_dir, repo_root=repo_root),
        "source_count": source_index.get("source_count", 0),
        "candidate_count": promotion_report.get("candidate_count", 0),
        "promote_count": promotion_report.get("promote_count", 0),
        "hold_count": promotion_report.get("hold_count", 0),
        "reject_count": promotion_report.get("reject_count", 0),
        "rejected_safety_count": rejected_safety_count,
        "knowledge_capture_contract": {
            "raw_logs_are_material_not_rag": True,
            "promote_requires_evidence_and_abstraction": True,
            "required_transform": "concrete_observation -> abstract_rule -> prompt_update -> qa_update -> next_run_prevention",
            "searchable_next_time": "Only after a separate promote-only curation/ingest phase.",
        },
        "capture_types": [
            "owner_feedback",
            "before_after_fix_delta",
            "regeneration_reason",
            "image2_prompt_failure_pattern",
            "page_craft_success_or_failure",
            "visible_text_or_script_text_issue",
            "silent_panel_or_character_continuity_qa",
            "multilingual_advertising_manga_naturalness",
            "squad_beyond_upload_preflight_issue",
            "n1_belief_shift_or_cta_resistance_learning",
        ],
        "top_promote_candidates": top_promote,
        "next_actions": [
            "Review top_promote_candidates and hold candidates before any RAG ingest.",
            "Curate duplicates and overly specific observations into reusable rules.",
            "Run a separate promote-only dry-run and ingest only if the curated package passes safety gates.",
            "Use promoted chunks through stage briefs in the next manga LP session.",
        ],
        "blocked_boundaries": [
            "Do not ingest raw archived session JSONL in this closeout pass.",
            "Do not promote secrets, private/client data, raw competitor dialogue, DPro-as-outcome-proof claims, or post-overlay persuasive-copy guidance.",
            "Do not treat hold/reject candidates as searchable production authority.",
        ],
    }


def run_manga_lp_session_self_refine(
    *,
    project_id: str,
    product_id: str,
    repo_root: Path,
    session_dir: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """Run the read-only self-refine dry-run inside the session OS namespace."""

    result = run_manga_lp_self_refine(
        project_id=project_id,
        product_id=product_id,
        repo_root=repo_root,
        session_dir=session_dir,
        output_dir=output_dir,
    )
    return {
        "status": result.report["status"],
        "output_paths": result.output_paths,
        "rag_ingest_performed": result.report["rag_ingest_performed"],
        "raw_archived_session_jsonl_read": result.report["raw_archived_session_jsonl_read"],
    }


def _source_type(path: Path) -> str:
    name = path.name.lower()
    if name == "final_decision.md":
        return "deliverable_final_decision"
    if name == "qa-report.md":
        return "deliverable_qa_report"
    if name == "owner_feedback_abstraction_log.md":
        return "owner_feedback_log"
    if name == "panel_intent_map.json":
        return "panel_intent_map"
    if name == "multilingual_comparison_qa_report.json":
        return "multilingual_qa_report"
    if name == "squad_beyond_mcp_upload_gate.json":
        return "squad_beyond_upload_gate"
    if name == "manga_lp_self_refine_report.json":
        return "self_refine_report"
    if name == "manga_lp_self_refine_review.md":
        return "self_refine_review"
    if name == "learning_candidates_dry_run.jsonl":
        return "self_refine_learning_candidates_dry_run"
    if "audit" in name:
        return "deliverable_audit"
    return "deliverable_report"


def _self_refine_manifest(*, session_dir: Path, repo_root: Path) -> dict[str, Any]:
    report = session_dir / "manga_lp_self_refine" / "manga_lp_self_refine_report.json"
    review = session_dir / "manga_lp_self_refine" / "manga_lp_self_refine_review.md"
    prompt_pack = session_dir / "manga_lp_self_refine" / "manga_lp_self_refine_prompt_pack.md"
    learning_jsonl = session_dir / "manga_lp_self_refine" / "learning_candidates_dry_run.jsonl"
    return {
        "available": report.exists(),
        "report_path": _display_path(report, repo_root) if report.exists() else "",
        "review_path": _display_path(review, repo_root) if review.exists() else "",
        "prompt_pack_path": _display_path(prompt_pack, repo_root) if prompt_pack.exists() else "",
        "learning_candidates_jsonl_path": _display_path(learning_jsonl, repo_root) if learning_jsonl.exists() else "",
        "learning_candidates_jsonl_available": learning_jsonl.exists(),
        "used_as_rag_authority": False,
        "usage": "learning_candidate_material_only",
    }


def _display_path(path: Path, repo_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo_root.resolve()))
    except ValueError:
        return str(path.resolve())


def _overall_status(statuses: list[str]) -> str:
    if any(status == "BLOCKED" for status in statuses):
        return "BLOCKED"
    if any(status == "REVIEW" for status in statuses):
        return "REVIEW"
    return "PASS"


def _is_raw_jsonl(path: Path) -> bool:
    return path.suffix == ".jsonl" and ("archived_sessions" in str(path) or "rollout" in path.name)


def _start_review_markdown(manifest: dict[str, Any]) -> str:
    return (
        "# Manga LP Session Start\n\n"
        f"- Status: `{manifest['status']}`\n"
        f"- Project: `{manifest['project_id']}`\n"
        f"- Product: `{manifest['product_id']}`\n"
        f"- Stages: {manifest['stage_count']}\n"
        f"- PASS: {manifest['pass_count']}\n"
        f"- REVIEW: {manifest['review_count']}\n"
        f"- BLOCKED: {manifest['blocked_count']}\n\n"
        "Read `stage_briefs/all_stage_brief.md` before production work.\n"
    )


def _finish_review_markdown(
    source_index: dict[str, Any],
    promotion_report: dict[str, Any],
    knowledge_manifest: dict[str, Any],
) -> str:
    return (
        "# Manga LP Session Learning Capture\n\n"
        "Status: dry-run review only. RAG ingest was not performed.\n\n"
        f"- Knowledge capture status: `{knowledge_manifest['status']}`\n"
        f"- Archive recommendation: `{knowledge_manifest['archive_recommendation']}`\n"
        f"- Session dir: `{source_index['session_dir']}`\n"
        f"- Sources indexed: {source_index['source_count']}\n"
        f"- Candidates: {promotion_report['candidate_count']}\n"
        f"- Promote candidates: {promotion_report['promote_count']}\n"
        f"- Hold candidates: {promotion_report['hold_count']}\n"
        f"- Reject candidates: {promotion_report['reject_count']}\n"
        f"- Rejected safety findings: {knowledge_manifest['rejected_safety_count']}\n"
        "- Raw archived session JSONL read: `False`\n"
    )


def _session_knowledge_manifest_markdown(manifest: dict[str, Any]) -> str:
    lines = [
        "# Session Knowledge Manifest",
        "",
        "Status: dry-run closeout capture. RAG ingest was not performed.",
        "",
        f"- Knowledge capture status: `{manifest['status']}`",
        f"- Archive recommendation: `{manifest['archive_recommendation']}`",
        f"- Session dir: `{manifest['session_dir']}`",
        f"- Sources indexed: {manifest['source_count']}",
        f"- Candidates: {manifest['candidate_count']}",
        f"- Promote candidates: {manifest['promote_count']}",
        f"- Hold candidates: {manifest['hold_count']}",
        f"- Reject candidates: {manifest['reject_count']}",
        f"- Rejected safety findings: {manifest['rejected_safety_count']}",
        "- RAG ingest performed: `False`",
        "- Raw archived session JSONL read: `False`",
        "",
        "## Self-Refine Review",
        "",
        f"- Available: `{manifest['self_refine']['available']}`",
        f"- Report: `{manifest['self_refine']['report_path'] or 'none'}`",
        f"- Dry-run learning JSONL: `{manifest['self_refine']['learning_candidates_jsonl_path'] or 'none'}`",
        f"- Used as RAG authority: `{manifest['self_refine']['used_as_rag_authority']}`",
        f"- Usage: `{manifest['self_refine']['usage']}`",
        "",
        "## Top Promote Candidates",
        "",
    ]
    if manifest["top_promote_candidates"]:
        for item in manifest["top_promote_candidates"]:
            lines.extend(
                [
                    f"- `{item['event_id']}` ({item['stage']}, score {item['total_score']}): {item['abstract_rule']}",
                    f"  - Prompt: {item['prompt_update']}",
                    f"  - QA: {item['qa_update']}",
                    f"  - Prevention: {item['next_run_prevention']}",
                ]
            )
    else:
        lines.append("- None yet. Review hold candidates and source coverage before archiving.")
    lines.extend(
        [
            "",
            "## Next Actions",
            "",
            *[f"- {item}" for item in manifest["next_actions"]],
            "",
            "## Boundaries",
            "",
            *[f"- {item}" for item in manifest["blocked_boundaries"]],
        ]
    )
    return "\n".join(lines) + "\n"


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
