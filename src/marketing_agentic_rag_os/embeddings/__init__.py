"""Embedding provider adapters."""

from marketing_agentic_rag_os.embeddings.base import EmbeddingProvider
from marketing_agentic_rag_os.embeddings.fake import FakeEmbeddingProvider
from marketing_agentic_rag_os.embeddings.gemini import GeminiEmbeddingProvider

__all__ = ["EmbeddingProvider", "FakeEmbeddingProvider", "GeminiEmbeddingProvider"]
