"""Optional external adapter boundaries."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Mapping


TRUE_VALUES = {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class AdapterStatus:
    name: str
    enabled: bool
    mode: str
    configured: bool
    capabilities: list[str]
    reason: str


@dataclass(frozen=True)
class OptionalAdapterConfig:
    name: str
    enabled: bool = False
    mode: str = "disabled"
    credentials: dict[str, str] = field(default_factory=dict)


class OptionalAdapter:
    """Base class for disabled-by-default local MVP adapters."""

    name = "adapter"
    capabilities: tuple[str, ...] = ()
    credential_env_vars: tuple[str, ...] = ()

    def __init__(self, config: OptionalAdapterConfig | None = None) -> None:
        self.config = config or OptionalAdapterConfig(name=self.name)

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "OptionalAdapter":
        values = os.environ if env is None else env
        prefix = cls.name.upper().replace(" ", "_").replace("-", "_")
        enabled = values.get(f"MARAG_ENABLE_{prefix}", "").lower() in TRUE_VALUES
        mock_mode = values.get(f"MARAG_{prefix}_MOCK", "").lower() in TRUE_VALUES
        credentials = {
            key: values[key]
            for key in cls.credential_env_vars
            if key in values and values[key]
        }
        if not enabled:
            mode = "disabled"
        elif mock_mode:
            mode = "mock"
        elif all(key in credentials for key in cls.credential_env_vars):
            mode = "configured"
        else:
            mode = "missing_credentials"
        return cls(OptionalAdapterConfig(name=cls.name, enabled=enabled, mode=mode, credentials=credentials))

    def status(self) -> AdapterStatus:
        configured = self.config.enabled and self.config.mode in {"mock", "configured"}
        reason = "adapter disabled for local-first mode"
        if self.config.mode == "mock":
            reason = "mock adapter enabled"
        elif self.config.mode == "configured":
            reason = "adapter credentials are configured"
        elif self.config.mode == "missing_credentials":
            reason = "adapter enabled but required credentials are missing"
        return AdapterStatus(
            name=self.name,
            enabled=self.config.enabled,
            mode=self.config.mode,
            configured=configured,
            capabilities=list(self.capabilities),
            reason=reason,
        )

    def _skipped(self, operation: str) -> dict[str, Any]:
        status = self.status()
        result_status = "error" if status.mode == "missing_credentials" else "skipped"
        return {
            "adapter": self.name,
            "operation": operation,
            "status": result_status,
            "enabled": status.enabled,
            "mode": status.mode,
            "reason": status.reason,
            "error": status.reason if result_status == "error" else None,
        }

    def _mocked(self, operation: str, **payload: Any) -> dict[str, Any]:
        return {
            "adapter": self.name,
            "operation": operation,
            "status": "mocked",
            "enabled": True,
            "mode": self.config.mode,
            **payload,
        }
