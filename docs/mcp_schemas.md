# MCP-Compatible Tool Schemas

Production Core v0 exposes exactly six public tool contracts. Those six contracts are available through exact CLI aliases, through `marketing_agentic_rag_os.tools.schemas`, and through the bundled local stdio MCP runtime.

The six tool names are:

- `ingest_sources`
- `search_rag`
- `get_evidence`
- `create_insights`
- `get_marketing_brief`
- `identify_missing_info`

## Local CLI Mapping

The CLI accepts the exact tool names:

```bash
uv run marag ingest_sources --project-id demo --product-id demo --path tests/fixtures/product.md
uv run marag ingest_sources --project-id demo --product-id demo --path tests/fixtures/article_lp_media_blocks.json --domain article_lp
uv run marag ingest_sources --project-id demo --product-id demo --path tests/fixtures/owned_asset.md --domain creative_asset --modality asset_description --metadata-path tests/fixtures/owned_asset_meta.json
uv run marag ingest_sources --project-id demo --product-id demo --path saved-dpro-result.json --domain market --ingest-kind dpro_mcp_json
uv run marag search_rag --project-id demo --product-id demo --query "USP"
uv run marag get_evidence --id <source_id_or_chunk_id_or_record_id>
uv run marag create_insights --project-id demo --product-id demo --type auto
uv run marag get_marketing_brief --project-id demo --product-id demo --output-type lp
uv run marag get_marketing_brief --project-id demo --product-id demo --output-type article_lp
uv run marag identify_missing_info --project-id demo --product-id demo --target-output lp
```

Short aliases remain available for local convenience: `ingest`, `search`, `evidence`, `insights`, `brief`, and `missing-info`.

The CLI also includes local-only operational commands such as `preflight`, `ingest-dpro-mcp-json`, `audit-dpro-spend-weights`, `backfill-dpro-spend-weights`, and `audit-legacy-dpro-reingest`. They are not exposed through MCP `tools/list` and do not expand the public six-tool contract.

## Local stdio MCP Runtime

Start the local MCP server with:

```bash
uv run marag-mcp
```

The runtime uses newline-delimited JSON-RPC over stdin/stdout. It writes only valid MCP messages to stdout.

Supported methods:

- `initialize`
- `notifications/initialized`
- `ping`
- `tools/list`
- `tools/call`

Example:

```bash
printf '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}\n{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}\n' | uv run marag-mcp
```

`tools/call` returns both a serialized JSON `content` text item and `structuredContent` for clients that support structured tool results. Tool execution errors are returned as `isError=true` tool results; protocol errors such as malformed JSON, unknown methods, unknown tools, and invalid arguments use JSON-RPC errors.

Before dispatching to the tool wrappers, the runtime validates `arguments` against each tool's `input_schema`: required fields, unknown fields when `additionalProperties=false`, basic JSON types, array item types, and declared numeric minimums.

## Schema Source Of Truth

Use this Python entrypoint when wiring an MCP server:

```python
from marketing_agentic_rag_os.tools.schemas import get_tool_schemas

tool_schemas = get_tool_schemas()
```

Each schema object has:

- `name`
- `version` tool version
- `description`
- `input_schema`
- `output_schema`
- `error_schema`
- `idempotency`
- `examples`

`get_evidence --id` accepts any supported evidence target ID:

- `source_id`
- `chunk_id`
- `insight_id`
- `hypothesis_id`
- `reflection_id`
- `creative_outcome_id`

## Error Response

The `error_schema` defines the error response shape for each tool.

MCP wrappers should normalize tool exceptions into the documented `error_schema` shape:

```json
{
  "ok": false,
  "tool_name": "search_rag",
  "error": {
    "code": "validation_error",
    "message": "search query must not be empty",
    "details": {}
  }
}
```

## Idempotency

The schema source records idempotency notes per tool. Important v0 behavior:

- `ingest_sources` is idempotent by project, product, and source content hash.
- `create_insights` reuses matching insights with the same type, text, and supporting chunks.
- `search_rag`, `get_evidence`, and `identify_missing_info` are read-style operations, though they can write cold tool-call logs.
- `get_marketing_brief` is deterministic for current local state, but can auto-create heuristic insights unless `auto_create_insights=false`.

## Examples

Each tool schema includes executable-style examples for the minimum local MVP request shape.

## Article LP And Owned Asset Extensions

The public interface remains the same six tools. Article LP analysis and owned-asset RAG are represented through existing fields:

- `ingest_sources.domain`: supports `article_lp` and `creative_asset`.
- `ingest_sources.modality`: supports skill-generated text such as `text`, `image_ocr`, `gif_ocr`, `video_ocr`, `video_transcript`, and `asset_description`.
- `ingest_sources.metadata_path`: accepts a JSON object for owned-asset metadata such as `asset_type`, `usage_hint`, `reuse_permission`, `source_locator`, and `best_for`.
- Saved DPro MCP JSON should use `ingest_sources(..., ingest_kind="dpro_mcp_json")` so market creative scores, objective metadata, risk gates, and the DPro cost/cost_difference exposure proxy policy are attached. Generic `domain="market"` DPro-like JSON is treated as legacy unscored market observation, not sales/CV proof.
- Scored DPro chunks preserve objective fields: `dpro_ad_objective_raw` is the DPro MCP source value, `canonical_ad_objective` is the production classification, and `dpro_objective_classification` explains whether the source was `dpro_ad_objective`, `manual_override`, `demo_offer_exception`, or `unknown`. `transition_type`, LP shape, CTA, and URL do not auto-convert awareness to acquisition.
- Scored DPro chunks include `dpro_spend_tier_code`, `dpro_reference_weight`, `strategy_priority_weight`, `public_safe_label`, and `claim_policy`. `search_rag` and `get_evidence` may return these public-safe fields, but must not return `internal_roas_hypothesis_band`.
- `claim_policy.public_claim_eligible=false` and `claim_policy.owned_outcome_required_for_performance_claim=true` mean DPro can guide strategy as `market_observation`, but cannot support public CVR, ROAS, sales, profit, No.1, or guaranteed-outcome claims.
- CSV learning imports that mark rows as winning or losing must include either a real experiment id with a recognized outcome metric column or an explicit owner-confirmed outcome flag; free-text `primary_metric` alone is not treated as owned outcome validation.
- `identify_missing_info` returns `learning_warnings` for quarantined learning rows so unverified or market-observation-only outcomes remain audit-visible without being reused as strong learnings.
- `get_evidence` may return provenance fields such as `metadata`, `learning_evidence_status`, `outcome_validation_source`, `owned_outcome_validated`, `learning_record_id`, and `learning_insight_ids` depending on the target record type.
- CLI `search_rag` and `get_evidence` display learning provenance fields such as `learning_evidence_status`, `outcome_validation_source`, `owned_outcome_validated`, and `learning_record_id` when they are present.
- `get_marketing_brief(...)`: keeps `high_exposure_fit_creatives` and also returns DPro sections such as `dpro_high_exposure_market_observations`, `dpro_objective_breakdown`, `dpro_acquisition_winner_proxies`, `dpro_budget_expansion_patterns`, `dpro_direct_response_hooks`, `dpro_reference_article_lps`, `market_scan_summary`, and `dpro_proxy_disclaimer`; these are market signals, not direct CV or revenue proof. The legacy-compatible `dpro_acquisition_winner_proxies` and `dpro_direct_response_hooks` are now canonical acquisition only.
- `get_marketing_brief(...)` ranks DPro candidates by `strategy_priority_weight` first, while preserving legacy `performance_proxy_strength` for compatibility.
- `get_marketing_brief(output_type="article_lp")`: returns `reference_article_patterns`, `sales_sequence`, `owned_asset_recommendations`, `image2_brief`, `media_coverage_report`, `agent_work_order`, `n1_concept_hypothesis`, `new_cognition_map`, `concept_proof_plan`, `what_we_learn`, `reference_constraints`, `sales_atom_sequence`, `image_slot_plan`, and `qa_gates`.
- If high-severity article LP QA gates are blocked, `get_marketing_brief(output_type="article_lp")` returns `decision_engine.status="blocked_by_qa_gates"` and does not produce Decision Engine artifacts or exports.
- `identify_missing_info(target_output="article_lp")`: raises high-severity missing gates for missing active N1/concept hypotheses, missing belief shifts, missing concept data sources, missing reference article LPs, missing media OCR/transcript chunks, and missing reference HTML/CSS style profiles.

## Local-First Boundaries

- The bundled MCP runtime is local stdio only; Streamable HTTP is out of scope for v0.
- No external API keys are required for tests.
- Raw logs remain cold storage and are not part of default `search_rag`.
- Notion, Supabase, DPro, and Squad beyond are intentionally outside these six core tool schemas and remain optional adapter concerns.
