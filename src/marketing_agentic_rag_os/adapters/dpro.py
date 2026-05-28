"""Optional DPro adapter boundary."""

from __future__ import annotations

from typing import Any

from marketing_agentic_rag_os.adapters.base import OptionalAdapter


class DProAdapter(OptionalAdapter):
    name = "dpro"
    capabilities = ("fetch_creative_reports", "fetch_market_signals")
    credential_env_vars = ("DPRO_API_KEY",)

    def fetch_creative_reports(self, project_id: str, limit: int = 100) -> dict[str, Any]:
        if not self.status().configured:
            return self._skipped("fetch_creative_reports")
        return self._mocked("fetch_creative_reports", project_id=project_id, limit=limit, reports=[])

    def fetch_market_signals(self, product_id: str, limit: int = 100) -> dict[str, Any]:
        if not self.status().configured:
            return self._skipped("fetch_market_signals")
        return self._mocked("fetch_market_signals", product_id=product_id, limit=limit, signals=[])
