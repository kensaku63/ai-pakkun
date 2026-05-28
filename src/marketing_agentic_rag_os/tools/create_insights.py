"""Tool wrapper for insight creation."""

from __future__ import annotations

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.insights import CreateInsightsRequest, CreateInsightsResponse
from marketing_agentic_rag_os.rag.insights import create_insights as _create_insights


def create_insights(
    *,
    project_id: str,
    product_id: str,
    insight_type: str | None = None,
    query: str | None = None,
    domain: str | None = None,
    chunk_ids: list[str] | None = None,
    source_ids: list[str] | None = None,
    max_insights: int = 10,
    config: RuntimeConfig | None = None,
) -> CreateInsightsResponse:
    return _create_insights(
        CreateInsightsRequest(
            project_id=project_id,
            product_id=product_id,
            insight_type=insight_type,
            query=query,
            domain=domain,
            chunk_ids=chunk_ids,
            source_ids=source_ids,
            max_insights=max_insights,
        ),
        config=config,
    )
