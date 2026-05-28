"""Optional Squad beyond adapter boundary."""

from __future__ import annotations

from typing import Any

from marketing_agentic_rag_os.adapters.base import OptionalAdapter


class SquadBeyondAdapter(OptionalAdapter):
    name = "squad_beyond"
    capabilities = ("export_html", "fetch_page_summary")
    credential_env_vars = ("SQUAD_BEYOND_API_KEY",)

    def export_html(self, project_id: str, html: str, metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.status().configured:
            return self._skipped("export_html")
        return self._mocked("export_html", project_id=project_id, byte_count=len(html.encode()), metadata=metadata or {})

    def fetch_page_summary(self, page_id: str) -> dict[str, Any]:
        if not self.status().configured:
            return self._skipped("fetch_page_summary")
        return self._mocked("fetch_page_summary", page_id=page_id, summary={})
