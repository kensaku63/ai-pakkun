#!/usr/bin/env python3
"""Run read-only manga LP self-refine dry-run."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from marketing_agentic_rag_os.rag.manga_lp_self_refine import run_manga_lp_self_refine


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--product-id", required=True)
    parser.add_argument("--session-dir", required=True, help="current manga LP session deliverable directory")
    parser.add_argument("--out-dir", default="", help="defaults to <session-dir>/manga_lp_self_refine")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[1]
    session_dir = Path(args.session_dir)
    output_dir = Path(args.out_dir) if args.out_dir else session_dir / "manga_lp_self_refine"
    result = run_manga_lp_self_refine(
        project_id=args.project_id,
        product_id=args.product_id,
        repo_root=repo_root,
        session_dir=session_dir,
        output_dir=output_dir,
    )
    print(
        json.dumps(
            {
                "status": result.report["status"],
                "project_id": args.project_id,
                "product_id": args.product_id,
                "session_dir": str(session_dir),
                "output_dir": str(output_dir),
                "rag_ingest_performed": result.report["rag_ingest_performed"],
                "raw_archived_session_jsonl_read": result.report["raw_archived_session_jsonl_read"],
                "output_paths": result.output_paths,
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
