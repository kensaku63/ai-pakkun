"""Tool wrapper for missing-information detection."""

from __future__ import annotations

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.missing_info import MissingInfoRequest, MissingInfoResponse
from marketing_agentic_rag_os.rag.missing_info import identify_missing_info as _identify_missing_info


def identify_missing_info(
    *,
    project_id: str,
    product_id: str,
    target_output: str | None = None,
    domain: str | None = None,
    config: RuntimeConfig | None = None,
) -> MissingInfoResponse:
    return _identify_missing_info(
        MissingInfoRequest(
            project_id=project_id,
            product_id=product_id,
            target_output=target_output,
            domain=domain,
        ),
        config=config,
    )
