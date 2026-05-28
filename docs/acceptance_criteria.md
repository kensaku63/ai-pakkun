# Acceptance Criteria

Production Core v0 is accepted only when all critical criteria pass.

## Critical

- uv sync works.
- Package imports successfully.
- Local fixture ingestion works.
- Duplicate ingestion is idempotent.
- search_rag returns useful evidence-backed results.
- get_evidence returns source evidence.
- create_insights creates evidence-backed insights.
- get_marketing_brief returns a structured brief.
- identify_missing_info returns missing data, missing evidence, and weak hypotheses.
- Product Analysis RAG works with fixtures.
- LP / Article LP Analysis RAG works with fixtures.
- Demand-STP workflow works with fixtures.
- Hypotheses are saved with status.
- Self-Refine stores draft, evaluation, critique, refine, and final.
- creative_outcomes connect to hypotheses.
- creative_outcomes can create reflections.
- reflections can create learning insights.
- learning insights are searchable.
- get_marketing_brief uses winning/losing learnings and avoidance rules.
- rejected/weakened hypotheses are not reused uncritically.
- raw logs are saved but excluded from default search.
- evidence traceability is maintained.
- README has setup and usage.
- docs/distribution_run_log.md has final verification status.

## Important

- External integrations are optional.
- Notion sync does not sync all chunks.
- Supabase is not required.
- DPro is not required for local tests.
- Squad beyond is not required for local tests.
- Tests can run without real embedding API key.

## Post-MVP

- Advanced image understanding
- Full DPro integration
- Full Squad beyond integration
- Full Notion dashboard
- Supabase production adapter
- Legal risk checker
- Long-term memory pruning
