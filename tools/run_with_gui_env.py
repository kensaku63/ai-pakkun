#!/usr/bin/env python3
"""Run a command with local GUI-session production environment loaded.

This intentionally parses dotenv files without shell evaluation.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from marketing_agentic_rag_os.gemini_model_policy import (  # noqa: E402
    blocked_generation_family_label,
    gemini_generation_model_env_violations,
)

DOTENV_FILES = (ROOT / ".env", ROOT / ".env.local", ROOT / ".env.internal_chat.local")
GEMINI_FALLBACK_RE = re.compile(r"^GEMINI_API_KEY_\d+$")
ALLOWED_EXACT = {
    "OPENAI_API_KEY",
    "GEMINI_API_KEY",
    "ANTHROPIC_API_KEY",
    "DPRO_API_KEY",
    "FISH_AUDIO_API_KEY",
    "FISH_AUDIO_REFERENCE_ID",
    "META_ACCESS_TOKEN",
    "META_ADS_ACCESS_TOKEN",
    "META_AD_ACCOUNT_ID",
    "META_APP_ID",
    "META_APP_SECRET",
    "META_BUSINESS_ID",
    "META_PIXEL_ID",
    "X_API_BEARER_TOKEN",
    "X_BEARER_TOKEN",
    "TWITTER_BEARER_TOKEN",
    "CHATWORK_API_TOKEN",
    "CHATWORK_TOKEN",
    "SLACK_API_TOKEN",
    "SLACK_APP_ID",
    "SLACK_BOT_TOKEN",
    "SLACK_CLIENT_ID",
    "SLACK_CLIENT_SECRET",
    "SLACK_REDIRECT_URI",
    "SLACK_TEAM_ID",
    "SLACK_USER_TOKEN",
    "UV_CACHE_DIR",
    "IMAGE2_QUALITY_POLICY",
    "IMAGE2_HIGH_APPROVED",
    "IMAGE2_HIGH_REASON",
    "IMAGE2_QUALITY",
    "IMAGE2_DEFAULT_QUALITY",
}


def allowed_key(name: str) -> bool:
    return name in ALLOWED_EXACT or bool(GEMINI_FALLBACK_RE.match(name))


def parse_dotenv_line(line: str) -> tuple[str, str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    if stripped.startswith("export "):
        stripped = stripped[len("export ") :].lstrip()
    if "=" not in stripped:
        return None
    key, value = stripped.split("=", 1)
    key = key.strip()
    value = value.strip()
    if not key or not allowed_key(key):
        return None
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1]
    return key, value


def load_dotenv(env: dict[str, str]) -> None:
    for path in DOTENV_FILES:
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            parsed = parse_dotenv_line(line)
            if parsed is None:
                continue
            key, value = parsed
            env[key] = value


def _command_env_assignments(argv: list[str]) -> dict[str, str]:
    if not argv or Path(argv[0]).name != "env":
        return {}
    assignments: dict[str, str] = {}
    skip_next = False
    for arg in argv[1:]:
        if skip_next:
            skip_next = False
            continue
        if arg in {"-i", "--ignore-environment", "-0", "--null", "--"}:
            continue
        if arg in {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"}:
            skip_next = True
            continue
        if arg.startswith("-u") or arg.startswith("--unset=") or arg.startswith("-C") or arg.startswith("--chdir="):
            continue
        if "=" not in arg or arg.startswith("-"):
            break
        key, value = arg.split("=", 1)
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", key):
            break
        assignments[key] = value
    return assignments


def _image_quality_values(env: dict[str, str]) -> dict[str, str]:
    return {
        key: value.strip().lower()
        for key, value in env.items()
        if key == "IMAGE2_QUALITY" or key.endswith("_IMAGE_QUALITY")
    }


def enforce_image2_quality_policy(env: dict[str, str], argv: list[str]) -> int:
    """Image2 quality policy = auto-balanced; high and medium are agent-selected."""

    preview_env = dict(env)
    preview_env.update(_command_env_assignments(argv))
    quality_values = _image_quality_values(preview_env)
    allowed_values = {"low", "medium", "high", "auto"}
    invalid = {key: value for key, value in quality_values.items() if value and value not in allowed_values}
    if invalid:
        details = ",".join(f"{key}={value}" for key, value in sorted(invalid.items()))
        print(
            "BLOCKED_IMAGE2_UNKNOWN_QUALITY: Image2 quality policy = auto-balanced, "
            "but quality values must be one of low, medium, high, or auto. "
            f"invalid={details}",
            file=sys.stderr,
        )
        return 65

    env.setdefault("IMAGE2_QUALITY_POLICY", "balanced")
    env.setdefault("IMAGE2_DEFAULT_QUALITY", "medium")
    env.setdefault("IMAGE2_QUALITY", "medium")
    return 0


def enforce_gemini_generation_model_policy(env: dict[str, str], argv: list[str]) -> int:
    """Block deprecated Gemini generation model env values before execution."""

    preview_env = dict(env)
    preview_env.update(_command_env_assignments(argv))
    violations = gemini_generation_model_env_violations(preview_env)
    if not violations:
        return 0
    details = ",".join(f"{key}=<blocked_model>" for key in sorted(violations))
    print(
        "BLOCKED_GEMINI_GENERATION_MODEL: "
        f"{blocked_generation_family_label()} generation models are not allowed for active work. "
        "Use gemini-3.5-flash for standard script/OCR/vision work, gemini-3.1-pro-preview for final review, "
        f"or gemini-3-flash-preview for provisional review. invalid={details}",
        file=sys.stderr,
    )
    return 66


def main(argv: list[str]) -> int:
    if not argv:
        print("usage: tools/run_with_gui_env.zsh <command> [args...]", file=sys.stderr)
        return 64
    env = dict(os.environ)
    load_dotenv(env)
    env.setdefault("UV_CACHE_DIR", "/tmp/uv-cache")
    policy_status = enforce_image2_quality_policy(env, argv)
    if policy_status:
        return policy_status
    gemini_policy_status = enforce_gemini_generation_model_policy(env, argv)
    if gemini_policy_status:
        return gemini_policy_status
    os.chdir(ROOT)
    os.execvpe(argv[0], argv, env)
    return 127


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
