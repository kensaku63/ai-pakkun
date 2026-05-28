"""Production-facing briefs built from manga LP stage retrieval results."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.rag.manga_lp_stage_retrieval import (
    DEFAULT_LEARNING_PRODUCT_ID,
    DEFAULT_LEARNING_PROJECT_ID,
    SCRIPT_PREBRIEF_STAGE,
    MangaLPStageRetrievalRequest,
    MangaLPStageRetrievalResult,
    retrieve_all_manga_lp_stage_contexts,
    retrieve_manga_lp_stage_context,
)


@dataclass(frozen=True)
class MangaLPStageBriefRequest:
    project_id: str
    product_id: str
    stage: str = SCRIPT_PREBRIEF_STAGE
    learning_project_id: str = DEFAULT_LEARNING_PROJECT_ID
    learning_product_id: str = DEFAULT_LEARNING_PRODUCT_ID
    allow_keyword_fallback: bool = True


@dataclass(frozen=True)
class MangaLPStageBrief:
    stage: str
    status: str
    project_scope: dict[str, str]
    learning_scope: dict[str, str]
    prompt_rules: list[dict[str, Any]] = field(default_factory=list)
    qa_gates: list[dict[str, Any]] = field(default_factory=list)
    blocked_rules: list[dict[str, Any]] = field(default_factory=list)
    next_run_prevention: list[dict[str, Any]] = field(default_factory=list)
    evidence_refs: list[dict[str, Any]] = field(default_factory=list)
    retrieval_audit: dict[str, Any] = field(default_factory=dict)
    source_item_count: int = 0


def build_manga_lp_stage_brief(
    request: MangaLPStageBriefRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> MangaLPStageBrief:
    """Retrieve promoted learning and return a production-facing stage brief."""

    result = retrieve_manga_lp_stage_context(
        MangaLPStageRetrievalRequest(
            project_id=request.project_id,
            product_id=request.product_id,
            stage=request.stage,
            learning_project_id=request.learning_project_id,
            learning_product_id=request.learning_product_id,
            allow_keyword_fallback=request.allow_keyword_fallback,
        ),
        config=config,
        store=store,
    )
    return stage_brief_from_retrieval_result(result)


def build_all_manga_lp_stage_briefs(
    request: MangaLPStageBriefRequest,
    *,
    stages: list[str] | tuple[str, ...] | None = None,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> list[MangaLPStageBrief]:
    """Build production-facing briefs for every requested retrieval stage."""

    results = retrieve_all_manga_lp_stage_contexts(
        MangaLPStageRetrievalRequest(
            project_id=request.project_id,
            product_id=request.product_id,
            stage=request.stage,
            learning_project_id=request.learning_project_id,
            learning_product_id=request.learning_product_id,
            allow_keyword_fallback=request.allow_keyword_fallback,
        ),
        stages=stages,
        config=config,
        store=store,
    )
    return [stage_brief_from_retrieval_result(result) for result in results]


def stage_brief_from_retrieval_result(result: MangaLPStageRetrievalResult) -> MangaLPStageBrief:
    """Adapt raw retrieval items into prompt, QA, blocker, and prevention instructions."""

    return MangaLPStageBrief(
        stage=result.stage,
        status=str(result.audit.get("status") or "REVIEW"),
        project_scope={str(key): str(value) for key, value in result.project_scope.items()},
        learning_scope={str(key): str(value) for key, value in result.learning_scope.items()},
        prompt_rules=_instruction_list(result.items, "prompt_update"),
        qa_gates=_instruction_list(result.items, "qa_update"),
        blocked_rules=_blocked_rules(result.blocked_rule_items),
        next_run_prevention=_instruction_list(result.items, "next_run_prevention"),
        evidence_refs=_evidence_refs(result.items),
        retrieval_audit=result.audit,
        source_item_count=len(result.items),
    )


def stage_brief_from_retrieval_payload(payload: dict[str, Any]) -> MangaLPStageBrief:
    """Build a stage brief from a serialized stage_retrieval_context.json payload."""

    result = MangaLPStageRetrievalResult(
        stage=str(payload.get("stage") or payload.get("audit", {}).get("stage") or SCRIPT_PREBRIEF_STAGE),
        profile=payload.get("profile") if isinstance(payload.get("profile"), dict) else {},
        project_scope=payload.get("project_scope") if isinstance(payload.get("project_scope"), dict) else {},
        learning_scope=payload.get("learning_scope") if isinstance(payload.get("learning_scope"), dict) else {},
        items=payload.get("items") if isinstance(payload.get("items"), list) else [],
        blocked_rule_items=payload.get("blocked_rule_items")
        if isinstance(payload.get("blocked_rule_items"), list)
        else [],
        query_results=payload.get("query_results") if isinstance(payload.get("query_results"), list) else [],
        audit=payload.get("audit") if isinstance(payload.get("audit"), dict) else {"status": "REVIEW"},
    )
    return stage_brief_from_retrieval_result(result)


def write_manga_lp_stage_brief_outputs(
    *,
    brief: MangaLPStageBrief,
    output_dir: Path,
) -> dict[str, str]:
    """Write standard production brief artifacts next to retrieval eval outputs."""

    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "stage_brief": output_dir / "stage_brief.json",
        "stage_brief_review": output_dir / "stage_brief.md",
    }
    _write_json(paths["stage_brief"], asdict(brief))
    paths["stage_brief_review"].write_text(_brief_markdown(brief), encoding="utf-8")
    return {key: str(value) for key, value in paths.items()}


def write_all_manga_lp_stage_brief_outputs(
    *,
    briefs: list[MangaLPStageBrief],
    output_dir: Path,
) -> dict[str, Any]:
    """Write all-stage production briefs and per-stage detail folders."""

    output_dir.mkdir(parents=True, exist_ok=True)
    stage_outputs = {
        brief.stage: write_manga_lp_stage_brief_outputs(brief=brief, output_dir=output_dir / brief.stage)
        for brief in briefs
    }
    summary = {
        "status": _overall_status(briefs),
        "stage_count": len(briefs),
        "pass_count": sum(1 for brief in briefs if brief.status == "PASS"),
        "review_count": sum(1 for brief in briefs if brief.status == "REVIEW"),
        "blocked_count": sum(1 for brief in briefs if brief.status == "BLOCKED"),
        "stage_order": [brief.stage for brief in briefs],
        "briefs": [asdict(brief) for brief in briefs],
    }
    paths = {
        "all_stage_briefs": output_dir / "all_stage_briefs.json",
        "all_stage_brief_review": output_dir / "all_stage_brief.md",
    }
    _write_json(paths["all_stage_briefs"], summary)
    paths["all_stage_brief_review"].write_text(_all_stage_brief_markdown(summary), encoding="utf-8")
    return {
        "all_stage_briefs": str(paths["all_stage_briefs"]),
        "all_stage_brief_review": str(paths["all_stage_brief_review"]),
        "stage_outputs": stage_outputs,
    }


def _instruction_list(items: list[dict[str, Any]], field_name: str) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for item in items:
        instruction = str(item.get(field_name) or item.get("text") or "").strip()
        if not instruction:
            continue
        key = (str(item.get("cluster_id") or ""), instruction)
        if key in seen:
            continue
        seen.add(key)
        entries.append(_instruction_entry(item, instruction=instruction))
    return entries


def _blocked_rules(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    for item in items:
        instruction = str(item.get("qa_update") or item.get("text") or "").strip()
        entries.append(
            {
                **_instruction_entry(item, instruction=instruction),
                "blocked_if_failed": True,
                "rule_strength": str(item.get("rule_strength") or "blocked"),
            }
        )
    return entries


def _instruction_entry(item: dict[str, Any], *, instruction: str) -> dict[str, Any]:
    return {
        "cluster_id": str(item.get("cluster_id") or ""),
        "domain": str(item.get("domain") or ""),
        "chunk_id": str(item.get("chunk_id") or ""),
        "chunk_type": str(item.get("chunk_type") or ""),
        "instruction": instruction,
        "source_artifact_paths": _string_list(item.get("source_artifact_paths")),
        "retrieval_sources": _string_list(item.get("retrieval_sources")),
    }


def _evidence_refs(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    refs: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in items:
        chunk_id = str(item.get("chunk_id") or "")
        if not chunk_id or chunk_id in seen:
            continue
        seen.add(chunk_id)
        refs.append(
            {
                "chunk_id": chunk_id,
                "cluster_id": str(item.get("cluster_id") or ""),
                "domain": str(item.get("domain") or ""),
                "source_artifact_paths": _string_list(item.get("source_artifact_paths")),
                "retrieval_sources": _string_list(item.get("retrieval_sources")),
            }
        )
    return refs


def _brief_markdown(brief: MangaLPStageBrief) -> str:
    lines = [
        "# Manga LP Stage Brief",
        "",
        f"- Stage: `{brief.stage}`",
        f"- Status: `{brief.status}`",
        f"- Source items: {brief.source_item_count}",
        f"- Prompt rules: {len(brief.prompt_rules)}",
        f"- QA gates: {len(brief.qa_gates)}",
        f"- BLOCKED rules: {len(brief.blocked_rules)}",
        f"- Next-run prevention rules: {len(brief.next_run_prevention)}",
        "",
        "## BLOCKED Rules",
        "",
    ]
    for item in brief.blocked_rules:
        lines.append(f"- `{item['cluster_id']}`: {item['instruction']}")
    lines.extend(["", "## Prompt Rules", ""])
    for item in brief.prompt_rules:
        lines.append(f"- `{item['cluster_id']}`: {item['instruction']}")
    lines.extend(["", "## QA Gates", ""])
    for item in brief.qa_gates:
        lines.append(f"- `{item['cluster_id']}`: {item['instruction']}")
    lines.extend(["", "## Next-Run Prevention", ""])
    for item in brief.next_run_prevention:
        lines.append(f"- `{item['cluster_id']}`: {item['instruction']}")
    return "\n".join(lines).rstrip() + "\n"


def _all_stage_brief_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Manga LP All-Stage Brief",
        "",
        f"- Status: `{summary['status']}`",
        f"- Stages: {summary['stage_count']}",
        f"- PASS: {summary['pass_count']}",
        f"- REVIEW: {summary['review_count']}",
        f"- BLOCKED: {summary['blocked_count']}",
        "",
        "## Stage Briefs",
        "",
    ]
    for brief in summary["briefs"]:
        lines.append(
            f"- `{brief['stage']}`: `{brief['status']}` "
            f"({len(brief['prompt_rules'])} prompt rules, "
            f"{len(brief['qa_gates'])} QA gates, "
            f"{len(brief['blocked_rules'])} BLOCKED rules)"
        )
    return "\n".join(lines).rstrip() + "\n"


def _overall_status(briefs: list[MangaLPStageBrief]) -> str:
    if any(brief.status == "BLOCKED" for brief in briefs):
        return "BLOCKED"
    if any(brief.status == "REVIEW" for brief in briefs):
        return "REVIEW"
    return "PASS"


def _string_list(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value if str(item)]
    if isinstance(value, tuple):
        return [str(item) for item in value if str(item)]
    if value:
        return [str(value)]
    return []


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
