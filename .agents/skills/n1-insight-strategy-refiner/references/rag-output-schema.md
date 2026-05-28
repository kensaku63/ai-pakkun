# RAG Output Schema

Use this reference when producing RAG-ready chunks or ingesting the N1 strategy into MARAG.

## Default MARAG Target

- `domain`: `market_strategy`
- `modality`: `n1_insight_strategy`
- `ownership`: `owned_strategy` when created for the owner; use `public_reference` only for raw external source summaries.
- `evidence_state`: one of `owned_fact`, `owned_outcome`, `market_observation`, `learning_rag`, `creative_hypothesis`, `missing_info`.

## Recommended Chunk Types

Use these `chunk_type` values:

- `n1_profile`
- `n1_current_belief`
- `belief_gap`
- `brain_competitor`
- `desired_new_cognition`
- `new_cognition_trigger`
- `instinct_insight`
- `proof_need`
- `objection`
- `direct_sales_round`
- `offer_change`
- `product_change`
- `cta_resistance`
- `creative_brief`
- `forbidden_claim`
- `missing_info`

## Chunk Object

Each chunk should include:

```json
{
  "chunk_id": "project_product_n1_current_belief_001",
  "chunk_type": "n1_current_belief",
  "domain": "market_strategy",
  "modality": "n1_insight_strategy",
  "project_id": "project",
  "product_id": "product",
  "text": "Human-readable evidence or strategy synthesis.",
  "metadata": {
    "source_id": "source_or_strategy_id",
    "source_url": "local:artifact.md",
    "source_type": "owned_fact",
    "evidence_state": "creative_hypothesis",
    "claim_safety": "not_outcome_proof",
    "confidence": "medium",
    "language": "ja",
    "target_output": "lp",
    "generated_at": "YYYY-MM-DDTHH:mm:ssZ"
  }
}
```

## Ingest Report

`rag_n1_strategy_ingest_report.json` should include:

- `status`: `PASS`, `PASS_CHUNKS_ONLY`, `BLOCKED_RUNTIME_UNAVAILABLE`, or `BLOCKED_CLAIM_RISK`;
- `project_id`;
- `product_id`;
- `marag_data_dir`;
- `source_path`;
- `chunk_count`;
- `source_id` and `asset_id` when MARAG ingest succeeds;
- embedding provider/model/dim;
- smoke queries and result counts;
- limitations.

## Smoke Queries

Run at least five searches after ingest:

- current belief and belief gap;
- desired new cognition;
- instinct insight;
- final CTA resistance;
- offer/product changes;
- forbidden claims.

## Claim Safety

RAG chunks must preserve evidence boundaries. Do not write chunks that make market observations sound like owned outcomes.

Unsafe:

- "DPro proves this hook converts."
- "Competitor ads prove this sells."
- "Reddit proves everyone fears X."

Safe:

- "DPro observed repeated hook patterns; use as market_observation."
- "Competitor pages suggest this CTA structure is common; do not copy wording."
- "Public social discussion suggests this objection may matter; treat as hypothesis."
