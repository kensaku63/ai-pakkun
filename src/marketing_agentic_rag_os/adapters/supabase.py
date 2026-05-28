"""Optional Supabase adapter boundary."""

from __future__ import annotations

from typing import Any

from marketing_agentic_rag_os.adapters.base import OptionalAdapter


class SupabaseAdapter(OptionalAdapter):
    name = "supabase"
    capabilities = ("upsert_records", "fetch_records")
    credential_env_vars = ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY")

    def upsert_records(self, table: str, records: list[dict[str, Any]]) -> dict[str, Any]:
        if not self.status().configured:
            return self._skipped("upsert_records")
        return self._mocked("upsert_records", table=table, upserted_count=len(records))

    def fetch_records(self, table: str, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.status().configured:
            return self._skipped("fetch_records")
        return self._mocked("fetch_records", table=table, filters=filters or {}, records=[])
