"""Hash helpers for stable local storage."""

from __future__ import annotations

import hashlib
from pathlib import Path


def content_hash(value: str | bytes) -> str:
    """Return a sha256 content hash for text or bytes."""

    if isinstance(value, str):
        payload = value.encode("utf-8")
    else:
        payload = value
    return hashlib.sha256(payload).hexdigest()


def file_content_hash(path: Path) -> str:
    return content_hash(path.read_bytes())
