"""Deterministic embedding provider for local tests."""

from __future__ import annotations

import hashlib
import math

from marketing_agentic_rag_os.embeddings.base import EmbeddingProvider


class FakeEmbeddingProvider(EmbeddingProvider):
    provider_name = "fake"
    model_name = "fake-deterministic"
    schema_version = "1"

    def __init__(self, dimension: int = 16) -> None:
        if dimension <= 0:
            raise ValueError("Fake embedding dimension must be greater than zero")
        self.dimension = dimension

    def embed_text(self, text: str) -> list[float]:
        values: list[float] = []
        counter = 0
        while len(values) < self.dimension:
            digest = hashlib.sha256(f"{counter}:{text}".encode("utf-8")).digest()
            for byte in digest:
                values.append((byte / 127.5) - 1.0)
                if len(values) == self.dimension:
                    break
            counter += 1

        norm = math.sqrt(sum(value * value for value in values))
        if norm == 0:
            return values
        return [value / norm for value in values]
