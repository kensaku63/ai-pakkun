#!/usr/bin/env python3
"""Validate the manga LP script_prebrief gate before Gemini scripting."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


SCRIPT_PREBRIEF_STAGE = "script_prebrief"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, help="Gemini/script output directory")
    parser.add_argument("--prompt-path", default="", help="optional prompt path used to infer nearby stage_briefs")
    parser.add_argument("--stage-brief-path", default="", help="explicit script_prebrief/stage_brief.json path")
    parser.add_argument("--report-out", default="", help="defaults to <out-dir>/script_prebrief_gate_report.json")
    args = parser.parse_args()

    out_dir = Path(args.out_dir).expanduser().resolve()
    prompt_path = Path(args.prompt_path).expanduser().resolve() if args.prompt_path else None
    report_out = Path(args.report_out).expanduser().resolve() if args.report_out else out_dir / "script_prebrief_gate_report.json"
    explicit_stage_brief = Path(args.stage_brief_path).expanduser().resolve() if args.stage_brief_path else None

    gate = validate_script_prebrief_gate(
        out_dir=out_dir,
        prompt_path=prompt_path,
        explicit_stage_brief=explicit_stage_brief,
    )
    report = {"status": gate["status"], "stage_brief_gate": gate}
    _write_json(report_out, report)
    print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True))
    return 0 if gate["status"] == "PASS" else 1


def validate_script_prebrief_gate(
    *,
    out_dir: Path,
    prompt_path: Path | None = None,
    explicit_stage_brief: Path | None = None,
) -> dict[str, Any]:
    """Return PASS only when the script_prebrief stage brief is usable."""

    candidates = _candidate_paths(out_dir=out_dir, prompt_path=prompt_path, explicit_stage_brief=explicit_stage_brief)
    selected = next((path for path in candidates if path.exists()), None)
    if selected is None:
        return {
            "status": "BLOCKED",
            "stage": SCRIPT_PREBRIEF_STAGE,
            "reason": "missing_script_prebrief_stage_brief",
            "searched_paths": [str(path) for path in candidates],
        }

    try:
        payload = json.loads(selected.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {
            "status": "BLOCKED",
            "stage": SCRIPT_PREBRIEF_STAGE,
            "reason": "invalid_script_prebrief_stage_brief_json",
            "stage_brief_path": str(selected),
            "error": str(exc),
        }

    missing_sections: list[str] = []
    if payload.get("stage") != SCRIPT_PREBRIEF_STAGE:
        missing_sections.append("stage=script_prebrief")
    for field in ("prompt_rules", "qa_gates", "blocked_rules"):
        if not isinstance(payload.get(field), list) or not payload[field]:
            missing_sections.append(field)
    if missing_sections:
        return {
            "status": "BLOCKED",
            "stage": SCRIPT_PREBRIEF_STAGE,
            "reason": "script_prebrief_missing_required_sections",
            "stage_brief_path": str(selected),
            "missing_sections": missing_sections,
        }

    stage_brief_status = str(payload.get("status", ""))
    if stage_brief_status == "BLOCKED":
        audit = payload.get("retrieval_audit") if isinstance(payload.get("retrieval_audit"), dict) else {}
        return {
            "status": "BLOCKED",
            "stage": SCRIPT_PREBRIEF_STAGE,
            "reason": "script_prebrief_status_blocked",
            "stage_brief_path": str(selected),
            "stage_brief_status": stage_brief_status,
            "missing_blocked_rule_cluster_ids": audit.get("missing_blocked_rule_cluster_ids", []),
            "missing_must_include_cluster_ids": audit.get("missing_must_include_cluster_ids", []),
            "missing_query_domains": audit.get("missing_query_domains", []),
        }
    if stage_brief_status not in {"PASS", "REVIEW"}:
        return {
            "status": "BLOCKED",
            "stage": SCRIPT_PREBRIEF_STAGE,
            "reason": "script_prebrief_unknown_status",
            "stage_brief_path": str(selected),
            "stage_brief_status": stage_brief_status,
        }

    return {
        "status": "PASS",
        "stage": SCRIPT_PREBRIEF_STAGE,
        "reason": "script_prebrief_stage_brief_ready",
        "stage_brief_path": str(selected),
        "stage_brief_status": stage_brief_status,
        "prompt_rule_count": len(payload["prompt_rules"]),
        "qa_gate_count": len(payload["qa_gates"]),
        "blocked_rule_count": len(payload["blocked_rules"]),
    }


def _candidate_paths(
    *,
    out_dir: Path,
    prompt_path: Path | None,
    explicit_stage_brief: Path | None,
) -> list[Path]:
    if explicit_stage_brief is not None:
        return [explicit_stage_brief]
    roots = [out_dir]
    if prompt_path is not None:
        roots.append(prompt_path.parent)
    unique_roots = list(dict.fromkeys(roots))
    candidates: list[Path] = []
    for root in unique_roots:
        candidates.extend(
            [
                root / "manga_lp_session_os" / "start" / "stage_briefs" / SCRIPT_PREBRIEF_STAGE / "stage_brief.json",
                root / "stage_briefs" / SCRIPT_PREBRIEF_STAGE / "stage_brief.json",
            ]
        )
    return list(dict.fromkeys(candidates))


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
