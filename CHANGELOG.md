# Changelog

## v0.1.0 - Production Core v0

Production Core v0 establishes the local-first Marketing Agentic RAG OS foundation.

Included:

- Local-first uv Python package.
- SQLite metadata store.
- LanceDB local vector store.
- Deterministic fake embedding provider for tests and local development.
- Optional Gemini embedding adapter boundary.
- Six core local tools:
  - `ingest_sources`
  - `search_rag`
  - `get_evidence`
  - `create_insights`
  - `get_marketing_brief`
  - `identify_missing_info`
- Product Analysis workflow from fixtures.
- LP Analysis workflow from fixtures.
- Article LP Analysis workflow from fixtures.
- Demand-STP workflow from fixtures.
- Learning Loop Layer:
  - hypotheses
  - Self-Refine runs
  - creative outcomes
  - reflections
  - learning insights
  - rejected/weakened hypothesis handling
  - winning/losing learning handling
  - avoidance rules in the next brief
- Optional disabled-by-default adapter boundaries for:
  - Notion
  - Supabase
  - DPro
  - Squad beyond
- MCP-compatible schemas for the six core tools.
- P1 release-blocker fix: `get_evidence` accepts schema-required `id` payloads while preserving `target_id` as a backward-compatible alias.
- Executable evals:
  - `evals/self_refine_eval.py`
  - `evals/reflection_eval.py`
  - `evals/learning_loop_eval.py`
- Acceptance hardening tests for E2E flows, evidence traceability, Learning Loop regressions, schema/CLI alignment, and optional adapter boundaries.

Known post-MVP limitations:

- MCP runtime server is not implemented yet.
- Real external integrations are not implemented yet.
- Gemini real API production verification is post-MVP.
- Image understanding is post-MVP.
- Video transcription is post-MVP.
- Long-term memory pruning is post-MVP.
- Advanced legal/compliance checker is post-MVP.
