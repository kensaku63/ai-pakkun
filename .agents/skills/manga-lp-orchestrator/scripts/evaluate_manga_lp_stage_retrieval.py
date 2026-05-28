#!/usr/bin/env python3
"""Evaluate manga LP stage retrieval context without mutating RAG records."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.manga_lp_stage_retrieval import (
    DEFAULT_LEARNING_PRODUCT_ID,
    DEFAULT_LEARNING_PROJECT_ID,
    SCRIPT_PREBRIEF_STAGE,
    MangaLPStageRetrievalRequest,
    all_stage_retrieval_report_from_results,
    retrieve_all_manga_lp_stage_contexts,
    retrieve_manga_lp_stage_context,
    write_all_stage_retrieval_outputs,
    write_stage_retrieval_outputs,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--product-id", required=True)
    parser.add_argument("--stage", default=SCRIPT_PREBRIEF_STAGE)
    parser.add_argument("--all-stages", action="store_true", help="evaluate every configured manga LP retrieval stage")
    parser.add_argument("--learning-project-id", default=DEFAULT_LEARNING_PROJECT_ID)
    parser.add_argument("--learning-product-id", default=DEFAULT_LEARNING_PRODUCT_ID)
    parser.add_argument("--out-dir", required=True)
    args = parser.parse_args()

    request = MangaLPStageRetrievalRequest(
        project_id=args.project_id,
        product_id=args.product_id,
        stage=args.stage,
        learning_project_id=args.learning_project_id,
        learning_product_id=args.learning_product_id,
        allow_keyword_fallback=True,
    )
    config = RuntimeConfig.from_env()
    if args.all_stages:
        results = retrieve_all_manga_lp_stage_contexts(request, config=config)
        report = all_stage_retrieval_report_from_results(request=request, results=results)
        output_paths = write_all_stage_retrieval_outputs(results=results, report=report, output_dir=Path(args.out_dir))
        summary = {
            "status": report["status"],
            "stage_count": report["stage_count"],
            "pass_count": report["pass_count"],
            "review_count": report["review_count"],
            "blocked_count": report["blocked_count"],
            "missing_query_domains_by_stage": report["missing_query_domains_by_stage"],
            "missing_must_include_cluster_ids_by_stage": report["missing_must_include_cluster_ids_by_stage"],
            "output_paths": output_paths,
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
        return 0

    result = retrieve_manga_lp_stage_context(request, config=config)
    output_paths = write_stage_retrieval_outputs(result=result, output_dir=Path(args.out_dir))
    summary = {
        "status": result.audit["status"],
        "stage": result.stage,
        "item_count": result.audit["item_count"],
        "blocked_rule_count": result.audit["blocked_rule_count"],
        "query_pass_count": result.audit["query_pass_count"],
        "query_count": result.audit["query_count"],
        "missing_must_include_cluster_ids": result.audit["missing_must_include_cluster_ids"],
        "output_paths": output_paths,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
