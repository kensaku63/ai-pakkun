"""Optional Notion adapter boundary."""

from __future__ import annotations

from typing import Any

from marketing_agentic_rag_os.adapters.base import OptionalAdapter


class NotionAdapter(OptionalAdapter):
    name = "notion"
    capabilities = ("sync_curated_insights", "sync_brief_summary")
    credential_env_vars = ("NOTION_TOKEN",)

    def sync_curated_insights(self, insights: list[dict[str, Any]]) -> dict[str, Any]:
        if not self.status().configured:
            return self._skipped("sync_curated_insights")
        return self._mocked("sync_curated_insights", synced_count=len(insights))

    def sync_brief_summary(self, brief: dict[str, Any]) -> dict[str, Any]:
        if not self.status().configured:
            return self._skipped("sync_brief_summary")
        return self._mocked("sync_brief_summary", synced_count=1, brief_keys=sorted(brief))
