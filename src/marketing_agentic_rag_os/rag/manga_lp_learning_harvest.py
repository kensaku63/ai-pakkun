"""Dry-run harvester for manga LP Learning RAG candidates.

This module indexes prior session summaries and deliverable reports, extracts
candidate learning events, scores them, and emits review artifacts. It never
ingests into RAG and intentionally skips raw archived session jsonl in the first
harvest pass.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
from typing import Any

from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.rag.manga_lp_learning import (
    EVENT_CHUNK_TYPE_MAP,
    EVENT_DOMAIN_MAP,
    HOLD,
    PROMOTE,
    REJECT,
    judge_learning_event,
    normalize_learning_event,
    promoted_learning_chunk,
)


DEFAULT_TIER1_REPO_PATHS = (
    "docs/distribution_run_log.md",
    ".agents/skills/session-closeout/references/manga_lp_feedback_learning_playbook.md",
    ".agents/skills/manga-lp-orchestrator/references/manga_lp_learning_rag_design.md",
    ".agents/skills/manga-lp-orchestrator/references/manga_lp_script_excellence_rubric.md",
    ".agents/skills/market-analysis-rag-builder/references/marketing_strategy_rag_connection.md",
)
DEFAULT_DELIVERABLE_GLOBS = (
    "deliverables/**/final_decision.md",
    "deliverables/**/qa-report.md",
    "deliverables/**/owner_feedback_abstraction_log.md",
    "deliverables/**/panel_intent_map.json",
    "deliverables/**/*audit*.json",
    "deliverables/**/multilingual_comparison_qa_report.json",
    "deliverables/**/squad_beyond_mcp_upload_gate.json",
)
HARVEST_KEYWORDS = (
    "manga",
    "manga lp",
    "manga_lp",
    "漫画",
    "漫画LP",
    "comic",
    "gemini",
    "script",
    "script_text",
    "visible_text",
    "title_call",
    "title-call",
    "タイトルコール",
    "golden circle",
    "why -> how -> what",
    "paradigm",
    "パラダイム",
    "belief",
    "new cognition",
    "n1",
    "cta",
    "open loop",
    "page rhythm",
    "panel_intent",
    "silent panel",
    "無言コマ",
    "character_availability",
    "キャラ",
    "owner feedback",
    "owner_feedback",
    "オーナー",
    "qa",
    "audit",
    "blocked",
    "regeneration",
    "再生成",
    "image2",
    "multilingual",
    "多言語",
    "localization",
    "squad beyond",
    "article_uid",
    "upload_external_photos",
    "error_photo_data",
    "dpro",
    "market_observation",
    "post-overlay",
    "html/css",
    "pillow",
    "canvas",
)
RAW_ARCHIVE_PATTERN = re.compile(r"(/[^\s,)]+archived_sessions/[^\s,)]+\.jsonl|rollout_path=([^\s,)]+\.jsonl))")
ROLLOUT_SUMMARY_PATTERN = re.compile(r"rollout_summaries/[^\s,)]+\.md")
MAX_READ_BYTES = 450_000


@dataclass(frozen=True)
class LearningHarvestSource:
    source_id: str
    tier: int
    source_type: str
    path: str
    reason: str
    related_score: int
    skipped_reason: str = ""


@dataclass(frozen=True)
class LearningHarvestCandidate:
    event_id: str
    source_type: str
    source_path: str
    session_or_deliverable_id: str
    event_type: str
    stage: str
    concrete_observation: str
    abstract_rule: str
    prompt_update: str
    qa_update: str
    next_run_prevention: str
    evidence_refs: list[str]
    suggested_domain: str
    suggested_chunk_type: str
    safety_flags: list[str]
    scores: dict[str, int]
    proposed_decision: str
    decision_reason: str
    source_line: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MangaLPLearningHarvestResult:
    source_index: dict[str, Any]
    candidates: list[dict[str, Any]]
    score_report: dict[str, Any]
    promotion_report: dict[str, Any]
    promoted_rag_chunks_preview: list[dict[str, Any]]
    rejected_safety_findings: list[dict[str, Any]]
    next_harvest_targets: dict[str, Any]
    output_paths: dict[str, str]


def run_manga_lp_learning_harvest(
    *,
    repo_root: Path,
    output_dir: Path,
    memory_path: Path | None = None,
    rollout_summaries_dir: Path | None = None,
    max_tier2_sources: int = 80,
    max_candidates_per_source: int = 12,
) -> MangaLPLearningHarvestResult:
    """Run a dry harvest and write review artifacts without RAG ingest."""

    repo = repo_root.resolve()
    memory = memory_path or Path.home() / ".codex" / "memories" / "MEMORY.md"
    summaries_dir = rollout_summaries_dir or memory.parent / "rollout_summaries"
    output_dir.mkdir(parents=True, exist_ok=True)

    source_index = build_learning_source_index(
        repo_root=repo,
        memory_path=memory,
        rollout_summaries_dir=summaries_dir,
        max_tier2_sources=max_tier2_sources,
    )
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
        if candidate.proposed_decision == REJECT and candidate.safety_flags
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
    return MangaLPLearningHarvestResult(
        source_index=source_index,
        candidates=[asdict(candidate) for candidate in candidates],
        score_report=score_report,
        promotion_report=promotion_report,
        promoted_rag_chunks_preview=promoted_preview,
        rejected_safety_findings=rejected_safety,
        next_harvest_targets=next_targets,
        output_paths=output_paths,
    )


def build_learning_source_index(
    *,
    repo_root: Path,
    memory_path: Path,
    rollout_summaries_dir: Path,
    max_tier2_sources: int = 80,
) -> dict[str, Any]:
    """Index Tier 1 and related Tier 2 sources without reading raw jsonl."""

    sources: list[LearningHarvestSource] = []
    skipped_raw_refs: list[str] = []
    repo = repo_root.resolve()

    if memory_path.exists():
        text = _read_text_limited(memory_path)
        sources.append(_source(memory_path, 1, "memory_index", repo, "primary memory index", _related_score(text, str(memory_path))))
        skipped_raw_refs.extend(_raw_archive_refs(text))
        for ref in sorted(set(ROLLOUT_SUMMARY_PATTERN.findall(text))):
            summary_path = rollout_summaries_dir.parent / ref
            if summary_path.exists():
                summary_text = _read_text_limited(summary_path)
                score = _related_score(summary_text, str(summary_path))
                if score > 0:
                    sources.append(_source(summary_path, 2, "rollout_summary", repo, "referenced by MEMORY.md", score))

    for relative in DEFAULT_TIER1_REPO_PATHS:
        path = repo / relative
        if not path.exists():
            continue
        text = _read_text_limited(path)
        sources.append(_source(path, 1, _repo_tier1_source_type(path), repo, "tier1 repo document", _related_score(text, relative)))
        skipped_raw_refs.extend(_raw_archive_refs(text))
        for ref in sorted(set(ROLLOUT_SUMMARY_PATTERN.findall(text))):
            summary_path = rollout_summaries_dir.parent / ref
            if summary_path.exists():
                summary_text = _read_text_limited(summary_path)
                score = _related_score(summary_text, str(summary_path))
                if score > 0:
                    sources.append(_source(summary_path, 2, "rollout_summary", repo, f"referenced by {relative}", score))

    deliverable_sources: list[LearningHarvestSource] = []
    for pattern in DEFAULT_DELIVERABLE_GLOBS:
        for path in sorted(repo.glob(pattern)):
            if _is_raw_archived_session(path):
                skipped_raw_refs.append(str(path))
                continue
            text = _read_text_limited(path)
            score = _related_score(text, str(path))
            if score <= 0:
                continue
            deliverable_sources.append(_source(path, 2, _deliverable_source_type(path), repo, f"matched {pattern}", score))
    deliverable_sources = sorted(deliverable_sources, key=lambda item: (-item.related_score, item.path))[:max_tier2_sources]
    sources.extend(deliverable_sources)

    deduped = _dedupe_sources(sources)
    counts: dict[str, int] = {}
    for item in deduped:
        counts[f"tier_{item.tier}"] = counts.get(f"tier_{item.tier}", 0) + 1
        counts[item.source_type] = counts.get(item.source_type, 0) + 1
    return {
        "status": "completed",
        "raw_archived_session_jsonl_read": False,
        "sources": [asdict(item) for item in deduped],
        "source_count": len(deduped),
        "tier_counts": counts,
        "skipped_raw_archived_session_refs": sorted(set(skipped_raw_refs)),
    }


def harvest_learning_candidates(
    sources: list[dict[str, Any]],
    *,
    repo_root: Path,
    max_candidates_per_source: int = 12,
) -> list[LearningHarvestCandidate]:
    """Extract candidate learning events from indexed non-raw sources."""

    candidates: list[LearningHarvestCandidate] = []
    seen_observations: set[str] = set()
    for source in sources:
        path = Path(source["path"])
        if not path.is_absolute():
            path = repo_root / path
        if _is_raw_archived_session(path):
            continue
        if not path.exists():
            continue
        lines = _document_lines(path)
        emitted_for_source = 0
        for line_no, line in lines:
            if emitted_for_source >= max_candidates_per_source:
                break
            normalized_line = _clean_line(line)
            if not _is_candidate_line(normalized_line):
                continue
            event_type = _event_type_for(normalized_line, str(source.get("source_type", "")))
            stage = _stage_for(normalized_line, event_type)
            abstract_rule = _abstract_rule_for(normalized_line, event_type)
            prompt_update, qa_update, next_run_prevention = _updates_for(normalized_line, event_type)
            evidence_refs = [source["path"]]
            event_payload = {
                "session_id": _session_or_deliverable_id(path),
                "event_type": event_type,
                "stage": stage,
                "concrete_observation": normalized_line,
                "abstract_rule": abstract_rule,
                "prompt_update": prompt_update,
                "qa_update": qa_update,
                "next_run_prevention": next_run_prevention,
                "evidence_refs": evidence_refs,
                "metadata": {
                    "domain": EVENT_DOMAIN_MAP.get(event_type, "manga_lp_session_learning"),
                    "chunk_type": EVENT_CHUNK_TYPE_MAP.get(event_type, "session_learning_rule"),
                    "source_type": source.get("source_type", ""),
                    "source_path": source["path"],
                    "source_line": line_no,
                },
            }
            normalized_event = normalize_learning_event(event_payload)
            safety_flags = sorted({*normalized_event.safety_flags, *_additional_safety_flags(normalized_line, path)})
            scores = _scores_for(normalized_line, source, event_type, safety_flags)
            proposed_decision, reason = _decision_for(scores, safety_flags)
            event_payload["promotion_decision"] = proposed_decision
            event_payload["decision_reason"] = reason
            event_payload["safety_flags"] = safety_flags
            normalized_event = normalize_learning_event(event_payload)
            decision_from_gate, gate_reason = judge_learning_event(normalized_event)
            if decision_from_gate == REJECT and proposed_decision != REJECT:
                proposed_decision = REJECT
                reason = gate_reason
            elif decision_from_gate == HOLD and proposed_decision == PROMOTE:
                proposed_decision = HOLD
                reason = gate_reason
            dedupe_key = f"{event_type}:{abstract_rule}:{normalized_line[:160]}"
            if dedupe_key in seen_observations:
                continue
            seen_observations.add(dedupe_key)
            candidate = LearningHarvestCandidate(
                event_id=stable_id("mlhc", source["path"], line_no, event_type, normalized_line),
                source_type=str(source.get("source_type", "")),
                source_path=source["path"],
                session_or_deliverable_id=_session_or_deliverable_id(path),
                event_type=event_type,
                stage=stage,
                concrete_observation=normalized_line,
                abstract_rule=abstract_rule,
                prompt_update=prompt_update,
                qa_update=qa_update,
                next_run_prevention=next_run_prevention,
                evidence_refs=evidence_refs,
                suggested_domain=EVENT_DOMAIN_MAP.get(event_type, "manga_lp_session_learning"),
                suggested_chunk_type=EVENT_CHUNK_TYPE_MAP.get(event_type, "session_learning_rule"),
                safety_flags=safety_flags,
                scores=scores,
                proposed_decision=proposed_decision,
                decision_reason=reason,
                source_line=line_no,
                metadata={
                    "source_tier": source.get("tier"),
                    "source_related_score": source.get("related_score"),
                    "dry_run_only": True,
                    "rag_ingest_performed": False,
                },
            )
            candidates.append(candidate)
            emitted_for_source += 1
    return sorted(candidates, key=lambda item: (_decision_rank(item.proposed_decision), -sum(item.scores.values()), item.source_path, item.source_line))


def build_learning_score_report(candidates: list[LearningHarvestCandidate]) -> dict[str, Any]:
    by_decision: dict[str, int] = {PROMOTE: 0, HOLD: 0, REJECT: 0}
    by_type: dict[str, int] = {}
    for candidate in candidates:
        by_decision[candidate.proposed_decision] = by_decision.get(candidate.proposed_decision, 0) + 1
        by_type[candidate.event_type] = by_type.get(candidate.event_type, 0) + 1
    top = [
        {
            "event_id": candidate.event_id,
            "decision": candidate.proposed_decision,
            "total_score": sum(candidate.scores.values()),
            "scores": candidate.scores,
            "source_path": candidate.source_path,
            "observation": candidate.concrete_observation,
            "abstract_rule": candidate.abstract_rule,
        }
        for candidate in candidates
        if candidate.proposed_decision == PROMOTE
    ][:20]
    return {
        "status": "completed",
        "candidate_count": len(candidates),
        "decision_counts": by_decision,
        "event_type_counts": by_type,
        "score_thresholds": _score_thresholds(),
        "top_promote_candidates": top,
    }


def build_promotion_report(candidates: list[LearningHarvestCandidate], source_index: dict[str, Any]) -> dict[str, Any]:
    reject_reasons: dict[str, int] = {}
    for candidate in candidates:
        if candidate.proposed_decision != REJECT:
            continue
        key = candidate.safety_flags[0] if candidate.safety_flags else candidate.decision_reason
        reject_reasons[key] = reject_reasons.get(key, 0) + 1
    return {
        "status": "dry_run_review_only",
        "rag_ingest_performed": False,
        "raw_archived_session_jsonl_read": False,
        "source_count": source_index.get("source_count", 0),
        "candidate_count": len(candidates),
        "promote_count": sum(1 for item in candidates if item.proposed_decision == PROMOTE),
        "hold_count": sum(1 for item in candidates if item.proposed_decision == HOLD),
        "reject_count": sum(1 for item in candidates if item.proposed_decision == REJECT),
        "reject_reason_counts": reject_reasons,
        "decisions": [
            {
                "event_id": candidate.event_id,
                "decision": candidate.proposed_decision,
                "reason": candidate.decision_reason,
                "total_score": sum(candidate.scores.values()),
                "source_path": candidate.source_path,
                "safety_flags": candidate.safety_flags,
            }
            for candidate in candidates
        ],
    }


def build_promoted_rag_chunks_preview(candidates: list[LearningHarvestCandidate]) -> list[dict[str, Any]]:
    preview: list[dict[str, Any]] = []
    for candidate in candidates:
        if candidate.proposed_decision != PROMOTE:
            continue
        chunk = promoted_learning_chunk(_candidate_to_learning_event_payload(candidate))
        if chunk is not None:
            values = asdict(chunk)
            values["dry_run_only"] = True
            values["rag_ingest_performed"] = False
            preview.append(values)
    return preview


def build_next_harvest_targets(source_index: dict[str, Any], candidates: list[LearningHarvestCandidate]) -> dict[str, Any]:
    hold_sources = sorted({candidate.source_path for candidate in candidates if candidate.proposed_decision == HOLD})
    return {
        "raw_archived_session_jsonl": {
            "status": "not_read_in_this_phase",
            "candidate_refs": source_index.get("skipped_raw_archived_session_refs", []),
            "reason": "Raw logs remain cold storage. Read only in a later approved phase with redaction and sampling.",
        },
        "hold_sources_to_review": hold_sources[:40],
        "recommended_next_step": "Review TOP promote candidates manually, then run an explicit promote-only ingest phase if approved.",
    }


def write_harvest_outputs(
    *,
    output_dir: Path,
    source_index: dict[str, Any],
    candidates: list[LearningHarvestCandidate],
    score_report: dict[str, Any],
    promotion_report: dict[str, Any],
    promoted_preview: list[dict[str, Any]],
    rejected_safety: list[dict[str, Any]],
    next_targets: dict[str, Any],
) -> dict[str, str]:
    paths = {
        "learning_source_index": output_dir / "learning_source_index.json",
        "learning_candidates": output_dir / "learning_candidates.jsonl",
        "learning_score_report": output_dir / "learning_score_report.json",
        "promotion_review": output_dir / "promotion_review.md",
        "promotion_report": output_dir / "promotion_report.json",
        "promoted_rag_chunks_preview": output_dir / "promoted_rag_chunks.preview.json",
        "rejected_safety_findings": output_dir / "rejected_safety_findings.json",
        "next_harvest_targets": output_dir / "next_harvest_targets.md",
    }
    _write_json(paths["learning_source_index"], source_index)
    paths["learning_candidates"].write_text(
        "\n".join(json.dumps(asdict(candidate), ensure_ascii=False, sort_keys=True) for candidate in candidates) + ("\n" if candidates else ""),
        encoding="utf-8",
    )
    _write_json(paths["learning_score_report"], score_report)
    _write_json(paths["promotion_report"], promotion_report)
    _write_json(paths["promoted_rag_chunks_preview"], promoted_preview)
    _write_json(paths["rejected_safety_findings"], rejected_safety)
    paths["promotion_review"].write_text(_promotion_review_markdown(candidates, promotion_report), encoding="utf-8")
    paths["next_harvest_targets"].write_text(_next_targets_markdown(next_targets), encoding="utf-8")
    return {key: str(value) for key, value in paths.items()}


def _candidate_to_learning_event_payload(candidate: LearningHarvestCandidate) -> dict[str, Any]:
    return {
        "event_id": candidate.event_id,
        "session_id": candidate.session_or_deliverable_id,
        "event_type": candidate.event_type,
        "stage": candidate.stage,
        "concrete_observation": candidate.concrete_observation,
        "abstract_rule": candidate.abstract_rule,
        "prompt_update": candidate.prompt_update,
        "qa_update": candidate.qa_update,
        "next_run_prevention": candidate.next_run_prevention,
        "evidence_refs": candidate.evidence_refs,
        "promotion_decision": candidate.proposed_decision,
        "decision_reason": candidate.decision_reason,
        "safety_flags": candidate.safety_flags,
        "metadata": {
            "domain": candidate.suggested_domain,
            "chunk_type": candidate.suggested_chunk_type,
            "source_path": candidate.source_path,
            "source_type": candidate.source_type,
            "source_line": candidate.source_line,
            "scores": candidate.scores,
            **candidate.metadata,
        },
    }


def _source(path: Path, tier: int, source_type: str, repo_root: Path, reason: str, score: int) -> LearningHarvestSource:
    display_path = _display_path(path, repo_root)
    return LearningHarvestSource(
        source_id=stable_id("lhs", tier, source_type, display_path),
        tier=tier,
        source_type=source_type,
        path=display_path,
        reason=reason,
        related_score=score,
    )


def _dedupe_sources(sources: list[LearningHarvestSource]) -> list[LearningHarvestSource]:
    seen: set[str] = set()
    deduped: list[LearningHarvestSource] = []
    for source in sorted(sources, key=lambda item: (item.tier, -item.related_score, item.path)):
        if source.path in seen:
            continue
        seen.add(source.path)
        deduped.append(source)
    return deduped


def _repo_tier1_source_type(path: Path) -> str:
    if path.name == "documentation.md":
        return "documentation"
    if "rubric" in path.name:
        return "script_rubric"
    if "connection" in path.name:
        return "strategy_connection_doc"
    if "design" in path.name:
        return "learning_design_doc"
    return "learning_playbook"


def _deliverable_source_type(path: Path) -> str:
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
    if "audit" in name:
        return "deliverable_audit"
    return "deliverable_report"


def _display_path(path: Path, repo_root: Path) -> str:
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(repo_root.resolve()))
    except ValueError:
        return str(resolved)


def _read_text_limited(path: Path, max_bytes: int = MAX_READ_BYTES) -> str:
    if _is_raw_archived_session(path):
        return ""
    data = path.read_bytes()[:max_bytes]
    return data.decode("utf-8", errors="ignore")


def _document_lines(path: Path) -> list[tuple[int, str]]:
    text = _read_text_limited(path)
    if path.suffix.lower() != ".json":
        return [(index, line) for index, line in enumerate(text.splitlines(), start=1)]
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return [(index, line) for index, line in enumerate(text.splitlines(), start=1)]
    flattened: list[tuple[int, str]] = []
    for index, line in enumerate(_flatten_json_lines(payload), start=1):
        flattened.append((index, line))
    return flattened


def _flatten_json_lines(value: Any, prefix: str = "") -> list[str]:
    lines: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            next_prefix = f"{prefix}.{key}" if prefix else str(key)
            lines.extend(_flatten_json_lines(item, next_prefix))
    elif isinstance(value, list):
        for index, item in enumerate(value[:80]):
            next_prefix = f"{prefix}[{index}]"
            lines.extend(_flatten_json_lines(item, next_prefix))
    else:
        text = str(value)
        if text.strip():
            lines.append(f"{prefix}: {text[:320]}")
    return lines


def _raw_archive_refs(text: str) -> list[str]:
    refs: list[str] = []
    for match in RAW_ARCHIVE_PATTERN.finditer(text):
        refs.append(match.group(2) or match.group(1))
    return refs


def _related_score(text: str, path_hint: str) -> int:
    lowered = f"{path_hint}\n{text[:12000]}".lower()
    score = 0
    for keyword in HARVEST_KEYWORDS:
        if keyword.lower() in lowered:
            score += 1
    return min(score, 40)


def _is_candidate_line(line: str) -> bool:
    if len(line) < 28:
        return False
    lowered = line.lower()
    if not any(keyword.lower() in lowered for keyword in HARVEST_KEYWORDS):
        return False
    if lowered.startswith("|---") or lowered in {"changes:", "verification:", "results:"}:
        return False
    return True


def _clean_line(line: str) -> str:
    cleaned = re.sub(r"\s+", " ", line).strip()
    cleaned = re.sub(r"^[-*]\s+", "", cleaned)
    cleaned = cleaned.strip("| ")
    return cleaned[:700]


def _event_type_for(line: str, source_type: str) -> str:
    lowered = line.lower()
    if "owner" in lowered or "オーナー" in line or "fb" in lowered:
        return "owner_feedback"
    if "squad beyond" in lowered or "article_uid" in lowered or "upload_external_photos" in lowered or "error_photo_data" in lowered:
        return "upload_ops"
    if "multilingual" in lowered or "localization" in lowered or "多言語" in line or "翻訳" in line:
        return "multilingual_qa"
    if "regeneration" in lowered or "regenerate" in lowered or "再生成" in line:
        return "regeneration"
    if "gemini" in lowered or "script" in lowered or "セリフ" in line or "title_call" in lowered or "golden circle" in lowered or "paradigm" in lowered:
        return "script_revision"
    if "n1" in lowered or "belief" in lowered or "新認知" in line or "strategy" in lowered or "market_observation" in lowered:
        return "strategy_revision"
    if "qa" in lowered or "audit" in lowered or "blocked" in lowered or "silent panel" in lowered or "無言コマ" in line or "character" in lowered:
        return "qa_failure"
    if "psychology" in lowered or "sales writing" in lowered or "drm" in lowered:
        return "knowhow_revision"
    if "audit" in source_type or "qa" in source_type:
        return "qa_failure"
    return "owner_feedback"


def _stage_for(line: str, event_type: str) -> str:
    lowered = line.lower()
    if event_type == "upload_ops":
        return "upload"
    if event_type == "multilingual_qa":
        return "localization"
    if event_type == "regeneration":
        return "regeneration"
    if "image2" in lowered or "prompt" in lowered:
        return "image2_prompt"
    if "qa" in lowered or "audit" in lowered or "blocked" in lowered:
        return "qa"
    if event_type in {"script_revision", "strategy_revision", "knowhow_revision"}:
        return "script"
    return "session_review"


def _abstract_rule_for(line: str, event_type: str) -> str:
    prefix_by_type = {
        "owner_feedback": "Convert concrete owner feedback into a reusable prompt and QA prevention rule",
        "qa_failure": "Treat this QA failure pattern as a reusable prevention rule",
        "regeneration": "Use regeneration reasons as prompt repair rules before the next Image2 run",
        "script_revision": "Use this script insight to strengthen Gemini manga LP direction",
        "multilingual_qa": "Judge localized manga LP output as advertising manga, not literal translation",
        "upload_ops": "Treat Squad beyond upload findings as a draft-upload gate rule",
        "strategy_revision": "Use this strategy insight to improve N1 belief-shift design",
        "knowhow_revision": "Use this know-how as an ethical psychology or sales-writing rule",
    }
    return f"{prefix_by_type.get(event_type, 'Use this session learning as a reusable manga LP rule')}: {line}"


def _updates_for(line: str, event_type: str) -> tuple[str, str, str]:
    prompt_update = ""
    qa_update = ""
    next_run = ""
    if event_type in {"script_revision", "strategy_revision", "knowhow_revision"}:
        prompt_update = f"Add to Gemini script brief when relevant: {line}"
        qa_update = f"Audit script output for this rule: {line}"
        next_run = "Retrieve promoted script/strategy learnings before Gemini scripting."
    elif event_type in {"qa_failure", "regeneration", "owner_feedback"}:
        prompt_update = f"Adjust prompt planning to prevent recurrence: {line}"
        qa_update = f"Add or strengthen QA check for: {line}"
        next_run = "Review this rule before Image2 prompt finalization and post-generation QA."
    elif event_type == "multilingual_qa":
        prompt_update = f"Add localization direction for advertising manga naturalness: {line}"
        qa_update = f"Check localized CTA tone, cultural naturalness, and side-by-side readability: {line}"
        next_run = "Create multilingual comparison QA before approving localized manga LP variants."
    elif event_type == "upload_ops":
        qa_update = f"Add Squad beyond draft upload gate check: {line}"
        next_run = "Verify MCP auth, concrete article_uid, upload_external_photos, and error_photo_data before upload."
    return prompt_update, qa_update, next_run


def _scores_for(line: str, source: dict[str, Any], event_type: str, safety_flags: list[str]) -> dict[str, int]:
    if safety_flags:
        return {
            "evidence_strength": 0,
            "reuse_value": 0,
            "actionability": 0,
            "belief_shift_impact": 0,
            "script_excellence_impact": 0,
            "qa_prevention_value": 0,
            "abstraction_quality": 0,
        }
    source_type = str(source.get("source_type", ""))
    line_lower = line.lower()
    evidence = 4 if source_type in {"owner_feedback_log", "deliverable_qa_report", "deliverable_audit", "deliverable_final_decision"} else 3
    if source_type in {"learning_design_doc", "script_rubric", "strategy_connection_doc"}:
        evidence = 2
    if source_type == "rollout_summary":
        evidence = 3
    reuse = 4 if any(term in line_lower for term in ("must", "required", "block", "gate", "rule", "qa", "prompt")) or any(term in line for term in ("必ず", "停止", "判定", "ルール")) else 3
    actionability = 4 if event_type in {"script_revision", "qa_failure", "regeneration", "upload_ops", "multilingual_qa"} else 3
    belief = 4 if any(term in line_lower for term in ("n1", "belief", "golden circle", "paradigm", "cta")) or any(term in line for term in ("新認知", "本音", "葛藤", "信念")) else 1
    script = 4 if any(term in line_lower for term in ("gemini", "script", "visible_text", "title", "panel", "silent", "image2")) or any(term in line for term in ("脚本", "セリフ", "無言コマ", "コマ")) else 2
    qa = 4 if any(term in line_lower for term in ("qa", "audit", "blocked", "error_photo_data", "character_availability")) or any(term in line for term in ("漏れ", "崩れ", "停止", "判定")) else 2
    abstraction = 4 if any(term in line_lower for term in ("rule", "must", "do not", "required", "gate", "policy")) or any(term in line for term in ("禁止", "必ず", "原則", "ルール", "判定")) else 3
    return {
        "evidence_strength": evidence,
        "reuse_value": reuse,
        "actionability": actionability,
        "belief_shift_impact": belief,
        "script_excellence_impact": script,
        "qa_prevention_value": qa,
        "abstraction_quality": abstraction,
    }


def _additional_safety_flags(line: str, path: Path) -> list[str]:
    flags: list[str] = []
    lowered = line.lower()
    if any(term in lowered for term in ("unsupported one-off preference", "根拠のない好み", "なんとなく好み")):
        flags.append("unsupported_one_off_preference")
    if "raw archived" in lowered and path.suffix == ".jsonl":
        flags.append("raw_archived_session_jsonl")
    return flags


def _decision_for(scores: dict[str, int], safety_flags: list[str]) -> tuple[str, str]:
    if safety_flags:
        return REJECT, "blocking_safety_flags:" + ",".join(safety_flags)
    total = sum(scores.values())
    thresholds = _score_thresholds()
    if (
        scores["evidence_strength"] >= thresholds["evidence_strength_min"]
        and scores["reuse_value"] >= thresholds["reuse_value_min"]
        and scores["actionability"] >= thresholds["actionability_min"]
        and scores["abstraction_quality"] >= thresholds["abstraction_quality_min"]
        and total >= thresholds["total_min"]
    ):
        return PROMOTE, f"score_promote_candidate:{total}"
    return HOLD, f"score_hold_candidate:{total}"


def _score_thresholds() -> dict[str, int]:
    return {
        "evidence_strength_min": 3,
        "reuse_value_min": 3,
        "actionability_min": 3,
        "abstraction_quality_min": 3,
        "total_min": 22,
    }


def _decision_rank(decision: str) -> int:
    return {PROMOTE: 0, HOLD: 1, REJECT: 2}.get(decision, 3)


def _session_or_deliverable_id(path: Path) -> str:
    parts = path.parts
    if "deliverables" in parts:
        index = parts.index("deliverables")
        if len(parts) > index + 1:
            return parts[index + 1]
    if "rollout_summaries" in parts:
        return path.stem
    if path.name == "MEMORY.md":
        return "codex_memory"
    return path.stem


def _is_raw_archived_session(path: Path) -> bool:
    path_text = str(path)
    return path.suffix == ".jsonl" and ("archived_sessions" in path_text or "rollout-" in path.name)


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _promotion_review_markdown(candidates: list[LearningHarvestCandidate], report: dict[str, Any]) -> str:
    lines = [
        "# Manga LP Learning Harvest Promotion Review",
        "",
        "Status: dry-run review only. RAG ingest was not performed.",
        "",
        "## Summary",
        "",
        f"- Sources indexed: {report['source_count']}",
        f"- Candidates: {report['candidate_count']}",
        f"- Promote candidates: {report['promote_count']}",
        f"- Hold candidates: {report['hold_count']}",
        f"- Reject candidates: {report['reject_count']}",
        "",
        "## Promote Candidates TOP20",
        "",
    ]
    promote = [candidate for candidate in candidates if candidate.proposed_decision == PROMOTE][:20]
    if not promote:
        lines.append("- No promote candidates in this dry run.")
    for candidate in promote:
        lines.extend(
            [
                f"### {candidate.event_id}",
                "",
                f"- source: `{candidate.source_path}`",
                f"- event_type: `{candidate.event_type}` / stage: `{candidate.stage}`",
                f"- total_score: `{sum(candidate.scores.values())}`",
                f"- observation: {candidate.concrete_observation}",
                f"- abstract_rule: {candidate.abstract_rule}",
                f"- decision_reason: {candidate.decision_reason}",
                "",
            ]
        )
    lines.extend(["## Hold / Reject Notes", ""])
    for candidate in [item for item in candidates if item.proposed_decision != PROMOTE][:30]:
        lines.append(
            f"- `{candidate.proposed_decision}` `{candidate.event_id}` score={sum(candidate.scores.values())} "
            f"source=`{candidate.source_path}` reason={candidate.decision_reason}"
        )
    return "\n".join(lines).rstrip() + "\n"


def _next_targets_markdown(next_targets: dict[str, Any]) -> str:
    lines = [
        "# Next Harvest Targets",
        "",
        "Raw archived session jsonl was not read in this phase.",
        "",
        "## Raw Archived Session Refs",
        "",
    ]
    refs = next_targets["raw_archived_session_jsonl"].get("candidate_refs", [])
    if not refs:
        lines.append("- None found.")
    for ref in refs:
        lines.append(f"- `{ref}`")
    lines.extend(["", "## Hold Sources To Review", ""])
    for source in next_targets.get("hold_sources_to_review", []):
        lines.append(f"- `{source}`")
    lines.extend(["", "## Recommended Next Step", "", next_targets["recommended_next_step"], ""])
    return "\n".join(lines)
