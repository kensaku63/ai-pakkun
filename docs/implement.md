# Codex Implementation Instructions

## Operating Mode

Work milestone by milestone. Do not implement later milestones while completing the current one.

Before coding each milestone:

1. Inspect the repository state.
2. Confirm the milestone scope.
3. Update `docs/plans.md` or this file only if the plan no longer matches the actual repository.

After every milestone:

1. Run the most relevant verification commands.
2. Fix failures before moving forward.
3. Update `docs/distribution_run_log.md` with:
   - what changed
   - why it changed
   - verification commands
   - test results
   - failures and fixes
   - next step

Ask the owner only for true blockers:

- API keys
- credentials
- destructive operations
- product-scope tradeoffs
- external data that cannot be mocked

For everything else, choose a conservative local-first default and document it.

## Repository Defaults

- Package manager: uv
- Package name: `marketing_agentic_rag_os`
- CLI command: `marag`
- Python version: defined in `.python-version`
- Source layout: `src/marketing_agentic_rag_os/`
- Test runner: pytest
- Local runtime directory: `.marag/`
- Raw evidence directory: `.marag/raw/`
- Metadata DB path: `.marag/db/metadata.sqlite`
- LanceDB path: `.marag/db/lancedb/`
- Raw logs directory: `.marag/logs/`

## Architecture Defaults

- Keep the product local-first.
- Build one RAG Core, not separate vector databases per domain.
- Use `domain` and search profiles to specialize behavior inside the single RAG Core.
- Use LanceDB local as the default vector store starting in Milestone 2.
- Use SQLite as the default metadata store starting in Milestone 1.
- Use the local filesystem for raw evidence and raw logs.
- Use an embedding provider adapter.
- Use deterministic fake embeddings in tests.
- Use Gemini Embedding 2 only when configured by environment.
- Do not require external API keys for tests.
- Keep metadata minimal.
- Store marketing interpretation as insights, hypotheses, reflections, or learnings rather than excessive chunk metadata.
- Every insight, hypothesis, reflection, and learning must link back to evidence or be marked as an assumption.
- Raw logs are cold storage and must be excluded from default RAG search.

## Optional External Integrations

Notion, Supabase, DPro, and Squad beyond must stay optional adapters or mocks.

Rules:

- They must not be required for local setup.
- They must not be required for tests.
- They must not be imported on the default local path unless their optional dependency is installed/configured.
- Notion sync should sync summaries or curated insights, not every chunk.
- Supabase, DPro, and Squad beyond are post-local-core adapters unless explicitly scoped into a later milestone.

## Milestone 0 Scope

Milestone 0 is only project bootstrap.

Allowed:

- `.python-version`
- `pyproject.toml`
- `uv.lock`
- minimal package skeleton
- `__init__.py`
- `cli.py`
- `README.md`
- import and CLI smoke tests
- documentation update

Not allowed in Milestone 0:

- LanceDB implementation
- SQLite implementation
- ingestion implementation
- search implementation
- learning loop implementation
- Notion/Supabase/DPro/Squad beyond implementation

## Suggested Package Structure For Later Milestones

Use this structure when each milestone reaches the relevant subsystem:

```text
src/
  marketing_agentic_rag_os/
    __init__.py
    cli.py
    config.py
    core/
      ids.py
      hashes.py
      models.py
      storage.py
      evidence.py
    embeddings/
      base.py
      fake.py
      gemini.py
    rag/
      ingest.py
      chunking.py
      search.py
      insights.py
      brief.py
      missing_info.py
    learning/
      hypotheses.py
      self_refine.py
      outcomes.py
      reflections.py
      learnings.py
      logs.py
    tools/
      ingest_sources.py
      search_rag.py
      get_evidence.py
      create_insights.py
      get_marketing_brief.py
      identify_missing_info.py
    adapters/
      notion.py
      supabase.py
      dpro.py
      squad_beyond.py
```

## Future CLI Defaults

Later milestones should provide commands similar to:

```bash
uv run marag ingest --project-id demo --product-id demo --path tests/fixtures/product.md
uv run marag search --project-id demo --product-id demo --query "USP"
uv run marag evidence --id <chunk_or_insight_id>
uv run marag insights --project-id demo --product-id demo --type usp
uv run marag brief --project-id demo --product-id demo --output-type lp
uv run marag missing-info --project-id demo --product-id demo
```

Milestone 0 should only prove the command exists with `uv run marag --version` and `uv run marag status`.

## Future Response Shapes

`search_rag` should return structured objects with:

- answer
- useful_chunks
- useful_insights
- useful_hypotheses
- useful_learnings
- evidence
- confidence
- missing_info
- recommended_next_action

`get_marketing_brief` should return structured objects with:

- product_understanding
- usp
- core_competence
- priority_demand
- demand_score
- n1_profile
- existing_belief
- mental_competition
- buying_barrier
- new_belief
- ad_concept
- copy_direction
- key_visual_direction
- sales_writing_direction
- required_proof
- usable_owned_assets
- missing_information
- owner_questions
- relevant_hypotheses
- relevant_winning_learnings
- relevant_losing_learnings
- avoidance_rules
- previous_creative_outcomes
- reflection_summary
- supported_hypotheses
- rejected_or_weakened_hypotheses
- evidence
- confidence

## Testing Priority

Do not move to advanced features until these pass:

- package import
- CLI smoke tests
- fixture ingestion
- duplicate ingestion
- search
- evidence retrieval
- insight creation
- marketing brief creation
- hypothesis status handling
- Self-Refine logging
- reflection to learning conversion
- raw logs excluded from default search
