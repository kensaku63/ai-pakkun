# Optional Adapter Boundaries

Production Core v0 is local-first. Notion, Supabase, DPro, and Squad beyond are optional adapter boundaries only.

They are disabled by default and are not required for:

- `uv sync`
- tests
- fixture ingestion
- search
- evidence retrieval
- insight creation
- marketing brief generation
- missing-info detection
- Learning Loop evals

## Available Adapters

- `NotionAdapter`: mock boundary for curated insight and brief-summary sync. It must not sync every chunk by default.
- `SupabaseAdapter`: mock boundary for record upsert/fetch.
- `DProAdapter`: mock boundary for creative reports and market signals.
- `SquadBeyondAdapter`: mock boundary for HTML export and page summary fetch.

## Enablement

Adapters use environment flags and stay disabled unless explicitly enabled:

```bash
MARAG_ENABLE_NOTION=1
MARAG_NOTION_MOCK=1

MARAG_ENABLE_SUPABASE=1
MARAG_SUPABASE_MOCK=1

MARAG_ENABLE_DPRO=1
MARAG_DPRO_MOCK=1

MARAG_ENABLE_SQUAD_BEYOND=1
MARAG_SQUAD_BEYOND_MOCK=1
```

Credential-backed modes are only boundaries in v0. The implementation does not import Notion, Supabase, DPro, or Squad beyond SDKs.

## Local-First Contract

- Default constructors and `from_env({})` return disabled adapters.
- `from_env()` reads process environment flags; `from_env({})` is the explicit empty-env local test path.
- Disabled adapter operations return a skipped result instead of making network calls.
- Enabled adapters with missing credentials return an explicit `status: "error"` result with a missing-credentials reason.
- Mock-enabled adapter operations return deterministic mocked results.
- External credentials are never needed for tests.
