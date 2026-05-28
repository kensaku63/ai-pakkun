#!/usr/bin/env python3
"""Curate manga LP Learning RAG dry-run candidates without ingesting them."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from marketing_agentic_rag_os.rag.manga_lp_learning_curation import run_manga_lp_learning_curation


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", required=True, help="harvest dry-run output directory")
    parser.add_argument("--out-dir", required=True, help="curation output directory")
    parser.add_argument("--max-final-promote", type=int, default=40)
    args = parser.parse_args()

    result = run_manga_lp_learning_curation(
        input_dir=Path(args.input_dir),
        output_dir=Path(args.out_dir),
        max_final_promote=args.max_final_promote,
    )
    summary = {
        "status": result.curation_report["status"],
        "rag_ingest_performed": result.curation_report["rag_ingest_performed"],
        "raw_archived_session_jsonl_read": result.curation_report["raw_archived_session_jsonl_read"],
        "input_promote_count": result.curation_report["curated_input_promote_count"],
        "merge_group_count": result.curation_report["merge_group_count"],
        "final_promote_count": result.curation_report["final_promote_count"],
        "hold_after_curation_count": result.curation_report["hold_after_curation_count"],
        "reject_after_curation_count": result.curation_report["reject_after_curation_count"],
        "output_paths": result.output_paths,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
