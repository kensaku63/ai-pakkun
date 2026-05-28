#!/usr/bin/env python3
"""Build and run manga LP speech-bubble speaker audits."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.rag.manga_lp_speech_bubble_speaker import (
    DEFAULT_GEMINI_MODEL,
    audit_contract_pages,
    build_refine_plan,
    build_speech_bubble_contract,
    load_json,
    normalize_page_id,
    write_json,
)


def main() -> int:
    args = build_parser().parse_args()
    package_dir = Path(args.package_dir).resolve()
    out_dir = Path(args.out_dir).resolve() if args.out_dir else package_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    blocks_path = Path(args.blocks).resolve() if args.blocks else find_blocks_path(package_dir)
    blocks = load_json(blocks_path, [])
    if not isinstance(blocks, list):
        raise SystemExit(f"blocks must be a JSON list: {blocks_path}")

    contract = build_speech_bubble_contract(
        package_dir=package_dir,
        blocks=blocks,
        run_id=args.run_id or package_dir.name,
        use_overrides=not args.no_overrides,
    )
    contract_path = out_dir / "speech_bubble_contract.json"
    write_json(contract_path, contract)

    if args.contract_only:
        print(json.dumps({"status": contract["status"], "contract": str(contract_path), "bubble_count": contract["bubble_count"]}, ensure_ascii=False))
        return 0

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        blocked = {
            "status": "BLOCKED",
            "blocked_capability": "gemini_vision_speech_bubble_audit",
            "cause_class": "credential_absent",
            "missing_items": ["GEMINI_API_KEY"],
            "quality_impact": "Speech-bubble speaker attribution cannot be checked from images.",
            "safe_next_action": "Run through tools/run_with_gui_env.zsh so GEMINI_API_KEY is loaded.",
        }
        write_json(out_dir / "speech_bubble_speaker_audit.json", blocked)
        write_json(out_dir / "speech_bubble_refine_plan.json", build_refine_plan({"pages": [{"status": "BLOCKED", "page_id": "__audit_not_run__"}]}))
        print(json.dumps(blocked, ensure_ascii=False))
        return 2

    only_pages = {normalize_page_id(page) for page in args.only_pages.split(",") if page.strip()} if args.only_pages else None
    audit = audit_contract_pages(
        contract=contract,
        package_dir=package_dir,
        api_key=api_key,
        model=args.model,
        only_pages=only_pages,
        max_pages=args.max_pages,
        sleep_seconds=args.sleep_seconds,
    )
    audit_path = out_dir / "speech_bubble_speaker_audit.json"
    refine_path = out_dir / "speech_bubble_refine_plan.json"
    write_json(audit_path, audit)
    write_json(refine_path, build_refine_plan(audit))
    print(
        json.dumps(
            {
                "status": audit["status"],
                "contract": str(contract_path),
                "audit": str(audit_path),
                "refine_plan": str(refine_path),
                "status_counts": audit.get("status_counts"),
            },
            ensure_ascii=False,
        )
    )
    return 1 if audit["status"] == "BLOCKED" else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Audit manga LP speech-bubble speaker attribution with Gemini Vision.")
    parser.add_argument("--package-dir", required=True)
    parser.add_argument("--blocks", help="Path to blocks_with_ocr.json. Defaults to the first rag_article_lp*/blocks_with_ocr.json under package.")
    parser.add_argument("--out-dir", help="Output directory. Defaults to package-dir.")
    parser.add_argument("--run-id")
    parser.add_argument("--model", default=os.environ.get("GEMINI_SPEECH_BUBBLE_AUDIT_MODEL", DEFAULT_GEMINI_MODEL))
    parser.add_argument("--only-pages", default="", help="Comma-separated page IDs.")
    parser.add_argument("--max-pages", type=int, default=0)
    parser.add_argument("--sleep-seconds", type=float, default=0.5)
    parser.add_argument("--contract-only", action="store_true")
    parser.add_argument(
        "--no-overrides",
        action="store_true",
        help="Disable hardcoded legacy page/bubble speaker overrides and trust labels/heuristics from the provided blocks.",
    )
    return parser


def find_blocks_path(package_dir: Path) -> Path:
    candidates = sorted(package_dir.glob("rag_article_lp*/blocks_with_ocr.json"))
    if not candidates:
        raise SystemExit(f"Could not find rag_article_lp*/blocks_with_ocr.json under {package_dir}")
    return candidates[-1]


if __name__ == "__main__":
    raise SystemExit(main())
