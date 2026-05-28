# Implementation Plan

This repository started as a specification pack. The implementation must move in small verified milestones and keep the local-first architecture intact.

## Milestone 0: Bootstrap uv Python Project

Tasks:

- Keep the existing specification files under Git control.
- Create `.python-version`, `pyproject.toml`, and `uv.lock`.
- Create the minimal `src/marketing_agentic_rag_os/` package skeleton.
- Add `marketing_agentic_rag_os.__init__`.
- Add a minimal `marag` CLI entrypoint.
- Add `README.md`.
- Add import and CLI smoke tests.
- Run `uv sync`.
- Run `uv run pytest`.
- Update `docs/distribution_run_log.md`.

Acceptance:

- Git is initialized and the original spec pack has an initial baseline commit.
- `uv sync` works.
- `uv run pytest` passes.
- The package imports successfully.
- `uv run marag --version` and `uv run marag status` work.
- No LanceDB, SQLite, ingestion, search, learning loop, or external integration implementation is added yet.

## Milestone 1: Local Core Schema And Storage

Tasks:

- Implement one local RAG Core with `sources`, `chunks`, `insights`, and `assets`.
- Add Learning Loop entities: `hypotheses`, `self_refine_runs`, `reflections`, `creative_outcomes`, `agent_runs`, `tool_call_logs`, `retrieval_logs`, `generation_logs`, `evaluation_logs`, and `owner_feedback_logs`.
- Use SQLite for metadata and local filesystem storage for raw evidence/logs.
- Define repository interfaces and stable IDs/content hashes.

Acceptance:

- Core entity create/read/list tests pass.
- Evidence link fields exist on evidence-backed records.
- Raw logs are stored separately and are not part of default RAG search.

## Milestone 2: Embedding Adapter And LanceDB Store

Tasks:

- Add a swappable embedding provider interface.
- Add deterministic fake embeddings for tests.
- Add a Gemini Embedding 2 adapter for configured real use.
- Add local LanceDB vector storage as the default vector store.
- Store provider, model, dimension, and schema version with embeddings.

Acceptance:

- Tests pass without external API keys.
- Embedding dimension mismatch is rejected.
- LanceDB is local-only by default.

## Milestone 3: Ingestion And Marketing Chunking

Tasks:

- Implement `ingest_sources` for local text, markdown, and HTML.
- Store raw evidence under `.marag/raw/`.
- Chunk by marketing and sales-writing units where possible.
- Embed chunks and prevent duplicate ingestion by content hash.

Acceptance:

- `tests/fixtures/product.md` ingests idempotently.
- `tests/fixtures/lp.html` ingests idempotently.
- Stored chunks preserve source/evidence traceability.

## Milestone 4: Search And Evidence Tools

Tasks:

- Implement `search_rag`.
- Implement `get_evidence`.
- Add semantic search with keyword fallback.
- Add domain/profile filters over the single RAG Core.

Acceptance:

- Fixture searches return useful evidence-backed results.
- Evidence lookup returns source, chunk, insight, or learning provenance.
- Raw logs are excluded from default search.

## Milestone 5: Insight And Missing-Info Tools

Tasks:

- Implement `create_insights`.
- Implement `identify_missing_info`.
- Support product, market, LP, proof, and learning insight types.
- Require every insight to link to evidence or be marked as an assumption.

Acceptance:

- Product fixture produces USP, core competence, proof, objection, and belief-shift insights.
- LP fixture produces sales-structure and reusable-pattern insights.
- Missing evidence and owner questions are reported.

## Milestone 6: Marketing Brief Tool

Tasks:

- Implement `get_marketing_brief`.
- Combine product truth, Demand-STP, N1, belief shift, LP patterns, assets, hypotheses, outcomes, reflections, and learnings.
- Surface missing information and rejected/weakened hypothesis warnings.

Acceptance:

- Structured brief includes evidence, confidence, missing information, winning/losing learnings, and avoidance rules.
- Rejected or weakened hypotheses are not reused uncritically.

## Milestone 7: Learning Loop Layer

Tasks:

- Implement hypotheses with status.
- Implement Self-Refine runs.
- Implement creative outcomes.
- Implement reflections.
- Convert reflections into searchable learning insights.

Acceptance:

- Hypothesis -> Self-Refine -> Outcome -> Reflection -> Learning -> Brief works with fixtures.
- Self-Refine stores draft, evaluation, critique, refinement, and final output.
- Learning insights are searchable and evidence traceable.

## Milestone 8: Six-Tool CLI And MCP-Compatible Schemas

Tasks:

- Expose exactly six local tools first: `ingest_sources`, `search_rag`, `get_evidence`, `create_insights`, `get_marketing_brief`, and `identify_missing_info`.
- Add CLI commands around those tools.
- Document MCP-compatible request and response schemas without requiring MCP runtime.

Acceptance:

- CLI smoke tests pass for all six tools.
- Tool schemas are documented.

## Milestone 9: Optional Adapter Boundaries

Tasks:

- Add optional adapter interfaces or mocks for Notion, Supabase, DPro, and Squad beyond.
- Keep all external integrations disabled by default.
- Ensure local mode never requires external credentials.

Acceptance:

- Local tests pass with no Notion, Supabase, DPro, Squad beyond, or real embedding credentials.
- Optional adapters can be mocked or disabled cleanly.

## Milestone 10: Final Evals And Documentation

Tasks:

- Replace placeholder evals with executable Self-Refine, Reflection, and Learning Loop evals.
- Update README with setup, env vars, fixture usage, CLI/MCP usage, and limitations.
- Update `docs/distribution_run_log.md` with final verification status.

Acceptance:

- Full test/eval suite passes.
- Production Core v0 acceptance criteria are traceable to tests or documented manual checks.
