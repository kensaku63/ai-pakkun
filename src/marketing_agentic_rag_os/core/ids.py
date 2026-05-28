"""Stable ID generation utilities."""

from __future__ import annotations

from marketing_agentic_rag_os.core.hashes import content_hash
from marketing_agentic_rag_os.core.json_utils import dumps_json


def stable_id(prefix: str, *parts: object) -> str:
    """Create a deterministic ID from structured parts."""

    payload = dumps_json(list(parts))
    return f"{prefix}_{content_hash(payload)[:20]}"
