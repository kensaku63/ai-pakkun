# Release Notes: v0.1.0

## Release Summary

v0.1.0 is the Production Core v0 release of Marketing Agentic RAG OS.

It ships a local-first, evidence-backed RAG Core for marketing agent workflows, including source ingestion, search, evidence retrieval, insight creation, marketing brief generation, missing-info detection, fixture-backed analysis workflows, and the Learning Loop Layer.

Latest verified release commit after publish-blocker fix:

- `f04fa34 fix: accept schema id in get_evidence tool`

Publish-blocker fix included:

- `get_evidence` now accepts the schema-required `id` keyword while preserving `target_id` as a backward-compatible alias.
- Conflicting `id` / `target_id` values raise a clear `ValueError`, and missing IDs raise `ValueError("id is required")`.
- This keeps CLI `--id` behavior intact while allowing MCP/schema dispatchers to call `get_evidence(**{"id": ...})`.

## Current Worktree Addendum

The current worktree has advanced beyond the original v0.1.0 release snapshot.
It now bundles a local stdio MCP runtime through `marag-mcp`, exposing the same six core tools over newline-delimited JSON-RPC.
Streamable HTTP and remote hosted MCP runtime support remain out of scope.
It also carries `google-genai` as a direct dependency so `uv run marag preflight --require-gemini` can probe Gemini Embedding 2 without extra install flags.
This is a verified capability path, not a claim that production Gemini credentials are valid in every environment.
The original release-snapshot wording below about an optional Gemini adapter is superseded for the current worktree by this addendum.

## What Is Included

- uv Python package with CLI entrypoint `marag`.
- SQLite metadata store under the local runtime directory.
- LanceDB local vector store under the local runtime directory.
- Deterministic fake embedding provider for tests and local development.
- Gemini embedding provider path backed by the direct `google-genai` dependency in the current worktree; credentials are still required for live Gemini verification.
- Raw evidence preservation under `.marag/raw/`.
- Raw logs as cold storage, excluded from default RAG search.
- Six core local tools:
  - `ingest_sources`
  - `search_rag`
  - `get_evidence`
  - `create_insights`
  - `get_marketing_brief`
  - `identify_missing_info`
- Product Analysis, LP Analysis, Article LP Analysis, and Demand-STP fixture workflows.
- Learning Loop Layer:
  - hypotheses
  - Self-Refine runs
  - creative outcomes
  - reflections
  - learning insights
  - rejected/weakened hypothesis handling
  - winning/losing learning handling
  - avoidance rules in the next brief
- MCP-compatible schemas for the six core tools.
- Local stdio MCP runtime through `marag-mcp` in the current worktree.
- Optional disabled-by-default adapter boundaries for Notion, Supabase, DPro, and Squad beyond.
- Executable evals and acceptance hardening tests.

## What Is Not Included

- Streamable HTTP or remote hosted MCP runtime.
- Real Notion, Supabase, DPro, or Squad beyond integrations.
- Environment-wide valid Gemini production credentials; use `marag preflight --require-gemini` to verify the current session.
- Image understanding.
- Video transcription.
- Long-term memory pruning.
- Advanced legal/compliance checker.

These are post-MVP concerns.

## Setup Commands

```bash
uv sync
uv run marag --version
uv run marag status
```

## Six-Tool CLI Smoke Commands

Use a fresh runtime for smoke testing:

```bash
export MARAG_DATA_DIR=/tmp/marag-v0-1-0-release

uv run marag status
uv run marag ingest_sources --project-id release --product-id demo --path tests/fixtures/product.md
uv run marag ingest_sources --project-id release --product-id demo --path tests/fixtures/lp.html --domain lp
uv run marag search_rag --project-id release --product-id demo --query USP
uv run marag get_evidence --id <source_id_or_chunk_id_or_record_id>
uv run marag create_insights --project-id release --product-id demo --type auto
uv run marag get_marketing_brief --project-id release --product-id demo --output-type lp
uv run marag identify_missing_info --project-id release --product-id demo --target-output lp
```

## Acceptance Verification Commands

```bash
uv sync
uv run pytest
uv run python evals/self_refine_eval.py
uv run python evals/reflection_eval.py
uv run python evals/learning_loop_eval.py
git diff --check
git status --short
```

## Test And Eval Status

Final release verification after P1 fix:

- `uv run --no-editable pytest tests/test_get_evidence_tool.py tests/test_tool_schemas.py tests/test_evidence.py`: passed with `18 passed`
- `uv run --no-editable pytest`: passed with `103 passed`
- `evals/self_refine_eval.py`: passed with `status: pass`
- `evals/reflection_eval.py`: passed with `status: pass`
- `evals/learning_loop_eval.py`: passed with `status: pass`
- Fresh six-tool CLI smoke passed with `MARAG_DATA_DIR=/tmp/marag-v0-1-0-release-final`.

Final release verification status is also recorded in `docs/release_checklist.md`.

## Local-First Runtime Paths

Default runtime directory:

- `.marag/raw/` for raw evidence
- `.marag/db/metadata.sqlite` for SQLite metadata
- `.marag/db/lancedb/` for local LanceDB vectors
- `.marag/logs/` for cold raw logs

Override with:

```bash
export MARAG_DATA_DIR=/path/to/runtime
```

## External Adapter Boundary Notes

- Notion, Supabase, DPro, and Squad beyond adapters are disabled by default.
- They are no-dependency adapter boundaries/mocks in v0.1.0.
- External SDKs and credentials are not required for local tests or local smoke flows.
- Real external integrations are post-MVP.

## Recommended v0.2.0 Roadmap

- Add remote or HTTP MCP runtime support if production clients require it.
- Expand fixture diversity and adversarial missing-info coverage.
- Improve marketing chunking profiles without splitting the single RAG Core.
- Add richer schema examples and versioned response fixtures.
- Add optional real integration implementations behind the existing disabled-by-default adapter boundaries.
- Keep strengthening Gemini preflight diagnostics while preserving fake embeddings as the test default.
