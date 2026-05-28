"""Read-only self-refine dry-run for manga LP deliverables."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any


LANE_CONFIGS: dict[str, dict[str, Any]] = {
    "n1_belief_shift": {
        "inputs": ["n1_belief_shift_strategy.json", "strategy_brief.md", "n1_concept_hypothesis.json"],
        "checks": ["active N1", "current belief", "belief gap", "desired new cognition", "final CTA resistance"],
        "required_actions": ["Fill missing belief-shift evidence before Image2 regeneration."],
    },
    "script_dialogue": {
        "inputs": ["manga_script_excellence_rubric_report.json", "speech_bubble_contract.json"],
        "checks": [
            "WHY -> HOW -> WHAT",
            "paradigm shift trigger",
            "dialogue quality",
            "2-3 rally page rhythm",
            "one-line impact page exception",
            "product education through dialogue",
            "visible_text normalization",
        ],
        "required_actions": ["Rewrite brochure-like dialogue before production approval."],
    },
    "sales_cta": {
        "inputs": ["final_decision.md", "qa-report.md"],
        "checks": ["CTA readiness", "final resistance", "risk reversal", "CTA as story payoff", "safe claims"],
        "required_actions": ["Clarify CTA resistance handling and unsupported claim boundaries."],
    },
    "page_craft": {
        "inputs": ["panel_intent_map.json", "silent_panel_intent_audit.json", "scene_transition_map.json", "dialogue_page_rhythm_audit.json"],
        "checks": [
            "page rhythm",
            "2-3 rally pages",
            "one-line impact pages",
            "scene transition clarity",
            "reader_state_delta",
            "silent panel permission",
            "previous_next_bridge",
        ],
        "required_actions": ["Merge, delete, reframe, or add meaning to weak panels."],
    },
    "image2_ocr_qa": {
        "inputs": [
            "generated-image-ocr.json",
            "speech_bubble_speaker_audit.json",
            "image_provenance_audit.json",
            "no_image_overlay_report.json",
        ],
        "checks": ["OCR readability", "speaker attribution", "CTA text", "character consistency", "Image2 provenance", "no post-overlay"],
        "required_actions": ["Regenerate failed pages through Image2 and rerun OCR/provenance QA."],
    },
    "learning_curator": {
        "inputs": ["owner_feedback_abstraction_log.md", "session_knowledge_manifest.md", "learning_candidates.jsonl", "promotion_report.json"],
        "checks": ["concrete_observation", "abstract_rule", "prompt_update", "qa_update", "next_run_prevention", "safety flags"],
        "required_actions": ["Keep learning as promote / hold / reject proposal until curated ingest."],
    },
}

REGENERATION_LANES = {"script_dialogue", "sales_cta", "page_craft", "image2_ocr_qa"}

REVIEW_PROMPT_ROLES = {
    "n1_belief_shift": "N1 reviewer",
    "script_dialogue": "Script/dialogue doctor",
    "sales_cta": "Sales CTA reviewer",
    "page_craft": "Page craft auditor",
    "image2_ocr_qa": "Image2/OCR QA auditor",
    "learning_curator": "Learning curator",
}


@dataclass(frozen=True)
class MangaLPSelfRefineResult:
    report: dict[str, Any]
    review_markdown: str
    output_paths: dict[str, str]


def run_manga_lp_self_refine(
    *,
    project_id: str,
    product_id: str,
    repo_root: Path,
    session_dir: Path,
    output_dir: Path,
) -> MangaLPSelfRefineResult:
    """Create read-only self-refine report artifacts for a manga LP session."""

    repo = repo_root.resolve()
    session = session_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    skipped_raw_jsonl = _skipped_raw_jsonl_refs(repo_root=repo, session_dir=session)

    lanes = {
        lane_name: _build_lane(lane_name=lane_name, config=config, repo_root=repo, session_dir=session)
        for lane_name, config in LANE_CONFIGS.items()
    }
    regeneration_targets = _build_regeneration_targets(lanes)
    learning_candidates = _build_learning_candidates(lanes)
    blocked_issues = _build_blocked_issues(lanes)
    status = _overall_status(lanes, blocked_issues)
    prompt_pack_path = output_dir / "manga_lp_self_refine_prompt_pack.md"
    learning_jsonl_path = output_dir / "learning_candidates_dry_run.jsonl"
    report = {
        "status": status,
        "project_id": project_id,
        "product_id": product_id,
        "session_dir": _display_path(session, repo),
        "output_dir": _display_path(output_dir, repo),
        "lanes": lanes,
        "blocked_issues": blocked_issues,
        "regeneration_targets": regeneration_targets,
        "learning_candidates": learning_candidates,
        "next_actions": _next_actions(status, regeneration_targets, learning_candidates),
        "rag_ingest_performed": False,
        "raw_archived_session_jsonl_read": False,
        "skipped_raw_archived_session_refs": skipped_raw_jsonl,
        "review_prompt_pack": {
            "path": _display_path(prompt_pack_path, repo),
            "lanes": list(LANE_CONFIGS),
            "dry_run_only": True,
        },
        "learning_candidates_jsonl": {
            "path": _display_path(learning_jsonl_path, repo),
            "status": "dry_run_only",
            "rag_ingest_performed": False,
            "record_count": len(learning_candidates),
        },
        "dry_run_contract": {
            "source_artifacts_overwritten": False,
            "calls_image2": False,
            "calls_gemini": False,
            "calls_dpro_mcp": False,
            "calls_squad_beyond_upload": False,
            "new_public_mcp_tool_created": False,
        },
    }
    review_markdown = _report_markdown(report)
    prompt_pack_markdown = _prompt_pack_markdown(report)
    report_path = output_dir / "manga_lp_self_refine_report.json"
    review_path = output_dir / "manga_lp_self_refine_review.md"
    _write_json(report_path, report)
    review_path.write_text(review_markdown, encoding="utf-8")
    prompt_pack_path.write_text(prompt_pack_markdown, encoding="utf-8")
    _write_learning_candidates_jsonl(learning_jsonl_path, report)
    return MangaLPSelfRefineResult(
        report=report,
        review_markdown=review_markdown,
        output_paths={
            "manga_lp_self_refine_report": str(report_path),
            "manga_lp_self_refine_review": str(review_path),
            "manga_lp_self_refine_prompt_pack": str(prompt_pack_path),
            "learning_candidates_jsonl": str(learning_jsonl_path),
        },
    )


def _build_lane(*, lane_name: str, config: dict[str, Any], repo_root: Path, session_dir: Path) -> dict[str, Any]:
    expected_inputs = list(config["inputs"])
    evidence_refs: list[dict[str, str]] = []
    missing_inputs: list[str] = []
    issue_flags: list[str] = []
    for filename in expected_inputs:
        path = _find_artifact(session_dir, filename)
        if path is None:
            missing_inputs.append(filename)
            continue
        text = _read_source_text(path)
        evidence_refs.append(
            {
                "path": _display_path(path, repo_root),
                "artifact": filename,
                "content_preview": text[:240].replace("\n", " "),
            }
        )
        issue_flags.extend(_issue_flags(text))
    decision = "PASS"
    if issue_flags:
        decision = "BLOCKED"
    elif missing_inputs:
        decision = "REVIEW"
    return {
        "inputs": expected_inputs,
        "checks": list(config["checks"]),
        "decision": decision,
        "evidence_refs": evidence_refs,
        "required_actions": list(config["required_actions"]) if decision != "PASS" else [],
        "missing_inputs": missing_inputs,
        "issue_flags": sorted(set(issue_flags)),
    }


def _find_artifact(session_dir: Path, filename: str) -> Path | None:
    direct = session_dir / filename
    if direct.is_file() and not _is_raw_jsonl(direct):
        return direct
    for path in sorted(session_dir.glob(f"**/{filename}")):
        if path.is_file() and not _is_raw_jsonl(path) and "manga_lp_self_refine" not in path.parts:
            return path
    return None


def _read_source_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")[:4000]
    except UnicodeDecodeError:
        return ""


def _issue_flags(text: str) -> list[str]:
    lowered = text.lower()
    flags: list[str] = []
    if "post-overlay" in lowered and any(token in lowered for token in ("persuasive", "cta", "speech bubble", "html", "css")):
        flags.append("post_image2_persuasive_overlay")
    if "dpro" in lowered and any(token in lowered for token in ("proves cvr", "proves sales", "売上証明", "cvr証明", "no.1")):
        flags.append("dpro_outcome_proof")
    if any(token in lowered for token in ("api_key", "secret", "credential", "private key")):
        flags.append("secret_or_credential_reference")
    return flags


def _build_regeneration_targets(lanes: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    targets: list[dict[str, str]] = []
    for lane_name in REGENERATION_LANES:
        lane = lanes[lane_name]
        if lane["decision"] == "PASS":
            continue
        targets.append(
            {
                "lane": lane_name,
                "target": "Image2 regeneration or upstream script/page-plan revision",
                "reason": "; ".join(lane["required_actions"]) or "Lane requires review before production approval.",
            }
        )
    return targets


def _build_learning_candidates(lanes: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    lane = lanes["learning_curator"]
    if lane["decision"] == "PASS":
        return [
            {
                "lane": "learning_curator",
                "proposed_decision": "promote",
                "reason": "Learning sources exist and no safety flags were found in the self-refine dry-run.",
            }
        ]
    if lane["evidence_refs"]:
        return [
            {
                "lane": "learning_curator",
                "proposed_decision": "hold",
                "reason": "Learning sources exist, but missing inputs or safety review prevent automatic promotion.",
            }
        ]
    return []


def _build_blocked_issues(lanes: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for lane_name, lane in lanes.items():
        for flag in lane["issue_flags"]:
            issues.append({"lane": lane_name, "flag": flag, "required_action": "; ".join(lane["required_actions"])})
    return issues


def _overall_status(lanes: dict[str, dict[str, Any]], blocked_issues: list[dict[str, Any]]) -> str:
    if blocked_issues or any(lane["decision"] == "BLOCKED" for lane in lanes.values()):
        return "BLOCKED"
    if any(lane["decision"] == "REVIEW" for lane in lanes.values()):
        return "REVIEW"
    return "PASS"


def _next_actions(status: str, regeneration_targets: list[dict[str, str]], learning_candidates: list[dict[str, str]]) -> list[str]:
    actions = [
        "Review lane decisions before public approval.",
        "Do not treat this dry-run as RAG authority or as a replacement for final QA.",
    ]
    if regeneration_targets:
        actions.append("Convert regeneration targets into Image2 prompt/page-plan updates before regenerating assets.")
    if learning_candidates:
        actions.append("Review learning candidates through the separate promote / hold / reject curation gate.")
    if status == "BLOCKED":
        actions.append("Resolve blocked issues before approval, upload, or archive.")
    return actions


def _skipped_raw_jsonl_refs(*, repo_root: Path, session_dir: Path) -> list[str]:
    return [_display_path(path, repo_root) for path in sorted(session_dir.glob("**/*.jsonl")) if _is_raw_jsonl(path)]


def _is_raw_jsonl(path: Path) -> bool:
    return path.suffix == ".jsonl" and ("archived_sessions" in path.parts or "rollout" in path.name)


def _report_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Manga LP Self-Refine Review",
        "",
        "Status: read-only dry-run. Source artifacts were not overwritten.",
        "",
        f"- Status: `{report['status']}`",
        f"- Project: `{report['project_id']}`",
        f"- Product: `{report['product_id']}`",
        f"- Session dir: `{report['session_dir']}`",
        "- RAG ingest performed: `False`",
        "- Raw archived session JSONL read: `False`",
        "",
        "## Lane Summary",
        "",
    ]
    for lane_name, lane in report["lanes"].items():
        lines.extend(
            [
                f"### {lane_name}",
                "",
                f"- Decision: `{lane['decision']}`",
                f"- Inputs found: {len(lane['evidence_refs'])}",
                f"- Missing inputs: {', '.join(lane['missing_inputs']) if lane['missing_inputs'] else 'none'}",
                f"- Required actions: {'; '.join(lane['required_actions']) if lane['required_actions'] else 'none'}",
                "",
            ]
        )
    lines.extend(["## Regeneration Targets", ""])
    if report["regeneration_targets"]:
        for target in report["regeneration_targets"]:
            lines.append(f"- `{target['lane']}`: {target['reason']}")
    else:
        lines.append("- None.")
    lines.extend(["", "## Learning Candidates", ""])
    if report["learning_candidates"]:
        for item in report["learning_candidates"]:
            lines.append(f"- `{item['lane']}` -> `{item['proposed_decision']}`: {item['reason']}")
    else:
        lines.append("- None.")
    lines.extend(["", "## Next Actions", "", *[f"- {item}" for item in report["next_actions"]]])
    return "\n".join(lines).rstrip() + "\n"


def _prompt_pack_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Manga LP Self-Refine Lane Prompt Pack",
        "",
        "Use these prompts only as reviewer instructions for the already generated self-refine report.",
        "Do not execute Image2, Gemini, DPro MCP, Squad beyond upload, or RAG ingest.",
        "Do not read raw archived session JSONL. Do not overwrite source artifacts.",
        "Regeneration recommendations must point to Image2 regeneration or upstream script/page-plan revision, not post-overlay persuasive copy fixes.",
        "",
        f"- Project: `{report['project_id']}`",
        f"- Product: `{report['product_id']}`",
        f"- Session dir: `{report['session_dir']}`",
        f"- Report status: `{report['status']}`",
        "",
    ]
    for lane_name, lane in report["lanes"].items():
        role = REVIEW_PROMPT_ROLES[lane_name]
        evidence_paths = [item["path"] for item in lane["evidence_refs"]]
        lines.extend(
            [
                f"## {lane_name}",
                "",
                f"Role: {role}.",
                "",
                "Task:",
                f"- Review only the `{lane_name}` lane from `manga_lp_self_refine_report.json`.",
                "- Use evidence refs as pointers, not as permission to mutate source files.",
                "- Mark any missing source as missing evidence; do not invent it.",
                "- Return decision, evidence-backed concerns, required actions, and exact regeneration target if needed.",
                "",
                f"Decision from dry-run: `{lane['decision']}`",
                f"Expected inputs: {', '.join(lane['inputs'])}",
                f"Evidence refs: {', '.join(evidence_paths) if evidence_paths else 'none'}",
                f"Missing inputs: {', '.join(lane['missing_inputs']) if lane['missing_inputs'] else 'none'}",
                f"Checks: {', '.join(lane['checks'])}",
                f"Required actions: {'; '.join(lane['required_actions']) if lane['required_actions'] else 'none'}",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def _write_learning_candidates_jsonl(path: Path, report: dict[str, Any]) -> None:
    records = []
    learning_lane = report["lanes"]["learning_curator"]
    evidence_paths = [item["path"] for item in learning_lane["evidence_refs"]]
    for index, item in enumerate(report["learning_candidates"], start=1):
        records.append(
            {
                "id": f"{report['project_id']}:{report['product_id']}:self_refine:{index}",
                "status": "dry_run_only",
                "source": "manga_lp_self_refine_report",
                "lane": item["lane"],
                "proposed_decision": item["proposed_decision"],
                "reason": item["reason"],
                "evidence_refs": evidence_paths,
                "rag_ingest_performed": False,
                "used_as_rag_authority": False,
            }
        )
    path.write_text("".join(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in records), encoding="utf-8")


def _display_path(path: Path, repo_root: Path) -> str:
    try:
        return str(path.resolve().relative_to(repo_root.resolve()))
    except ValueError:
        return str(path.resolve())


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
