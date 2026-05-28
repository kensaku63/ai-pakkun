"""Gemini embedding provider with lazy optional imports."""

from __future__ import annotations

import json
import os
import time
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from marketing_agentic_rag_os.embeddings.base import EmbeddingProvider


class GeminiEmbeddingProvider(EmbeddingProvider):
    provider_name = "gemini"
    schema_version = "1"

    def __init__(
        self,
        model_name: str = "gemini-embedding-2",
        dimension: int = 3072,
        api_key: str | None = None,
    ) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self._api_key = api_key

    def embed_text(self, text: str) -> list[float]:
        api_keys = self._api_key_candidates()
        if not api_keys:
            raise RuntimeError("GEMINI_API_KEY is required to use GeminiEmbeddingProvider")

        genai = self._load_google_genai_optional()
        last_error: Exception | None = None
        for _name, api_key in api_keys:
            attempts = max(1, int(os.environ.get("GEMINI_EMBEDDING_RETRY_ATTEMPTS", "4")))
            sleep_seconds = max(1.0, float(os.environ.get("GEMINI_EMBEDDING_RETRY_INITIAL_SECONDS", "30")))
            for attempt in range(attempts):
                try:
                    if genai is None:
                        response = self._embed_with_rest(api_key, text)
                    else:
                        client = genai.Client(api_key=api_key)
                        response = client.models.embed_content(model=self.model_name, contents=text)
                    vector = self._extract_vector(response)
                    if len(vector) != self.dimension:
                        raise ValueError(
                            f"Gemini embedding dimension mismatch: expected {self.dimension}, got {len(vector)}"
                        )
                    throttle_seconds = float(os.environ.get("GEMINI_EMBEDDING_THROTTLE_SECONDS", "0") or "0")
                    if throttle_seconds > 0:
                        time.sleep(throttle_seconds)
                    return vector
                except Exception as exc:  # noqa: BLE001 - SDK/REST errors vary by version.
                    last_error = exc
                    if self._is_rate_limited(exc) and attempt < attempts - 1:
                        time.sleep(min(sleep_seconds * (2**attempt), 180.0))
                        continue
                    if not self._should_try_next_key(exc):
                        raise
                    break
        raise RuntimeError(f"All Gemini API key candidates failed: {last_error}") from last_error

    @staticmethod
    def _is_rate_limited(exc: Exception) -> bool:
        text = str(exc).lower()
        return "resource_exhausted" in text or "429" in text or "rate limit" in text

    def _api_key_candidates(self) -> list[tuple[str, str]]:
        if self._api_key:
            return [("explicit", self._api_key)]
        names = [
            name
            for name, value in os.environ.items()
            if value and (name == "GEMINI_API_KEY" or name.startswith("GEMINI_API_KEY_"))
        ]
        names = sorted(
            names,
            key=lambda name: 0
            if name == "GEMINI_API_KEY"
            else int(name.rsplit("_", 1)[-1])
            if name.rsplit("_", 1)[-1].isdigit()
            else 999,
        )
        return [(name, os.environ[name]) for name in names]

    @staticmethod
    def _should_try_next_key(exc: Exception) -> bool:
        text = str(exc).lower()
        return (
            "api_key_invalid" in text
            or "api key expired" in text
            or "api key not valid" in text
            or "quota" in text
            or "resource_exhausted" in text
            or "429" in text
        )

    @staticmethod
    def _load_google_genai_optional() -> Any | None:
        try:
            from google import genai  # type: ignore[import-not-found]
        except ImportError as exc:
            return None
        return genai

    def _embed_with_rest(self, api_key: str, text: str) -> dict[str, Any]:
        model_path = self.model_name if self.model_name.startswith("models/") else f"models/{self.model_name}"
        url = f"https://generativelanguage.googleapis.com/v1beta/{model_path}:embedContent?key={api_key}"
        payload: dict[str, Any] = {
            "model": model_path,
            "content": {"parts": [{"text": text}]},
            "outputDimensionality": self.dimension,
        }
        request = Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"Gemini embedding REST request failed: HTTP {exc.code} {body}") from exc

    @staticmethod
    def _extract_vector(response: Any) -> list[float]:
        if isinstance(response, dict):
            embedding = response.get("embedding") or {}
            values = embedding.get("values") or embedding.get("embedding")
            if values is not None:
                return [float(value) for value in values]

            embeddings = response.get("embeddings") or []
            if embeddings:
                values = embeddings[0].get("values") or embeddings[0].get("embedding")
                if values is not None:
                    return [float(value) for value in values]

        embeddings = getattr(response, "embeddings", None)
        if embeddings:
            first = embeddings[0]
            values = getattr(first, "values", None) or getattr(first, "embedding", None)
            if values is not None:
                return [float(value) for value in values]

        embedding = getattr(response, "embedding", None)
        values = getattr(embedding, "values", None) if embedding is not None else None
        if values is not None:
            return [float(value) for value in values]

        raise RuntimeError("Gemini embedding response did not include embedding values")
