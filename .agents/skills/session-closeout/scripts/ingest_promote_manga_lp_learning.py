#!/usr/bin/env python3
"""Commit promote-only manga LP learning chunks from a validated dry-run plan."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.manga_lp_learning_promote_ingest import run_manga_lp_promote_only_ingest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run-dir", required=True, help="promote-only dry-run output directory")
    parser.add_argument("--out-dir", required=True, help="ingest audit output directory")
    parser.add_argument("--data-dir", default=".marag", help="MARAG runtime data directory")
    parser.add_argument("--commit", action="store_true", help="actually write local RAG records")
    parser.add_argument("--embedding-provider", choices=["fake", "gemini"], default=None)
    parser.add_argument("--embedding-model", default=None)
    parser.add_argument("--embedding-dim", type=int, default=None)
    parser.add_argument("--runtime-profile", default=None)
    parser.add_argument("--allow-fake-embeddings", action="store_true")
    parser.add_argument("--allow-keyword-fallback", action="store_true")
    parser.add_argument("--approval-mode", default="delegated_to_agent")
    args = parser.parse_args()

    base_config = RuntimeConfig.from_env()
    provider = args.embedding_provider or base_config.embedding_provider
    model = args.embedding_model or (base_config.embedding_model if args.embedding_provider is None else ("fake-deterministic" if provider == "fake" else "gemini-embedding-2"))
    dim = args.embedding_dim or (base_config.embedding_dim if args.embedding_provider is None else (16 if provider == "fake" else 3072))
    runtime_profile = args.runtime_profile or ("dev" if provider == "fake" else base_config.runtime_profile)
    config = RuntimeConfig(
        data_dir=Path(args.data_dir),
        embedding_provider=provider,
        embedding_model=model,
        embedding_dim=dim,
        embedding_schema_version=base_config.embedding_schema_version,
        runtime_profile=runtime_profile,
        gemini_api_key_present=base_config.gemini_api_key_present,
        allow_fake_embeddings=args.allow_fake_embeddings or base_config.allow_fake_embeddings or runtime_profile in {"dev", "test"},
        vector_space_strict=base_config.vector_space_strict if provider != "fake" else False,
        allow_legacy_vector_fallback=base_config.allow_legacy_vector_fallback,
        allow_keyword_fallback=args.allow_keyword_fallback or base_config.allow_keyword_fallback,
    )

    result = run_manga_lp_promote_only_ingest(
        dry_run_dir=Path(args.dry_run_dir),
        output_dir=Path(args.out_dir),
        config=config,
        commit=args.commit,
        approval_mode=args.approval_mode,
    )
    summary = {
        "status": result.ingest_report["status"],
        "rag_ingest_performed": result.ingest_report["rag_ingest_performed"],
        "project_id": result.ingest_report["project_id"],
        "product_id": result.ingest_report["product_id"],
        "promoted_count": result.ingest_report.get("promoted_count", 0),
        "chunk_count": result.ingest_report.get("chunk_count", 0),
        "learning_record_count": result.ingest_report.get("learning_record_count", 0),
        "insight_count": result.ingest_report.get("insight_count", 0),
        "search_validation_status": result.search_validation_report["status"],
        "output_paths": result.output_paths,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
