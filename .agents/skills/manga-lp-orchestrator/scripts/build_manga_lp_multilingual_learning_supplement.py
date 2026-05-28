#!/usr/bin/env python3
"""Build multilingual manga LP learning supplement without direct RAG ingest."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from marketing_agentic_rag_os.rag.manga_lp_multilingual_learning_supplement import (
    DEFAULT_SOURCE_ROOT,
    build_manga_lp_multilingual_learning_supplement,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", default=str(DEFAULT_SOURCE_ROOT))
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    result = build_manga_lp_multilingual_learning_supplement(
        source_root=Path(args.source_root),
        output_dir=Path(args.out_dir),
    )
    summary = {
        "status": result.curation_report["status"],
        "source_count": result.curation_report["source_count"],
        "promote_final_count": result.curation_report["promote_final_count"],
        "hold_after_curation_count": result.curation_report["hold_after_curation_count"],
        "rag_ingest_performed": result.curation_report["rag_ingest_performed"],
        "raw_archived_session_jsonl_read": result.curation_report["raw_archived_session_jsonl_read"],
        "output_paths": result.output_paths,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
