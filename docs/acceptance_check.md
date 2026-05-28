# Production Core v0 Acceptance Check

Status: passed after Milestone 11 verification and final hardening sprint.

| Criterion | Evidence |
| --- | --- |
| `uv sync` works | Final verification command passed. |
| Package imports successfully | `tests/test_import.py`; full pytest passed. |
| Local fixture ingestion works | `tests/test_ingest.py`; final CLI smoke. |
| Duplicate ingestion is idempotent | `tests/test_ingest.py`. |
| `search_rag` returns useful evidence-backed results | `tests/test_search.py`; `tests/test_acceptance_e2e.py`; final CLI smoke. |
| `get_evidence` returns source evidence | `tests/test_evidence.py`; `tests/test_acceptance_e2e.py`; final CLI smoke. |
| `create_insights` creates evidence-backed insights | `tests/test_insights.py`; `tests/test_acceptance_e2e.py`; final CLI smoke. |
| `get_marketing_brief` returns a structured brief | `tests/test_brief.py`; `tests/test_acceptance_e2e.py`; final CLI smoke. |
| `identify_missing_info` returns missing data/evidence/weak hypotheses | `tests/test_missing_info.py`; final CLI smoke. |
| Product Analysis RAG works with fixtures | `tests/test_workflows.py`. |
| LP / Article LP Analysis RAG works with fixtures | `tests/test_workflows.py`. |
| Demand-STP workflow works with fixtures | `tests/test_workflows.py`. |
| Hypotheses are saved with status | `tests/test_learning_loop.py`. |
| Self-Refine stores draft, evaluation, critique, refine, and final | `tests/test_learning_loop.py`; `evals/self_refine_eval.py`. |
| Creative outcomes connect to hypotheses | `tests/test_learning_loop.py`; `tests/test_acceptance_e2e.py`. |
| Creative outcomes can create reflections | `tests/test_learning_loop.py`; `tests/test_acceptance_e2e.py`; `evals/reflection_eval.py`. |
| Reflections can create learning insights | `tests/test_learning_loop.py`; `tests/test_acceptance_e2e.py`; `evals/reflection_eval.py`. |
| Learning insights are searchable | `tests/test_learning_loop.py`; `evals/reflection_eval.py`. |
| `get_marketing_brief` uses winning/losing learnings and avoidance rules | `tests/test_brief.py`; `tests/test_learning_loop.py`; `tests/test_acceptance_e2e.py`. |
| Rejected/weakened hypotheses are not reused uncritically | `tests/test_brief.py`; `tests/test_learning_loop.py`; `tests/test_acceptance_e2e.py`. |
| Raw logs are saved but excluded from default search | `tests/test_search.py`; `tests/test_learning_loop.py`; `tests/test_acceptance_e2e.py`. |
| Evidence traceability is maintained | `tests/test_evidence.py`; `tests/test_brief.py`; `tests/test_learning_loop.py`; `tests/test_acceptance_e2e.py`. |
| README has setup and usage | `README.md`. |
| `docs/distribution_run_log.md` has final verification status | Updated in Milestone 11. |
| External integrations are optional | `tests/test_adapters.py`; `tests/test_acceptance_e2e.py`; `docs/adapters.md`. |
| Tests run without real embedding API key | Default fake embedding provider; full pytest passed. |

## MCP Runtime Addendum

Status: passed for local stdio runtime.

| Criterion | Evidence |
| --- | --- |
| Local MCP runtime exposes exactly six core tools | `tests/test_mcp_runtime.py`; `tools/list` uses `SIX_TOOL_NAMES`. |
| MCP runtime supports initialize, initialized notification, ping, tools/list, and tools/call | `tests/test_mcp_runtime.py`. |
| MCP tools use existing schemas and wrappers | `tests/test_mcp_runtime.py`; `docs/mcp_schemas.md`. |
| MCP tools/call validates required fields, unknown fields, JSON types, array item types, and numeric minimums before dispatch | `tests/test_mcp_runtime.py`. |
| Tool call results include text content and structured content | `tests/test_mcp_runtime.py`. |
| Protocol errors and tool execution errors are separated | `tests/test_mcp_runtime.py`. |
| stdout is newline-delimited MCP JSON only | `tests/test_mcp_runtime.py` subprocess smoke. |
| No external credentials are required for tests | `tests/test_mcp_runtime.py`; `tests/conftest.py` explicitly enables the local fake embedding provider. Production/default real RAG still requires `GEMINI_API_KEY`. |

## Safety Contract Addendum

Status: passed for DPro safety, learning provenance, Article LP gate behavior, and public-contract separation.

| Criterion | Evidence |
| --- | --- |
| DPro `cost` and `cost_difference` are exposure proxies only, not sales, CV, outcome, or No.1 proof | `tests/test_market_scoring.py`; `docs/mcp_schemas.md`; `README.md`. |
| Saved DPro MCP JSON uses `ingest_kind="dpro_mcp_json"` so market creative score, risk gates, and source-shape audit metadata are attached | `tests/test_market_scoring.py`; `tests/test_mcp_runtime.py`. |
| Legacy `domain="market"` DPro-like sources are marked as unscored market observations and cannot seed Demand/N1/strategy fields | `tests/test_market_scoring.py`; `tests/test_decision_engine.py`; `tests/test_brief.py`; `tests/test_workflows.py`. |
| Risk blocked, zero-signal, semantic mismatch, and unscored DPro-like chunks are excluded from Decision Engine evidence coverage, aggregate vectors, and N1/Demand seed paths | `tests/test_market_scoring.py`; `tests/test_decision_engine.py`. |
| `high_exposure_fit_creatives` contains only copy-usable market creatives and keeps the exposure-proxy policy visible | `tests/test_market_scoring.py`; `tests/test_brief.py`. |
| Winning/losing learning requires owned outcome validation through an explicit owner flag or experiment metric; unverified and external-market-only records are not reused as strong learnings | `tests/test_learning_loop.py`; `tests/test_brief.py`; `tests/test_search.py`; `tests/test_evidence.py`. |
| Learning provenance is visible through search, evidence, brief, Decision Engine, and CLI audit surfaces | `tests/test_learning_loop.py`; `tests/test_search.py`; `tests/test_evidence.py`; `tests/test_brief.py`. |
| Article LP high-severity QA gate blocks return `decision_engine.status="blocked_by_qa_gates"` and do not generate Decision Engine export artifacts | `tests/test_brief.py`; `tests/test_mcp_runtime.py`. |
| Article LP production artifacts are deferred while blocked, and QA checks that require final HTML remain pending until implementation artifacts exist | `tests/test_brief.py`. |
| MCP `tools/list` remains exactly the six public core tools; CLI-only operational commands are documented outside the MCP public contract | `tests/test_mcp_runtime.py`; `tests/test_tool_schemas.py`; `tests/test_docs_current_state.py`. |
