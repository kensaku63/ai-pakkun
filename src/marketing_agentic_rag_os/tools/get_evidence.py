"""Tool wrapper for evidence retrieval."""

from __future__ import annotations

from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.evidence import get_evidence as _get_evidence


def get_evidence(
    *,
    id: str | None = None,
    target_id: str | None = None,
    config: RuntimeConfig | None = None,
) -> dict[str, Any]:
    if id and target_id and id != target_id:
        raise ValueError("id and target_id must match when both are provided")

    resolved_id = id or target_id
    if not resolved_id:
        raise ValueError("id is required")

    return _get_evidence(resolved_id, config=config)
