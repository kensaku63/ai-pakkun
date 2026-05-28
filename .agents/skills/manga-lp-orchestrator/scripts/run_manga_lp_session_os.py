#!/usr/bin/env python3
"""Run manga LP session start/finish automation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.manga_lp_session_os import (
    finish_manga_lp_session,
    run_manga_lp_session_self_refine,
    start_manga_lp_session,
)
from marketing_agentic_rag_os.rag.manga_lp_stage_retrieval import (
    DEFAULT_LEARNING_PRODUCT_ID,
    DEFAULT_LEARNING_PROJECT_ID,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("start", "self-refine", "finish", "full"), required=True)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--product-id", required=True)
    parser.add_argument("--session-dir", required=True, help="current manga LP session deliverable directory")
    parser.add_argument("--out-dir", default="", help="defaults to <session-dir>/manga_lp_session_os")
    parser.add_argument("--learning-project-id", default=DEFAULT_LEARNING_PROJECT_ID)
    parser.add_argument("--learning-product-id", default=DEFAULT_LEARNING_PRODUCT_ID)
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    session_dir = Path(args.session_dir)
    output_dir = Path(args.out_dir) if args.out_dir else session_dir / "manga_lp_session_os"
    config = RuntimeConfig.from_env()
    summary: dict[str, object] = {
        "mode": args.mode,
        "project_id": args.project_id,
        "product_id": args.product_id,
        "session_dir": str(session_dir),
        "output_dir": str(output_dir),
    }

    if args.mode in {"start", "full"}:
        start = start_manga_lp_session(
            project_id=args.project_id,
            product_id=args.product_id,
            output_dir=output_dir / "start",
            learning_project_id=args.learning_project_id,
            learning_product_id=args.learning_product_id,
            config=config,
        )
        summary["start_status"] = start.manifest["status"]
        summary["start_output_paths"] = start.output_paths

    if args.mode in {"self-refine", "full"}:
        self_refine = run_manga_lp_session_self_refine(
            project_id=args.project_id,
            product_id=args.product_id,
            repo_root=repo_root,
            session_dir=session_dir,
            output_dir=session_dir / "manga_lp_self_refine",
        )
        summary["self_refine_status"] = self_refine["status"]
        summary["self_refine_rag_ingest_performed"] = self_refine["rag_ingest_performed"]
        summary["self_refine_raw_archived_session_jsonl_read"] = self_refine["raw_archived_session_jsonl_read"]
        summary["self_refine_output_paths"] = self_refine["output_paths"]

    if args.mode in {"finish", "full"}:
        finish = finish_manga_lp_session(
            repo_root=repo_root,
            session_dir=session_dir,
            output_dir=output_dir / "finish",
        )
        summary["finish_status"] = finish.promotion_report["status"]
        summary["finish_knowledge_status"] = finish.knowledge_manifest["status"]
        summary["finish_archive_recommendation"] = finish.knowledge_manifest["archive_recommendation"]
        summary["finish_source_count"] = finish.source_index["source_count"]
        summary["finish_candidate_count"] = finish.promotion_report["candidate_count"]
        summary["finish_promote_count"] = finish.promotion_report["promote_count"]
        summary["finish_hold_count"] = finish.promotion_report["hold_count"]
        summary["finish_reject_count"] = finish.promotion_report["reject_count"]
        summary["finish_output_paths"] = finish.output_paths

    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
