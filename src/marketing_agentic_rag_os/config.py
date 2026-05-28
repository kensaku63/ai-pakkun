"""Runtime configuration and embedding runtime policy."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


CANONICAL_EMBEDDING_PROVIDER = "gemini"
CANONICAL_EMBEDDING_MODEL = "gemini-embedding-2"
CANONICAL_EMBEDDING_DIM = 3072
CANONICAL_EMBEDDING_SCHEMA_VERSION = "1"
CANONICAL_EMBEDDING_SPACE_ID = "gemini__gemini_embedding_2__3072__v1"
DEV_RUNTIME_PROFILES = {"test", "dev"}


@dataclass(frozen=True)
class RuntimeConfig:
    """Resolved local runtime paths."""

    data_dir: Path
    embedding_provider: str = "fake"
    embedding_model: str = "fake-deterministic"
    embedding_dim: int = 16
    embedding_schema_version: str = "1"
    runtime_profile: str = "test"
    gemini_api_key_present: bool = False
    allow_fake_embeddings: bool = True
    vector_space_strict: bool = False
    allow_legacy_vector_fallback: bool = True
    allow_keyword_fallback: bool = False

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "RuntimeConfig":
        values = env if env is not None else os.environ
        data_dir = Path(values.get("MARAG_DATA_DIR", ".marag")).expanduser()
        runtime_profile = values.get("MARAG_RUNTIME_PROFILE", "production").strip().lower() or "production"
        allow_fake_embeddings = _env_flag(values, "MARAG_ALLOW_FAKE_EMBEDDINGS") or runtime_profile in DEV_RUNTIME_PROFILES
        provider = values.get("MARAG_EMBEDDING_PROVIDER", "gemini").strip().lower() or "gemini"
        has_gemini_key = any(
            bool(value) and (name == "GEMINI_API_KEY" or name.startswith("GEMINI_API_KEY_"))
            for name, value in values.items()
        )
        if provider == "auto":
            provider = "gemini"

        default_model = CANONICAL_EMBEDDING_MODEL if provider == "gemini" else "fake-deterministic"
        default_dim = str(CANONICAL_EMBEDDING_DIM) if provider == "gemini" else "16"
        embedding_dim = int(values.get("MARAG_EMBEDDING_DIM", default_dim))
        strict_default = not allow_fake_embeddings
        vector_space_strict = _env_flag(values, "MARAG_VECTOR_SPACE_STRICT", default=strict_default)
        allow_legacy_vector_fallback = _env_flag(values, "MARAG_ALLOW_LEGACY_VECTOR_FALLBACK")
        allow_keyword_fallback = _env_flag(values, "MARAG_ALLOW_KEYWORD_FALLBACK")
        return cls(
            data_dir=data_dir,
            embedding_provider=provider,
            embedding_model=values.get("MARAG_EMBEDDING_MODEL", default_model),
            embedding_dim=embedding_dim,
            embedding_schema_version=values.get("MARAG_EMBEDDING_SCHEMA_VERSION", CANONICAL_EMBEDDING_SCHEMA_VERSION),
            runtime_profile=runtime_profile,
            gemini_api_key_present=has_gemini_key,
            allow_fake_embeddings=allow_fake_embeddings,
            vector_space_strict=vector_space_strict,
            allow_legacy_vector_fallback=allow_legacy_vector_fallback,
            allow_keyword_fallback=allow_keyword_fallback,
        )

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def db_dir(self) -> Path:
        return self.data_dir / "db"

    @property
    def metadata_db_path(self) -> Path:
        return self.db_dir / "metadata.sqlite"

    @property
    def lancedb_dir(self) -> Path:
        return self.db_dir / "lancedb"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    def ensure_runtime_dirs(self) -> None:
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.db_dir.mkdir(parents=True, exist_ok=True)
        self.lancedb_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    @property
    def embedding_space(self) -> dict[str, str | int]:
        return {
            "provider": self.embedding_provider,
            "model": self.embedding_model,
            "dim": self.embedding_dim,
            "schema_version": self.embedding_schema_version,
        }

    @property
    def canonical_embedding_space(self) -> dict[str, str | int]:
        return canonical_embedding_space()

    @property
    def canonical_embedding_space_id(self) -> str:
        return CANONICAL_EMBEDDING_SPACE_ID

    @property
    def is_canonical_embedding_space(self) -> bool:
        return self.embedding_space == self.canonical_embedding_space


def canonical_embedding_space() -> dict[str, str | int]:
    return {
        "provider": CANONICAL_EMBEDDING_PROVIDER,
        "model": CANONICAL_EMBEDDING_MODEL,
        "dim": CANONICAL_EMBEDDING_DIM,
        "schema_version": CANONICAL_EMBEDDING_SCHEMA_VERSION,
    }


def embedding_runtime_status(config: RuntimeConfig) -> dict[str, object]:
    blocking_reasons = _embedding_policy_blocking_reasons(config, require_api_key=True)
    ok = not blocking_reasons
    recommended_action = ""
    if not ok:
        recommended_action = (
            "set GEMINI_API_KEY for production real RAG, or explicitly set MARAG_EMBEDDING_PROVIDER=fake "
            "with MARAG_RUNTIME_PROFILE=test/dev or MARAG_ALLOW_FAKE_EMBEDDINGS=1 for local fake embeddings"
        )
    return {
        "ok": ok,
        "runtime_profile": config.runtime_profile,
        "provider": config.embedding_provider,
        "model": config.embedding_model,
        "dim": config.embedding_dim,
        "schema_version": config.embedding_schema_version,
        "gemini_api_key_present": config.gemini_api_key_present,
        "fake_embeddings_allowed": config.allow_fake_embeddings,
        "legacy_vector_fallback_allowed": config.allow_legacy_vector_fallback,
        "keyword_fallback_allowed": config.allow_keyword_fallback,
        "vector_strict_mode": config.vector_space_strict,
        "canonical_embedding_space_id": config.canonical_embedding_space_id,
        "recommended_action": recommended_action,
        "blocking_reasons": blocking_reasons,
    }


def validate_embedding_runtime(config: RuntimeConfig, *, operation: str, require_api_key: bool = True) -> None:
    reasons = _embedding_policy_blocking_reasons(config, require_api_key=require_api_key)
    if reasons:
        reason = "; ".join(reasons)
        raise RuntimeError(
            f"Embedding runtime preflight failed before {operation}: {reason}. "
            "Set GEMINI_API_KEY for production real RAG, or explicitly set MARAG_EMBEDDING_PROVIDER=fake "
            "with MARAG_RUNTIME_PROFILE=test/dev or MARAG_ALLOW_FAKE_EMBEDDINGS=1 for local fake embeddings."
        )


def _embedding_policy_blocking_reasons(config: RuntimeConfig, *, require_api_key: bool) -> list[str]:
    reasons: list[str] = []
    if config.embedding_provider == "fake" and not config.allow_fake_embeddings:
        reasons.append("fake embeddings are not allowed in production/default runtime")
    if config.vector_space_strict and config.embedding_provider == "fake":
        reasons.append("strict vector space requires Gemini canonical embeddings")
    if config.vector_space_strict and not config.is_canonical_embedding_space:
        reasons.append(
            "embedding space is not canonical "
            f"({config.embedding_provider}/{config.embedding_model}/dim={config.embedding_dim}/schema={config.embedding_schema_version}); "
            f"expected {CANONICAL_EMBEDDING_PROVIDER}/{CANONICAL_EMBEDDING_MODEL}/dim={CANONICAL_EMBEDDING_DIM}/schema={CANONICAL_EMBEDDING_SCHEMA_VERSION}"
        )
    if require_api_key and config.embedding_provider == "gemini" and not config.gemini_api_key_present:
        reasons.append("GEMINI_API_KEY is required for Gemini embedding runtime")
    if config.embedding_provider not in {"fake", "gemini"}:
        reasons.append(f"unsupported embedding provider: {config.embedding_provider}")
    return reasons


def _env_flag(values: Mapping[str, str], name: str, *, default: bool = False) -> bool:
    raw = values.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}
