"""Tool wrapper for marketing brief generation."""

from __future__ import annotations

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.brief import MarketingBriefRequest, MarketingBriefResponse
from marketing_agentic_rag_os.rag.brief import get_marketing_brief as _get_marketing_brief


def get_marketing_brief(
    *,
    project_id: str,
    product_id: str,
    output_type: str = "lp",
    target_audience: str | None = None,
    auto_create_insights: bool = True,
    run_id: str | None = None,
    product_slug: str | None = None,
    input_manifest: str | None = None,
    export_dir: str | None = None,
    config: RuntimeConfig | None = None,
) -> MarketingBriefResponse:
    return _get_marketing_brief(
        MarketingBriefRequest(
            project_id=project_id,
            product_id=product_id,
            output_type=output_type,
            target_audience=target_audience,
            auto_create_insights=auto_create_insights,
            run_id=run_id,
            product_slug=product_slug,
            input_manifest=input_manifest,
            export_dir=export_dir,
        ),
        config=config,
    )
