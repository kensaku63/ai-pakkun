"""Gemini generation model policy.

Gemini Embedding 2 remains the canonical RAG embedding model. This module only
guards generation, OCR, vision, translation, and review model choices.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence


GEMINI_MODEL_ROLES: dict[str, str] = {
    "script_standard": "gemini-3.5-flash",
    "script_final_review": "gemini-3.1-pro-preview",
    "review_provisional": "gemini-3-flash-preview",
    "ocr_vision": "gemini-3.5-flash",
    "translation": "gemini-3.5-flash",
}

ROLE_MODEL_ENV: dict[str, tuple[str, ...]] = {
    "script_standard": ("GEMINI_SCRIPT_MODEL",),
    "script_final_review": ("GEMINI_FINAL_REVIEW_MODEL", "GEMINI_SCRIPT_FINAL_REVIEW_MODEL"),
    "review_provisional": ("GEMINI_PROVISIONAL_REVIEW_MODEL", "GEMINI_REVIEW_PROVISIONAL_MODEL"),
    "ocr_vision": ("GEMINI_OCR_MODEL", "GEMINI_VISION_AUDIT_MODEL"),
    "translation": ("GEMINI_TRANSLATION_MODEL",),
}

ROLE_MODELS_ENV: dict[str, tuple[str, ...]] = {
    "script_standard": ("GEMINI_SCRIPT_MODELS",),
    "script_final_review": ("GEMINI_FINAL_REVIEW_MODELS", "GEMINI_SCRIPT_FINAL_REVIEW_MODELS"),
    "review_provisional": ("GEMINI_PROVISIONAL_REVIEW_MODELS", "GEMINI_REVIEW_PROVISIONAL_MODELS"),
    "ocr_vision": ("GEMINI_OCR_MODELS", "GEMINI_VISION_MODELS"),
    "translation": ("GEMINI_TRANSLATION_MODELS",),
}

EMBEDDING_MODEL_EXCEPTIONS = {"gemini-embedding-2"}
_BLOCKED_MODEL_RE = re.compile(r"gemini[-_]2[._-]5|gemini\s+2[.]5|2[.]5[-_](?:pro|flash)", re.IGNORECASE)


def blocked_generation_family_label() -> str:
    return "Gemini " + "2.5"


def _blocked_error(model: str, *, source: str) -> ValueError:
    return ValueError(
        f"{blocked_generation_family_label()} generation models are not allowed "
        f"for active Marketing Agentic RAG OS work. source={source} model={model}"
    )


def validate_gemini_generation_model(model: str | None, *, source: str = "model") -> str:
    value = str(model or "").strip()
    if not value:
        raise ValueError(f"Gemini model is empty. source={source}")
    if value in EMBEDDING_MODEL_EXCEPTIONS:
        return value
    if _BLOCKED_MODEL_RE.search(value):
        raise _blocked_error(value, source=source)
    return value


def validate_gemini_generation_models(models: Sequence[str], *, source: str = "models") -> list[str]:
    return [validate_gemini_generation_model(model, source=source) for model in models if str(model or "").strip()]


def gemini_model_for_role(
    role: str,
    *,
    env: Mapping[str, str] | None = None,
    env_names: Sequence[str] | None = None,
    default: str | None = None,
) -> str:
    values = os.environ if env is None else env
    names = tuple(env_names) if env_names is not None else ROLE_MODEL_ENV.get(role, ())
    model = next((values[name].strip() for name in names if values.get(name, "").strip()), None)
    selected = model or default or GEMINI_MODEL_ROLES[role]
    return validate_gemini_generation_model(selected, source="|".join(names) or role)


def gemini_model_candidates(
    role: str,
    *,
    env: Mapping[str, str] | None = None,
    env_names: Sequence[str] | None = None,
    default: Sequence[str] | None = None,
) -> list[str]:
    values = os.environ if env is None else env
    names = tuple(env_names) if env_names is not None else ROLE_MODELS_ENV.get(role, ())
    raw = next((values[name] for name in names if values.get(name, "").strip()), "")
    if raw:
        candidates = [item.strip() for item in raw.split(",") if item.strip()]
    else:
        candidates = list(default) if default is not None else [GEMINI_MODEL_ROLES[role]]
    return validate_gemini_generation_models(candidates, source="|".join(names) or role)


def gemini_generation_model_env_violations(env: Mapping[str, str]) -> dict[str, str]:
    violations: dict[str, str] = {}
    for key, value in env.items():
        upper = key.upper()
        if "GEMINI" not in upper or "MODEL" not in upper or upper.endswith("API_KEY"):
            continue
        try:
            validate_gemini_generation_model(value, source=key)
        except ValueError:
            violations[key] = value
    return violations
