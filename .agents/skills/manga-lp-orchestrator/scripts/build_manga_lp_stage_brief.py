#!/usr/bin/env python3
"""Build production-facing manga LP stage briefs from promoted Learning RAG."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.manga_lp_stage_brief import (
    MangaLPStageBriefRequest,
    build_all_manga_lp_stage_briefs,
    build_manga_lp_stage_brief,
    write_all_manga_lp_stage_brief_outputs,
    write_manga_lp_stage_brief_outputs,
)
from marketing_agentic_rag_os.rag.manga_lp_stage_retrieval import (
    DEFAULT_LEARNING_PRODUCT_ID,
    DEFAULT_LEARNING_PROJECT_ID,
    SCRIPT_PREBRIEF_STAGE,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--product-id", required=True)
    parser.add_argument("--stage", default=SCRIPT_PREBRIEF_STAGE)
    parser.add_argument("--all-stages", action="store_true", help="write briefs for every configured manga LP stage")
    parser.add_argument("--learning-project-id", default=DEFAULT_LEARNING_PROJECT_ID)
    parser.add_argument("--learning-product-id", default=DEFAULT_LEARNING_PRODUCT_ID)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    request = MangaLPStageBriefRequest(
        project_id=args.project_id,
        product_id=args.product_id,
        stage=args.stage,
        learning_project_id=args.learning_project_id,
        learning_product_id=args.learning_product_id,
        allow_keyword_fallback=True,
    )
    config = RuntimeConfig.from_env()
    if args.all_stages:
        briefs = build_all_manga_lp_stage_briefs(request, config=config)
        output_paths = write_all_manga_lp_stage_brief_outputs(briefs=briefs, output_dir=Path(args.out_dir))
        status_counts = {
            "PASS": sum(1 for brief in briefs if brief.status == "PASS"),
            "REVIEW": sum(1 for brief in briefs if brief.status == "REVIEW"),
            "BLOCKED": sum(1 for brief in briefs if brief.status == "BLOCKED"),
        }
        summary = {
            "status": "BLOCKED" if status_counts["BLOCKED"] else "REVIEW" if status_counts["REVIEW"] else "PASS",
            "stage_count": len(briefs),
            "pass_count": status_counts["PASS"],
            "review_count": status_counts["REVIEW"],
            "blocked_count": status_counts["BLOCKED"],
            "output_paths": output_paths,
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    brief = build_manga_lp_stage_brief(request, config=config)
    output_paths = write_manga_lp_stage_brief_outputs(brief=brief, output_dir=Path(args.out_dir))
    summary = {
        "status": brief.status,
        "stage": brief.stage,
        "prompt_rule_count": len(brief.prompt_rules),
        "qa_gate_count": len(brief.qa_gates),
        "blocked_rule_count": len(brief.blocked_rules),
        "next_run_prevention_count": len(brief.next_run_prevention),
        "output_paths": output_paths,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
