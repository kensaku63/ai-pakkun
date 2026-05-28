#!/usr/bin/env python3
"""Preview promote-only manga LP learning ingestion without writing RAG records."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from marketing_agentic_rag_os.rag.manga_lp_learning_promote_dry_run import run_manga_lp_promote_only_dry_run


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--curation-dir", required=True, help="curation output directory")
    parser.add_argument("--out-dir", required=True, help="dry-run output directory")
    parser.add_argument("--project-id", default="manga-lp-learning-os")
    parser.add_argument("--product-id", default="cross-project-learning")
    args = parser.parse_args()

    result = run_manga_lp_promote_only_dry_run(
        curation_dir=Path(args.curation_dir),
        output_dir=Path(args.out_dir),
        project_id=args.project_id,
        product_id=args.product_id,
    )
    summary = {
        "status": result.dry_run_report["status"],
        "input_promote_final_count": result.dry_run_report["input_promote_final_count"],
        "planned_chunk_count": result.dry_run_report["planned_chunk_count"],
        "blocked_event_count": result.dry_run_report["blocked_event_count"],
        "rag_ingest_performed": result.dry_run_report["rag_ingest_performed"],
        "raw_archived_session_jsonl_read": result.dry_run_report["raw_archived_session_jsonl_read"],
        "output_paths": result.output_paths,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
