"""Command line interface for the local-first runtime."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, replace
from collections.abc import Sequence

from marketing_agentic_rag_os import __version__
from marketing_agentic_rag_os.config import RuntimeConfig, embedding_runtime_status, validate_embedding_runtime
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.core.storage import initialize_local_storage
from marketing_agentic_rag_os.core.vector_store import LanceDBVectorStore
from marketing_agentic_rag_os.embeddings import FakeEmbeddingProvider, GeminiEmbeddingProvider
from marketing_agentic_rag_os.preflight import PreflightOptions, run_preflight
from marketing_agentic_rag_os.rag.dpro_spend_backfill import (
    audit_legacy_dpro_reingest_candidates,
    audit_dpro_spend_weight_runtimes,
    backfill_dpro_spend_weight_runtimes,
)
from marketing_agentic_rag_os.rag.market_scoring import ingest_dpro_creatives_file
from marketing_agentic_rag_os.rag.manga_script_patterns import ingest_dpro_manga_scripts
from marketing_agentic_rag_os.tools.create_insights import create_insights
from marketing_agentic_rag_os.tools.get_evidence import get_evidence
from marketing_agentic_rag_os.tools.get_marketing_brief import get_marketing_brief
from marketing_agentic_rag_os.tools.identify_missing_info import identify_missing_info
from marketing_agentic_rag_os.tools.ingest_sources import ingest_sources
from marketing_agentic_rag_os.tools.search_rag import search_rag


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="marag",
        description="Marketing Agentic RAG OS local-first CLI.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"marketing-agentic-rag-os {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command")
    status_parser = subparsers.add_parser("status", help="Show local runtime status.")
    status_parser.add_argument("--json", action="store_true", help="Print machine-readable runtime status without secrets.")
    status_parser.set_defaults(func=_status)

    ingest_parser = subparsers.add_parser(
        "ingest",
        aliases=["ingest_sources"],
        help="Ingest a local text, markdown, or HTML file.",
    )
    ingest_parser.add_argument("--project-id", required=True)
    ingest_parser.add_argument("--product-id", required=True)
    ingest_parser.add_argument("--path", required=True)
    ingest_parser.add_argument("--domain")
    ingest_parser.add_argument("--ownership", default="owned")
    ingest_parser.add_argument("--modality")
    ingest_parser.add_argument("--asset-type")
    ingest_parser.add_argument("--usage-hint")
    ingest_parser.add_argument("--reuse-permission")
    ingest_parser.add_argument("--metadata-path")
    ingest_parser.add_argument("--ingest-kind")
    ingest_parser.set_defaults(func=_ingest)

    dpro_ingest_parser = subparsers.add_parser(
        "ingest-dpro-mcp-json",
        help="Ingest a saved DPro MCP JSON payload and score market creatives.",
    )
    dpro_ingest_parser.add_argument("--project-id", required=True)
    dpro_ingest_parser.add_argument("--product-id", required=True)
    dpro_ingest_parser.add_argument("--path", required=True)
    dpro_ingest_parser.set_defaults(func=_ingest_dpro)

    manga_script_parser = subparsers.add_parser(
        "ingest-dpro-manga-scripts",
        help="Ingest DPro manga/video script references as structure-only pattern RAG chunks.",
    )
    manga_script_parser.add_argument("--project-id", required=True)
    manga_script_parser.add_argument("--product-id", required=True)
    manga_script_parser.add_argument("--youtube-analysis", help="Path to youtube_manga_script_analysis.json")
    manga_script_parser.add_argument("--manga-article-rag", help="Path to manga_article_rag_30plus.json")
    manga_script_parser.add_argument("--output-dir")
    manga_script_parser.add_argument("--generated-ocr", help="Optional generated LP OCR/copy text for similarity audit.")
    manga_script_parser.add_argument("--panel-manifest", help="Optional panel_manifest.json for trace coverage audit.")
    manga_script_parser.set_defaults(func=_ingest_dpro_manga_scripts)

    search_parser = subparsers.add_parser(
        "search",
        aliases=["search_rag"],
        help="Search ingested RAG chunks.",
    )
    search_parser.add_argument("--query", required=True)
    search_parser.add_argument("--project-id")
    search_parser.add_argument("--product-id")
    search_parser.add_argument("--domain")
    search_parser.add_argument("--source-type")
    search_parser.add_argument("--ownership")
    search_parser.add_argument("--modality")
    search_parser.add_argument("--chunk-type")
    search_parser.add_argument("--top-k", type=int, default=5)
    search_parser.add_argument("--allow-keyword-fallback", action="store_true")
    search_parser.set_defaults(func=_search)

    evidence_parser = subparsers.add_parser(
        "evidence",
        aliases=["get_evidence"],
        help="Get evidence for source, chunk, insight, hypothesis, reflection, or creative outcome ID.",
    )
    evidence_parser.add_argument("--id", required=True)
    evidence_parser.set_defaults(func=_evidence)

    insights_parser = subparsers.add_parser(
        "insights",
        aliases=["create_insights"],
        help="Create evidence-backed heuristic insights.",
    )
    insights_parser.add_argument("--project-id", required=True)
    insights_parser.add_argument("--product-id", required=True)
    insights_parser.add_argument("--type", dest="insight_type", default="auto")
    insights_parser.add_argument("--query")
    insights_parser.add_argument("--domain")
    insights_parser.add_argument("--max-insights", type=int, default=10)
    insights_parser.set_defaults(func=_insights)

    missing_parser = subparsers.add_parser(
        "missing-info",
        aliases=["identify_missing_info"],
        help="Identify missing or weak marketing information.",
    )
    missing_parser.add_argument("--project-id", required=True)
    missing_parser.add_argument("--product-id", required=True)
    missing_parser.add_argument("--target-output")
    missing_parser.add_argument("--domain")
    missing_parser.set_defaults(func=_missing_info)

    brief_parser = subparsers.add_parser(
        "brief",
        aliases=["get_marketing_brief"],
        help="Generate a structured evidence-backed marketing brief.",
    )
    brief_parser.add_argument("--project-id", required=True)
    brief_parser.add_argument("--product-id", required=True)
    brief_parser.add_argument("--output-type", default="lp")
    brief_parser.add_argument("--target-audience")
    brief_parser.add_argument("--no-auto-insights", action="store_true")
    brief_parser.add_argument("--run-id")
    brief_parser.add_argument("--product-slug")
    brief_parser.add_argument("--input-manifest")
    brief_parser.add_argument("--export-dir")
    brief_parser.set_defaults(func=_brief)

    preflight_parser = subparsers.add_parser(
        "preflight",
        help="Check required API/MCP/embedding capabilities before LP/RAG production.",
    )
    preflight_parser.add_argument("--target-output", default="lp")
    preflight_parser.add_argument("--project-id")
    preflight_parser.add_argument("--product-id")
    preflight_parser.add_argument("--run-dir")
    preflight_parser.add_argument("--output-dir")
    preflight_parser.add_argument("--require-openai", action="store_true")
    preflight_parser.add_argument("--require-gemini", action="store_true")
    preflight_parser.add_argument("--require-real-embedding", action="store_true")
    preflight_parser.add_argument("--require-dpro-mcp", action="store_true")
    preflight_parser.set_defaults(func=_preflight)

    reembed_parser = subparsers.add_parser(
        "reembed-vectors",
        help="Rebuild LanceDB vectors for the selected embedding provider without adding an MCP core tool.",
    )
    reembed_parser.add_argument("--project-id")
    reembed_parser.add_argument("--product-id")
    reembed_parser.add_argument("--provider", choices=["auto", "fake", "gemini"])
    reembed_parser.add_argument("--model")
    reembed_parser.add_argument("--dim", type=int)
    reembed_parser.add_argument("--schema-version")
    reembed_parser.add_argument("--dry-run", action="store_true")
    reembed_parser.add_argument("--check-only", action="store_true")
    reembed_parser.add_argument("--strict", action="store_true")
    reembed_parser.set_defaults(func=_reembed_vectors)

    audit_dpro_parser = subparsers.add_parser(
        "audit-dpro-spend-weights",
        help="Audit local MARAG metadata DBs for DPro absolute spend-weight fields.",
    )
    audit_dpro_parser.add_argument("--root", default=".")
    audit_dpro_parser.add_argument("--json", action="store_true")
    audit_dpro_parser.set_defaults(func=_audit_dpro_spend_weights)

    backfill_dpro_parser = subparsers.add_parser(
        "backfill-dpro-spend-weights",
        help="Backfill DPro absolute spend-weight fields in local MARAG metadata DBs.",
    )
    backfill_dpro_parser.add_argument("--root", default=".")
    backfill_dpro_parser.add_argument("--yes", action="store_true")
    backfill_dpro_parser.add_argument("--json", action="store_true")
    backfill_dpro_parser.set_defaults(func=_backfill_dpro_spend_weights)

    legacy_dpro_parser = subparsers.add_parser(
        "audit-legacy-dpro-reingest",
        help="Audit unscored legacy DPro observations and classify reingest candidates.",
    )
    legacy_dpro_parser.add_argument("--root", default=".")
    legacy_dpro_parser.add_argument("--json", action="store_true")
    legacy_dpro_parser.set_defaults(func=_audit_legacy_dpro_reingest)

    return parser


def _status(args: argparse.Namespace) -> int:
    config = RuntimeConfig.from_env()
    runtime_status = embedding_runtime_status(config)
    vector_store = LanceDBVectorStore(config)
    payload = {
        **runtime_status,
        "active_chunks_table": vector_store.table_name,
        "active_marketing_vectors_table": vector_store.marketing_table_name,
    }
    exit_code = 0 if payload["ok"] else 2

    if args.json:
        print(json.dumps(_json_status_payload(payload), ensure_ascii=False, sort_keys=True))
        return exit_code

    if payload["ok"]:
        with initialize_local_storage(config):
            pass

    print("Marketing Agentic RAG OS status")
    print("Milestone: 11")
    print(f"Runtime dir: {config.data_dir.resolve()}")
    print(f"Metadata DB: {config.metadata_db_path.resolve()}")
    print(f"LanceDB path: {config.lancedb_dir.resolve()}")
    print(f"Runtime profile: {config.runtime_profile}")
    print(f"Embedding provider: {config.embedding_provider}")
    print(f"Embedding model: {config.embedding_model}")
    print(f"Embedding dim: {config.embedding_dim}")
    print(f"Embedding schema version: {config.embedding_schema_version}")
    print(f"GEMINI_API_KEY present: {str(config.gemini_api_key_present).lower()}")
    print(f"Fake embeddings allowed: {str(config.allow_fake_embeddings).lower()}")
    print(f"Legacy vector fallback allowed: {str(config.allow_legacy_vector_fallback).lower()}")
    print(f"Keyword fallback allowed: {str(config.allow_keyword_fallback).lower()}")
    print(f"Vector strict mode: {str(config.vector_space_strict).lower()}")
    print(f"Canonical embedding space id: {config.canonical_embedding_space_id}")
    print(f"Active chunks table: {vector_store.table_name}")
    print(f"Active marketing vectors table: {vector_store.marketing_table_name}")
    if not payload["ok"]:
        print("Status: BLOCKING")
        for reason in payload["blocking_reasons"]:
            print(f"- {reason}")
        print(f"Recommended action: {payload['recommended_action']}")
    return exit_code


def _ingest(args: argparse.Namespace) -> int:
    result = ingest_sources(
        project_id=args.project_id,
        product_id=args.product_id,
        path=args.path,
        domain=args.domain,
        ownership=args.ownership,
        modality=args.modality,
        asset_type=args.asset_type,
        usage_hint=args.usage_hint,
        reuse_permission=args.reuse_permission,
        metadata_path=args.metadata_path,
        ingest_kind=args.ingest_kind,
    )

    print("Ingest complete")
    print(f"Source ID: {result.source_id}")
    print(f"Chunk count: {result.chunk_count}")
    print(f"Raw path: {result.raw_path}")
    print(f"Duplicate source: {result.duplicate_source}")
    if getattr(result, "creative_count", None) is not None:
        print(f"Creative count: {result.creative_count}")
    if getattr(result, "wrapper", None):
        print(f"Wrapper: {result.wrapper}")
    if result.asset_id:
        print(f"Asset ID: {result.asset_id}")
    print(
        "Embedding: "
        f"{result.embedding_provider}/{result.embedding_model} "
        f"dim={result.embedding_dim}"
    )
    return 0


def _ingest_dpro(args: argparse.Namespace) -> int:
    result = ingest_dpro_creatives_file(
        project_id=args.project_id,
        product_id=args.product_id,
        path=args.path,
    )

    print("DPro MCP ingest complete")
    print(f"Creative count: {result.creative_count}")
    print(f"Chunk count: {len(result.chunk_ids)}")
    print(f"Raw path: {result.raw_path}")
    print(f"Wrapper: {result.wrapper}")
    print(f"Duplicate chunks updated: {result.skipped_duplicate_chunk_count}")
    print(
        "Embedding: "
        f"{result.embedding_provider}/{result.embedding_model} "
        f"dim={result.embedding_dim}"
    )
    print(f"JSON: {asdict(result)}")
    return 0


def _ingest_dpro_manga_scripts(args: argparse.Namespace) -> int:
    result = ingest_dpro_manga_scripts(
        project_id=args.project_id,
        product_id=args.product_id,
        youtube_analysis_path=args.youtube_analysis,
        manga_article_rag_path=args.manga_article_rag,
        output_dir=args.output_dir,
        generated_ocr_path=args.generated_ocr,
        panel_manifest_path=args.panel_manifest,
    )

    print("DPro manga script pattern ingest complete")
    print(f"Chunk count: {result.chunk_count}")
    print(f"Source count: {len(result.source_ids)}")
    print(f"Output dir: {result.output_dir}")
    print(f"Chunks path: {result.chunks_path}")
    print(f"Report path: {result.report_path}")
    print(f"Policy path: {result.policy_path}")
    print(f"Respectful reuse audit: {result.respectful_reuse_audit_path}")
    print(f"Script similarity audit: {result.script_similarity_audit_path}")
    print(f"Raw text leak count: {result.raw_text_leak_count}")
    print(f"Chunk type counts: {json.dumps(result.chunk_type_counts, ensure_ascii=False, sort_keys=True)}")
    print(
        "Embedding: "
        f"{result.embedding_provider}/{result.embedding_model} "
        f"dim={result.embedding_dim}"
    )
    print(f"JSON: {json.dumps(asdict(result), ensure_ascii=False, sort_keys=True)}")
    return 0


def _search(args: argparse.Namespace) -> int:
    result = search_rag(
        query=args.query,
        project_id=args.project_id,
        product_id=args.product_id,
        domain=args.domain,
        source_type=args.source_type,
        ownership=args.ownership,
        modality=args.modality,
        chunk_type=args.chunk_type,
        top_k=args.top_k,
        allow_keyword_fallback=args.allow_keyword_fallback,
    )

    print(f"Query: {args.query}")
    print(f"Result count: {len(result.useful_chunks)}")
    print(f"Learning count: {len(result.useful_learnings)}")
    for chunk in result.useful_chunks:
        print()
        print(f"Chunk ID: {chunk['chunk_id']}")
        print(f"Type: {chunk['chunk_type']} | Domain: {chunk['domain']} | Score: {chunk['score']}")
        print(f"Source: {chunk['source_locator']}")
        print(f"Text: {_excerpt(chunk['text'])}")
        if chunk.get("market_creative_score_missing"):
            print("Warning: market_creative_score_missing")
            print(f"Recommended ingest kind: {chunk.get('recommended_ingest_kind', 'dpro_mcp_json')}")
            for warning in chunk.get("warnings", []):
                if isinstance(warning, dict) and warning.get("message"):
                    print(f"Warning detail: {warning['message']}")
    for learning in result.useful_learnings:
        print()
        print(f"Learning ID: {learning.get('insight_id', '')}")
        print(f"Type: {learning.get('insight_type', '')} | Score: {learning.get('score', '')}")
        if learning.get("learning_evidence_status"):
            print(f"Learning evidence status: {learning['learning_evidence_status']}")
        if learning.get("outcome_validation_source"):
            print(f"Outcome validation source: {learning['outcome_validation_source']}")
        if "owned_outcome_validated" in learning:
            print(f"Owned outcome validated: {learning['owned_outcome_validated']}")
        if learning.get("learning_record_id"):
            print(f"Learning record ID: {learning['learning_record_id']}")
        print(f"Text: {_excerpt(learning.get('insight_text', ''))}")
    if result.missing_info:
        print()
        print("Warnings:")
        for item in result.missing_info:
            print(f"- {item}")
    return 0


def _evidence(args: argparse.Namespace) -> int:
    result = get_evidence(target_id=args.id)
    if not result.get("found"):
        print(result.get("message", f"Evidence target not found: {args.id}"))
        return 1

    print(f"Target ID: {result.get('target_id')}")
    print(f"Target type: {result.get('target_type')}")
    if result.get("source_id"):
        print(f"Source ID: {result.get('source_id')}")
    if result.get("locator"):
        print(f"Locator: {result.get('locator')}")
    if result.get("raw_path"):
        print(f"Raw path: {result.get('raw_path')}")
    if result.get("text"):
        print(f"Text: {result.get('text')}")
    if result.get("learning_evidence_status"):
        print(f"Learning evidence status: {result['learning_evidence_status']}")
    if result.get("outcome_validation_source"):
        print(f"Outcome validation source: {result['outcome_validation_source']}")
    if "owned_outcome_validated" in result:
        print(f"Owned outcome validated: {result['owned_outcome_validated']}")
    if result.get("learning_record_id"):
        print(f"Learning record ID: {result['learning_record_id']}")
    for key in ("supporting_chunk_ids", "supporting_insight_ids", "related_hypothesis_ids", "reflection_ids"):
        if result.get(key):
            print(f"{key}: {', '.join(result[key])}")
    for chunk in result.get("supporting_chunks", []):
        print()
        print(f"Supporting chunk: {chunk.get('chunk_id')}")
        print(f"Locator: {chunk.get('locator', '')}")
        print(f"Raw path: {chunk.get('raw_path', '')}")
        print(f"Text: {chunk.get('text', '')}")
    return 0


def _insights(args: argparse.Namespace) -> int:
    result = create_insights(
        project_id=args.project_id,
        product_id=args.product_id,
        insight_type=args.insight_type,
        query=args.query,
        domain=args.domain,
        max_insights=args.max_insights,
    )
    print("Insights complete")
    print(f"Created count: {len(result.created_insights)}")
    print(f"Reused count: {len(result.reused_insights)}")
    for item in [*result.created_insights, *result.reused_insights]:
        print()
        print(f"Insight ID: {item['insight_id']}")
        print(f"Type: {item['insight_type']} | Confidence: {item['confidence']}")
        print(f"Supporting chunks: {', '.join(item['supporting_chunk_ids'])}")
        if item["assumptions"]:
            print(f"Assumptions: {', '.join(item['assumptions'])}")
        print(f"Text: {item['insight_text']}")
    return 0


def _missing_info(args: argparse.Namespace) -> int:
    result = identify_missing_info(
        project_id=args.project_id,
        product_id=args.product_id,
        target_output=args.target_output,
        domain=args.domain,
    )
    print("Missing info complete")
    print(f"Missing count: {len(result.missing_info) + len(result.missing_evidence) + len(result.missing_assets)}")
    print(f"Weak hypothesis count: {len(result.weak_hypotheses)}")
    print(f"Learning warning count: {len(result.learning_warnings)}")
    if result.learning_warnings:
        print("Learning warnings:")
        for warning in result.learning_warnings:
            print(f"- {warning.get('learning_record_id', '')}: {warning.get('reason', '')}")
            if warning.get("outcome_validation_source"):
                print(f"  Outcome validation source: {warning['outcome_validation_source']}")
            if warning.get("learning_evidence_status"):
                print(f"  Learning evidence status: {warning['learning_evidence_status']}")
    print("Owner questions:")
    for question in result.owner_questions:
        print(f"- {question}")
    print("Recommended next actions:")
    for action in result.recommended_next_actions:
        print(f"- {action}")
    return 0


def _brief(args: argparse.Namespace) -> int:
    result = get_marketing_brief(
        project_id=args.project_id,
        product_id=args.product_id,
        output_type=args.output_type,
        target_audience=args.target_audience,
        auto_create_insights=not args.no_auto_insights,
        run_id=args.run_id,
        product_slug=args.product_slug,
        input_manifest=args.input_manifest,
        export_dir=args.export_dir,
    )
    print("Marketing brief complete")
    print(f"Project ID: {result.project_id}")
    print(f"Product ID: {result.product_id}")
    print(f"Output type: {result.output_type}")
    print(f"Confidence: {result.confidence}")
    print(f"Evidence count: {len(result.evidence)}")
    print(f"High exposure fit creatives: {len(result.high_exposure_fit_creatives)}")
    print(f"DPro acquisition winner proxies: {len(result.dpro_acquisition_winner_proxies)}")
    print(f"DPro high exposure market observations: {len(result.dpro_high_exposure_market_observations)}")
    if result.dpro_objective_breakdown:
        print(
            "DPro objective breakdown: "
            f"acquisition={result.dpro_objective_breakdown.get('acquisition', 0)}, "
            f"awareness={result.dpro_objective_breakdown.get('awareness', 0)}, "
            f"unknown={result.dpro_objective_breakdown.get('unknown', 0)}"
        )
    print(f"Missing information count: {len(result.missing_information)}")
    print(f"Rejected/weakened hypotheses: {len(result.rejected_or_weakened_hypotheses)}")
    if result.decision_engine:
        decision_engine_status = result.decision_engine.get("status", "unknown")
        print(f"Decision engine: {decision_engine_status}")
        print(f"Champion voice: {result.decision_engine.get('selected_voice_id', '')}")
        print(f"Challenger count: {result.decision_engine.get('challenger_count', 0)}")
        if args.export_dir and decision_engine_status == "pass":
            print(f"Decision artifacts exported: {args.export_dir}")
    for label, field in (
        ("USP", result.usp),
        ("Priority demand", result.priority_demand),
        ("New belief", result.new_belief),
        ("Ad concept", result.ad_concept),
        ("Copy direction", result.copy_direction),
    ):
        print()
        print(f"{label}: {_excerpt(field['text'])}")
        if field.get("supporting_chunk_ids"):
            print(f"Supporting chunks: {', '.join(field['supporting_chunk_ids'])}")
        if field.get("assumptions"):
            print(f"Assumptions: {', '.join(field['assumptions'])}")
    if result.avoidance_rules:
        print()
        print("Avoidance rules:")
        for rule in result.avoidance_rules:
            print(f"- {_excerpt(rule['insight_text'])}")
    return 0


def _preflight(args: argparse.Namespace) -> int:
    result = run_preflight(
        PreflightOptions(
            target_output=args.target_output,
            project_id=args.project_id,
            product_id=args.product_id,
            run_dir=args.run_dir,
            output_dir=args.output_dir,
            require_openai=args.require_openai,
            require_gemini=args.require_gemini,
            require_real_embedding=args.require_real_embedding,
            require_dpro_mcp=args.require_dpro_mcp,
        )
    )
    print("Preflight complete")
    print(f"Status: {'BLOCKING' if result.blocking else 'PASS'}")
    print(f"Output dir: {result.output_dir}")
    print(f"Blocking count: {result.report['summary']['blocking_count']}")
    for issue in result.report["blocking_issues"]:
        print(f"- {issue['capability']}: {issue['status']} - {issue['reason']}")
    return result.exit_code


def _audit_dpro_spend_weights(args: argparse.Namespace) -> int:
    payload = audit_dpro_spend_weight_runtimes(args.root)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        return 0
    _print_dpro_spend_weight_report(payload)
    return 0


def _backfill_dpro_spend_weights(args: argparse.Namespace) -> int:
    try:
        payload = backfill_dpro_spend_weight_runtimes(args.root, yes=args.yes)
    except ValueError as exc:
        if args.json:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, sort_keys=True))
        else:
            print(str(exc))
        return 2
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        return 0
    _print_dpro_spend_weight_report(payload)
    return 0


def _audit_legacy_dpro_reingest(args: argparse.Namespace) -> int:
    payload = audit_legacy_dpro_reingest_candidates(args.root)
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
        return 0
    totals = payload.get("totals", {})
    print("Legacy DPro reingest audit")
    print(f"Root: {payload.get('root')}")
    print(f"Runtime count: {totals.get('runtime_count', 0)}")
    print(f"Legacy chunks: {totals.get('legacy_chunk_count', 0)}")
    print(f"Raw DPro MCP JSON candidates: {totals.get('raw_dpro_mcp_json_candidate_count', 0)}")
    print(f"Derived summaries/chunk bundles: {totals.get('derived_summary_count', 0)}")
    for runtime in payload.get("runtimes", []):
        print()
        print(f"- {runtime.get('runtime_path')}: {runtime.get('legacy_chunk_count')} legacy chunks")
        for source in runtime.get("legacy_sources", [])[:8]:
            print(
                "  "
                f"{source.get('chunk_count')} chunks | {source.get('reingest_status')} | "
                f"{source.get('locator') or source.get('raw_path')}"
            )
    return 0


def _print_dpro_spend_weight_report(payload: dict[str, object]) -> None:
    totals = payload.get("totals", {})
    print("DPro spend weight audit")
    print(f"Mode: {payload.get('mode', '')}")
    print(f"Runtime count: {totals.get('runtime_count', 0)}")
    print(f"Scored DPro chunks: {totals.get('scored_dpro_chunk_count', 0)}")
    print(f"Needs update: {totals.get('needs_update_count', 0)}")
    print(f"Updated: {totals.get('updated_count', 0)}")
    print(f"Unscored legacy DPro chunks: {totals.get('unscored_legacy_count', 0)}")
    print(f"Backups: {totals.get('backup_count', 0)}")


def _reembed_vectors(args: argparse.Namespace) -> int:
    base_config = RuntimeConfig.from_env()
    provider = args.provider or base_config.embedding_provider
    if provider == "auto":
        provider = RuntimeConfig.from_env().embedding_provider
    default_model = "gemini-embedding-2" if provider == "gemini" else "fake-deterministic"
    default_dim = 3072 if provider == "gemini" else 16
    config = RuntimeConfig(
        data_dir=base_config.data_dir,
        embedding_provider=provider,
        embedding_model=args.model or (base_config.embedding_model if base_config.embedding_provider == provider else default_model),
        embedding_dim=args.dim or (base_config.embedding_dim if base_config.embedding_provider == provider else default_dim),
        embedding_schema_version=args.schema_version or base_config.embedding_schema_version,
        runtime_profile=base_config.runtime_profile,
        gemini_api_key_present=base_config.gemini_api_key_present,
        allow_fake_embeddings=base_config.allow_fake_embeddings,
        vector_space_strict=base_config.vector_space_strict,
        allow_legacy_vector_fallback=base_config.allow_legacy_vector_fallback,
        allow_keyword_fallback=base_config.allow_keyword_fallback,
    )
    with SQLiteMetadataStore(config) as store:
        chunks = store.chunks.list_all(args.project_id, args.product_id)
        vector_store = LanceDBVectorStore(config)
        coverage = vector_store.audit_chunk_vector_coverage(chunks)
        print("Reembed vectors")
        print(f"Chunk count: {len(chunks)}")
        print(f"Target table: {vector_store.table_name}")
        print(f"Embedding: {config.embedding_provider}/{config.embedding_model} dim={config.embedding_dim}")
        if args.check_only:
            print(json.dumps(_coverage_public_payload(coverage), ensure_ascii=False, sort_keys=True))
            return 0 if coverage["ok"] or not args.strict else 2
        if args.dry_run:
            print("Dry run: no vectors written")
            return 0

        validate_embedding_runtime(config, operation="reembed-vectors")
        provider_impl = _embedding_provider_for_config(config)
        for chunk in chunks:
            vector = provider_impl.embed_text(chunk.text)
            previous_embedding_space = {
                "provider": chunk.embedding_provider,
                "model": chunk.embedding_model,
                "dim": chunk.embedding_dim,
                "schema_version": chunk.schema_version,
            }
            canonical_space = {
                "provider": provider_impl.provider_name,
                "model": provider_impl.model_name,
                "dim": provider_impl.dimension,
                "schema_version": provider_impl.schema_version,
            }
            updated_chunk = replace(
                chunk,
                embedding_provider=provider_impl.provider_name,
                embedding_model=provider_impl.model_name,
                embedding_dim=provider_impl.dimension,
                schema_version=provider_impl.schema_version,
                metadata={
                    **chunk.metadata,
                    "previous_embedding_space": chunk.metadata.get("previous_embedding_space", previous_embedding_space),
                    "canonical_embedding_space": canonical_space,
                },
            )
            vector_store.upsert_chunk_vector(
                chunk_id=updated_chunk.chunk_id,
                source_id=updated_chunk.source_id,
                project_id=updated_chunk.project_id,
                product_id=updated_chunk.product_id,
                domain=updated_chunk.domain,
                chunk_type=updated_chunk.chunk_type,
                text=updated_chunk.text,
                vector=vector,
                embedding_provider=updated_chunk.embedding_provider,
                embedding_model=updated_chunk.embedding_model,
                embedding_dim=updated_chunk.embedding_dim or len(vector),
                schema_version=updated_chunk.schema_version,
                content_hash=updated_chunk.content_hash,
                created_at=updated_chunk.created_at,
            )
            store.chunks.update(updated_chunk)
        coverage = vector_store.audit_chunk_vector_coverage(store.chunks.list_all(args.project_id, args.product_id))
        if args.strict and not coverage["ok"]:
            print(json.dumps(_coverage_public_payload(coverage), ensure_ascii=False, sort_keys=True))
            return 2
    print("Reembed complete")
    return 0


def _json_status_payload(payload: dict[str, object]) -> dict[str, object]:
    return {
        "ok": payload["ok"],
        "runtime_profile": payload["runtime_profile"],
        "provider": payload["provider"],
        "model": payload["model"],
        "dim": payload["dim"],
        "schema_version": payload["schema_version"],
        "gemini_api_key_present": payload["gemini_api_key_present"],
        "fake_embeddings_allowed": payload["fake_embeddings_allowed"],
        "vector_strict_mode": payload["vector_strict_mode"],
        "canonical_embedding_space_id": payload["canonical_embedding_space_id"],
        "recommended_action": payload["recommended_action"],
        "active_chunks_table": payload["active_chunks_table"],
        "active_marketing_vectors_table": payload["active_marketing_vectors_table"],
    }


def _coverage_public_payload(coverage: dict[str, object]) -> dict[str, object]:
    return {
        "total_chunks": coverage["total_chunks"],
        "embedded_chunks": coverage["embedded_chunks"],
        "missing_vectors": coverage["missing_vectors"],
        "stale_vectors": coverage["stale_vectors"],
        "active_vector_table": coverage["active_vector_table"],
        "provider": coverage["provider"],
        "model": coverage["model"],
        "dim": coverage["dim"],
        "schema_version": coverage["schema_version"],
        "ok": coverage["ok"],
    }


def _embedding_provider_for_config(config: RuntimeConfig):
    if config.embedding_provider == "fake":
        return FakeEmbeddingProvider(dimension=config.embedding_dim)
    if config.embedding_provider == "gemini":
        return GeminiEmbeddingProvider(model_name=config.embedding_model, dimension=config.embedding_dim)
    raise ValueError(f"Unsupported embedding provider: {config.embedding_provider}")


def _excerpt(text: str, limit: int = 180) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 3] + "..."


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if hasattr(args, "func"):
        return args.func(args)

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
