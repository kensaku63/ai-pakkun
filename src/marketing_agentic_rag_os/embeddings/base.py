"""Embedding provider interface."""

from __future__ import annotations

from abc import ABC, abstractmethod


class EmbeddingProvider(ABC):
    """Interface shared by fake and real embedding providers."""

    provider_name: str
    model_name: str
    dimension: int
    schema_version: str

    @abstractmethod
    def embed_text(self, text: str) -> list[float]:
        """Embed one text string."""

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed multiple text strings."""

        return [self.embed_text(text) for text in texts]
