"""API and MCP capability preflight gates for production LP/RAG work."""

from __future__ import annotations

import json
import os
import shlex
import sqlite3
import subprocess
import urllib.error
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping

import lancedb

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.timestamps import utc_now

RunCommand = Callable[..., subprocess.CompletedProcess[str]]

OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"
GEMINI_EMBEDDING_MODEL = "gemini-embedding-2"
GEMINI_EMBEDDING_DIM = 3072
DPRO_GENRE_TOOL = "search_genres_api_v1_genres_get"


@dataclass(frozen=True)
class PreflightOptions:
    target_output: str = "lp"
    project_id: str | None = None
    product_id: str | None = None
    run_dir: str | None = None
    output_dir: str | None = None
    require_openai: bool = False
    require_gemini: bool = False
    require_real_embedding: bool = False
    require_dpro_mcp: bool = False


@dataclass
class PreflightResult:
    blocking: bool
    exit_code: int
    report: dict[str, Any]
    output_dir: str
    written_files: list[str] = field(default_factory=list)


def run_preflight(
    options: PreflightOptions,
    *,
    env: Mapping[str, str] | None = None,
    run_command: RunCommand = subprocess.run,
) -> PreflightResult:
    values = dict(env or os.environ)
    base_config = RuntimeConfig.from_env(values)
    runtime_config = _runtime_config_for_options(base_config, options)
    output_dir = _resolve_output_dir(runtime_config, options)
    output_dir.mkdir(parents=True, exist_ok=True)

    openai = probe_openai(values, required=options.require_openai)
    gemini = probe_gemini(values, required=options.require_gemini)
    embedding = audit_embedding_runtime(runtime_config)
    real_embedding = _real_embedding_gate(runtime_config, embedding, required=options.require_real_embedding)
    dpro = probe_dpro_mcp(required=options.require_dpro_mcp, run_command=run_command)

    capability_checks = {
        "openai": openai,
        "gemini": gemini,
        "real_embedding": real_embedding,
        "dpro_mcp": dpro,
    }
    blocking_issues = [
        *_blocking_issues(capability_checks),
        *_artifact_blocking_issues(output_dir),
    ]
    blocking = bool(blocking_issues)

    report = {
        "generated_at": utc_now(),
        "target_output": options.target_output,
        "project_id": options.project_id,
        "product_id": options.product_id,
        "run_dir": str(runtime_config.data_dir),
        "output_dir": str(output_dir),
        "required": {
            "openai": options.require_openai,
            "gemini": options.require_gemini,
            "real_embedding": options.require_real_embedding,
            "dpro_mcp": options.require_dpro_mcp,
        },
        "blocking": blocking,
        "summary": {
            "status": "blocking" if blocking else "pass",
            "blocking_count": len(blocking_issues),
        },
        "capabilities": capability_checks,
        "embedding_audit": embedding,
        "blocking_issues": blocking_issues,
    }

    written = write_preflight_reports(output_dir, report, embedding, dpro)
    if _should_update_blocking_issues(output_dir):
        written.append(str(_write_json(output_dir / "blocking_issues.json", blocking_issues)))
        written.append(str(_write_text(output_dir / "production_rag_reaudit.md", _production_reaudit_markdown(report))))

    return PreflightResult(
        blocking=blocking,
        exit_code=2 if blocking else 0,
        report=report,
        output_dir=str(output_dir),
        written_files=written,
    )


def probe_openai(env: Mapping[str, str], *, required: bool) -> dict[str, Any]:
    source = _secret_source("OPENAI_API_KEY", env)
    model = env.get("MARAG_OPENAI_EMBEDDING_MODEL", OPENAI_EMBEDDING_MODEL)
    check = _base_check("openai", required, "not_required")
    check.update(
        {
            "key": source,
            "embedding_probe": {
                "model": model,
                "attempted": False,
                "dimension": None,
            },
        }
    )
    if not required:
        check["status"] = "not_required"
        return check
    if not source["present_in_process"]:
        return _block(check, "key_missing", "OPENAI_API_KEY is not loaded in this process.")

    payload = json.dumps({"model": model, "input": "marag preflight smoke test"}).encode("utf-8")
    request = urllib.request.Request(
        "https://api.openai.com/v1/embeddings",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {env.get('OPENAI_API_KEY', '')}",
            "Content-Type": "application/json",
        },
    )
    check["embedding_probe"]["attempted"] = True
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            parsed = json.loads(response.read().decode("utf-8"))
        vector = parsed.get("data", [{}])[0].get("embedding", [])
        check["status"] = "ok"
        check["embedding_probe"]["dimension"] = len(vector)
        return check
    except urllib.error.HTTPError as exc:
        return _block(check, _classify_http_error(exc), _safe_http_error_reason(exc))
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return _block(check, "network_error", _safe_error(str(exc)))


def probe_gemini(env: Mapping[str, str], *, required: bool) -> dict[str, Any]:
    source = _secret_source("GEMINI_API_KEY", env)
    model = env.get("MARAG_EMBEDDING_MODEL", GEMINI_EMBEDDING_MODEL)
    expected_dim = int(env.get("MARAG_EMBEDDING_DIM", str(GEMINI_EMBEDDING_DIM)))
    candidate_names = source.get("candidate_names", ["GEMINI_API_KEY"])
    check = _base_check("gemini", required, "not_required")
    check.update(
        {
            "key": source,
            "sdk": {"package": "google-genai", "import_ok": False},
            "embedding_probe": {
                "model": model,
                "attempted": False,
                "dimension": None,
                "expected_dimension": expected_dim,
                "attempted_keys": [],
            },
        }
    )
    if not required:
        return check
    if not source["present_in_process"]:
        return _block(check, "key_missing", "GEMINI_API_KEY is not loaded in this process.")

    try:
        from google import genai  # type: ignore[import-not-found]
    except ImportError:
        return _block(check, "sdk_missing", "google-genai is not installed, so Gemini Embedding 2 cannot run in this repo.")

    check["sdk"]["import_ok"] = True
    check["embedding_probe"]["attempted"] = True
    last_status = "invalid_key"
    last_reason = "No Gemini API key candidate succeeded."
    for key_name in candidate_names:
        try:
            client = genai.Client(api_key=env.get(key_name))
            response = client.models.embed_content(model=model, contents="marag preflight smoke test")
            vector = _extract_gemini_vector(response)
            check["embedding_probe"]["dimension"] = len(vector)
            check["embedding_probe"]["attempted_keys"].append({"name": key_name, "status": "ok"})
            check["key"]["selected_name"] = key_name
            if len(vector) != expected_dim:
                return _block(check, "dimension_mismatch", f"Expected Gemini embedding dim {expected_dim}, got {len(vector)}.")
            check["status"] = "ok"
            return check
        except Exception as exc:  # noqa: BLE001 - SDK error types vary by version.
            last_status = _classify_text_error(str(exc))
            last_reason = _safe_error(str(exc))
            check["embedding_probe"]["attempted_keys"].append({"name": key_name, "status": last_status})
            if last_status not in {"invalid_key", "quota_or_credit"}:
                break
    return _block(check, last_status, f"All Gemini API key candidates failed; last error: {last_reason}")


def probe_dpro_mcp(*, required: bool, run_command: RunCommand = subprocess.run) -> dict[str, Any]:
    check = _base_check("dpro_mcp", required, "not_required")
    check.update(
        {
            "dpro_mcp_status": "not_required",
            "codex_mcp_get": {"attempted": False, "ok": False, "transport": "", "enabled": False},
            "tool_discovery": {"attempted": False, "ok": False, "tool_names": []},
            "live_mcp_call_passed": False,
            "owner_action": "",
        }
    )
    if not required:
        return check

    check["codex_mcp_get"]["attempted"] = True
    try:
        mcp_get = run_command(["codex", "mcp", "get", "dpro"], check=False, capture_output=True, text=True, timeout=20)
    except Exception as exc:  # noqa: BLE001
        return _dpro_block(check, "unavailable_in_session", f"codex mcp get dpro failed: {_safe_error(str(exc))}")

    stdout = mcp_get.stdout or ""
    stderr = _safe_error(mcp_get.stderr or "")
    if mcp_get.returncode != 0:
        return _dpro_block(check, "unavailable_in_session", f"codex mcp get dpro returned {mcp_get.returncode}: {stderr}")

    parsed = _parse_codex_mcp_get(stdout)
    check["codex_mcp_get"].update(
        {
            "ok": True,
            "transport": parsed.get("transport", ""),
            "enabled": parsed.get("enabled") is True,
            "command": parsed.get("command", ""),
        }
    )
    if not parsed.get("enabled"):
        return _dpro_block(check, "unavailable_in_session", "DPro MCP is registered but not enabled.")
    if parsed.get("transport") != "stdio" or not parsed.get("command"):
        return _dpro_block(check, "unavailable_in_session", "DPro MCP is not available as a smoke-testable stdio server in this session.")

    smoke = _run_dpro_bridge_smoke(parsed, run_command)
    check["tool_discovery"].update(smoke["tool_discovery"])
    check["live_mcp_call_passed"] = smoke["live_mcp_call_passed"]
    if not smoke["ok"]:
        return _dpro_block(check, smoke["dpro_mcp_status"], smoke["reason"])

    check["status"] = "ok"
    check["dpro_mcp_status"] = "live_mcp_call_passed"
    return check


def audit_embedding_runtime(config: RuntimeConfig) -> dict[str, Any]:
    db_path = config.metadata_db_path
    lancedb_dir = config.lancedb_dir
    audit: dict[str, Any] = {
        "runtime_dir": str(config.data_dir),
        "expected": {
            "provider": config.embedding_provider,
            "model": config.embedding_model,
            "dim": config.embedding_dim,
        },
        "sqlite": {
            "metadata_db_path": str(db_path),
            "exists": db_path.exists(),
            "chunk_count": 0,
            "embedding_groups": [],
            "source_count": 0,
        },
        "lancedb": {
            "path": str(lancedb_dir),
            "exists": lancedb_dir.exists(),
            "tables": [],
            "vector_count": 0,
            "embedding_groups": [],
            "schema_dims": {},
        },
        "fake_embedding_detected": False,
        "mixed_embedding_detected": False,
        "dimension_mismatch_detected": False,
        "vector_table_mismatch_detected": False,
        "real_embedding_reingest_sources": [],
        "blocking_reasons": [],
    }
    source_records: dict[str, dict[str, Any]] = {}

    if db_path.exists():
        with sqlite3.connect(db_path) as conn:
            conn.row_factory = sqlite3.Row
            chunk_rows = conn.execute("SELECT payload_json FROM chunks").fetchall()
            source_rows = conn.execute("SELECT payload_json FROM sources").fetchall()
        chunks = [_loads_payload(row["payload_json"]) for row in chunk_rows]
        sources = [_loads_payload(row["payload_json"]) for row in source_rows]
        source_records = {source.get("source_id", ""): source for source in sources}
        groups = Counter((chunk.get("embedding_provider", ""), chunk.get("embedding_model", ""), chunk.get("embedding_dim")) for chunk in chunks)
        audit["sqlite"].update(
            {
                "chunk_count": len(chunks),
                "source_count": len(sources),
                "embedding_groups": _counter_to_groups(groups),
            }
        )
        audit["fake_embedding_detected"] = any(group[0] == "fake" or group[1] == "fake-deterministic" or group[2] == 16 for group in groups)
        audit["mixed_embedding_detected"] = len(groups) > 1
        audit["dimension_mismatch_detected"] = any(group[2] != config.embedding_dim for group in groups if group[2] is not None)
        if audit["fake_embedding_detected"] or audit["dimension_mismatch_detected"]:
            audit["real_embedding_reingest_sources"] = _sources_for_reingest(chunks, source_records)

    if lancedb_dir.exists():
        try:
            db = lancedb.connect(str(lancedb_dir))
            table_names = list(getattr(db.list_tables(), "tables", db.list_tables()))
            audit["lancedb"]["tables"] = table_names
            vector_groups: Counter[tuple[str, str, int]] = Counter()
            vector_count = 0
            schema_dims: dict[str, int | None] = {}
            for table_name in table_names:
                table = db.open_table(table_name)
                if "vector" in table.schema.names:
                    schema_dims[table_name] = table.schema.field("vector").type.list_size
                rows = table.to_arrow().to_pylist()
                vector_count += len(rows)
                for row in rows:
                    vector_groups[(row.get("embedding_provider", ""), row.get("embedding_model", ""), row.get("embedding_dim"))] += 1
            audit["lancedb"].update(
                {
                    "vector_count": vector_count,
                    "embedding_groups": _counter_to_groups(vector_groups),
                    "schema_dims": schema_dims,
                }
            )
            audit["vector_table_mismatch_detected"] = bool(
                audit["sqlite"]["chunk_count"] and vector_count and vector_count < audit["sqlite"]["chunk_count"]
            )
        except Exception as exc:  # noqa: BLE001
            audit["lancedb"]["error"] = _safe_error(str(exc))
            audit["vector_table_mismatch_detected"] = True

    if audit["fake_embedding_detected"]:
        audit["blocking_reasons"].append("fake embedding detected")
    if audit["mixed_embedding_detected"]:
        audit["blocking_reasons"].append("mixed embedding spaces detected")
    if audit["dimension_mismatch_detected"]:
        audit["blocking_reasons"].append("embedding dimension mismatch")
    if audit["vector_table_mismatch_detected"]:
        audit["blocking_reasons"].append("SQLite chunk/vector table mismatch")

    return audit


def write_preflight_reports(
    output_dir: Path,
    report: dict[str, Any],
    embedding: dict[str, Any],
    dpro: dict[str, Any],
) -> list[str]:
    written = [
        str(_write_json(output_dir / "api_capability_gate_report.json", report)),
        str(_write_text(output_dir / "api_capability_gate_report.md", _api_report_markdown(report))),
        str(_write_json(output_dir / "embedding_audit_report.json", embedding)),
        str(_write_text(output_dir / "embedding_audit_report.md", _embedding_audit_markdown(embedding))),
        str(_write_json(output_dir / "dpro_mcp_audit_report.json", dpro)),
        str(_write_text(output_dir / "owner_blocking_notice.md", _owner_notice_markdown(report))),
    ]
    return written


def _runtime_config_for_options(config: RuntimeConfig, options: PreflightOptions) -> RuntimeConfig:
    if not options.run_dir:
        return config
    return RuntimeConfig(
        data_dir=Path(options.run_dir).expanduser(),
        embedding_provider=config.embedding_provider,
        embedding_model=config.embedding_model,
        embedding_dim=config.embedding_dim,
        embedding_schema_version=config.embedding_schema_version,
    )


def _resolve_output_dir(config: RuntimeConfig, options: PreflightOptions) -> Path:
    if options.output_dir:
        return Path(options.output_dir).expanduser()
    if options.run_dir:
        return config.data_dir / "outputs"
    return config.data_dir / "preflight"


def _base_check(name: str, required: bool, status: str) -> dict[str, Any]:
    return {
        "name": name,
        "required": required,
        "status": status,
        "blocking": False,
        "reason": "",
    }


def _block(check: dict[str, Any], status: str, reason: str) -> dict[str, Any]:
    check["status"] = status
    check["blocking"] = bool(check.get("required"))
    check["reason"] = _safe_error(reason)
    return check


def _dpro_block(check: dict[str, Any], status: str, reason: str) -> dict[str, Any]:
    check["status"] = status
    check["dpro_mcp_status"] = status
    check["blocking"] = bool(check.get("required"))
    check["reason"] = _safe_dpro_reason(reason)
    check["owner_action"] = (
        "DPro MCPサーバー接続と、このCodex/ClaudeセッションでDPro MCP toolが露出しているかを確認してください。"
    )
    return check


def _secret_source(name: str, env: Mapping[str, str]) -> dict[str, Any]:
    candidate_names = _secret_candidate_names(name, env)
    present = bool(candidate_names)
    dotenv_paths = [Path(".env"), Path(".env.local")]
    dotenv_present = [str(path) for path in dotenv_paths if _dotenv_has_any_key(path, name)]
    source = "process_env" if present else ("dotenv_not_loaded" if dotenv_present else "absent")
    return {
        "name": name,
        "present_in_process": present,
        "dotenv_key_present": bool(dotenv_present),
        "source": source,
        "masked": "[present]" if present else "",
        "candidate_names": candidate_names or [name],
        "candidate_count": len(candidate_names),
    }


def _secret_candidate_names(name: str, env: Mapping[str, str]) -> list[str]:
    if name != "GEMINI_API_KEY":
        return [name] if env.get(name) else []
    names = [key for key, value in env.items() if value and (key == name or key.startswith(f"{name}_"))]
    return sorted(
        names,
        key=lambda key: 0
        if key == name
        else int(key.rsplit("_", 1)[-1])
        if key.rsplit("_", 1)[-1].isdigit()
        else 999,
    )


def _dotenv_has_any_key(path: Path, name: str) -> bool:
    if name != "GEMINI_API_KEY":
        return _dotenv_has_key(path, name)
    if not path.exists():
        return False
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            prefix = stripped.split("=", 1)[0].removeprefix("export ").strip()
            if prefix == name or prefix.startswith(f"{name}_"):
                return True
    except OSError:
        return False
    return False


def _dotenv_has_key(path: Path, name: str) -> bool:
    if not path.exists():
        return False
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped.startswith(f"{name}=") or stripped.startswith(f"export {name}="):
                return True
    except OSError:
        return False
    return False


def _classify_http_error(exc: urllib.error.HTTPError) -> str:
    body = _read_http_error(exc).lower()
    if exc.code in {401, 403}:
        return "invalid_key"
    if exc.code == 402 or "billing" in body:
        return "billing"
    if exc.code == 404 or "model" in body and "not" in body:
        return "model_unavailable"
    if exc.code == 429 or "quota" in body or "credit" in body or "insufficient" in body:
        return "quota_or_credit"
    return "network_error"


def _classify_text_error(text: str) -> str:
    lower = text.lower()
    if "api key" in lower or "unauth" in lower or "permission" in lower:
        return "invalid_key"
    if "quota" in lower or "credit" in lower or "resource_exhausted" in lower or "429" in lower:
        return "quota_or_credit"
    if "billing" in lower:
        return "billing"
    if "model" in lower and ("not found" in lower or "unavailable" in lower):
        return "model_unavailable"
    return "network_error"


def _safe_http_error_reason(exc: urllib.error.HTTPError) -> str:
    return f"HTTP {exc.code}: {_safe_error(_read_http_error(exc))}"


def _read_http_error(exc: urllib.error.HTTPError) -> str:
    try:
        return exc.read().decode("utf-8", errors="replace")[:800]
    except Exception:  # noqa: BLE001
        return str(exc)


def _extract_gemini_vector(response: Any) -> list[float]:
    embeddings = getattr(response, "embeddings", None)
    if embeddings:
        values = getattr(embeddings[0], "values", None) or getattr(embeddings[0], "embedding", None)
        if values is not None:
            return [float(value) for value in values]
    embedding = getattr(response, "embedding", None)
    values = getattr(embedding, "values", None) if embedding is not None else None
    if values is not None:
        return [float(value) for value in values]
    raise RuntimeError("Gemini embedding response did not include embedding values")


def _real_embedding_gate(config: RuntimeConfig, audit: dict[str, Any], *, required: bool) -> dict[str, Any]:
    check = _base_check("real_embedding", required, "not_required")
    check.update(
        {
            "expected_provider": "gemini",
            "expected_model": GEMINI_EMBEDDING_MODEL,
            "expected_dim": GEMINI_EMBEDDING_DIM,
            "runtime_provider": config.embedding_provider,
            "runtime_model": config.embedding_model,
            "runtime_dim": config.embedding_dim,
            "audit_blocking_reasons": audit["blocking_reasons"],
        }
    )
    if not required:
        return check
    if config.embedding_provider == "fake" or config.embedding_model == "fake-deterministic" or config.embedding_dim == 16 or audit["fake_embedding_detected"]:
        return _block(check, "fake_embedding", "RuntimeConfig or stored chunks are using fake embedding settings.")
    if config.embedding_provider != "gemini" or config.embedding_model != GEMINI_EMBEDDING_MODEL or config.embedding_dim != GEMINI_EMBEDDING_DIM:
        return _block(check, "embedding_config_mismatch", "RuntimeConfig does not match Gemini Embedding 2 production defaults.")
    if audit["blocking_reasons"]:
        return _block(check, "embedding_audit_failed", "; ".join(audit["blocking_reasons"]))
    check["status"] = "ok"
    return check


def _parse_codex_mcp_get(stdout: str) -> dict[str, Any]:
    parsed: dict[str, Any] = {"enabled": False, "transport": "", "command": "", "args": []}
    for line in stdout.splitlines():
        stripped = line.strip()
        if stripped.startswith("enabled:"):
            parsed["enabled"] = stripped.split(":", 1)[1].strip().lower() == "true"
        elif stripped.startswith("transport:"):
            parsed["transport"] = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("command:"):
            parsed["command"] = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("args:"):
            parsed["args"] = _parse_dpro_args(stripped.split(":", 1)[1].strip())
    return parsed


def _parse_dpro_args(args_text: str) -> list[str]:
    marker = "dpro_mcp_bridge.mjs"
    if marker not in args_text:
        return shlex.split(args_text)
    prefix, rest = args_text.split(marker, 1)
    bridge = f"{prefix}{marker}".strip()
    return [bridge, *shlex.split(rest.strip())]


def _run_dpro_bridge_smoke(parsed: dict[str, Any], run_command: RunCommand) -> dict[str, Any]:
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
        {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": DPRO_GENRE_TOOL, "arguments": {"limit": 1}},
        },
    ]
    payload = "\n".join(json.dumps(message) for message in messages) + "\n"
    command = [parsed["command"], *parsed.get("args", [])]
    try:
        result = run_command(command, input=payload, check=False, capture_output=True, text=True, timeout=30)
    except Exception as exc:  # noqa: BLE001
        return _dpro_smoke_result(False, "call_failed", f"DPro MCP bridge smoke test failed: {exc}")
    responses = _json_rpc_responses(result.stdout)
    tool_names = [
        tool.get("name", "")
        for tool in responses.get(2, {}).get("result", {}).get("tools", [])
        if isinstance(tool, dict)
    ]
    discovery_ok = DPRO_GENRE_TOOL in tool_names
    call_response = responses.get(3, {})
    call_ok = "result" in call_response and "error" not in call_response
    if result.returncode != 0:
        return _dpro_smoke_result(False, "call_failed", f"DPro MCP bridge exited {result.returncode}: {result.stderr}")
    if not discovery_ok:
        return {
            **_dpro_smoke_result(False, "unavailable_in_session", "DPro MCP tool discovery did not expose expected DPro tools."),
            "tool_discovery": {"attempted": True, "ok": False, "tool_names": tool_names},
        }
    if not call_ok:
        error_message = call_response.get("error", {}).get("message", "DPro MCP tool call failed.")
        return {
            **_dpro_smoke_result(False, "call_failed", error_message),
            "tool_discovery": {"attempted": True, "ok": True, "tool_names": tool_names},
        }
    return {
        "ok": True,
        "dpro_mcp_status": "live_mcp_call_passed",
        "reason": "",
        "tool_discovery": {"attempted": True, "ok": True, "tool_names": tool_names},
        "live_mcp_call_passed": True,
    }


def _dpro_smoke_result(ok: bool, status: str, reason: str) -> dict[str, Any]:
    return {
        "ok": ok,
        "dpro_mcp_status": status,
        "reason": _safe_dpro_reason(reason),
        "tool_discovery": {"attempted": True, "ok": False, "tool_names": []},
        "live_mcp_call_passed": False,
    }


def _json_rpc_responses(stdout: str) -> dict[int, dict[str, Any]]:
    responses: dict[int, dict[str, Any]] = {}
    for line in stdout.splitlines():
        try:
            parsed = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed.get("id"), int):
            responses[parsed["id"]] = parsed
    return responses


def _counter_to_groups(counter: Counter[tuple[Any, ...]]) -> list[dict[str, Any]]:
    return [
        {
            "embedding_provider": provider,
            "embedding_model": model,
            "embedding_dim": dim,
            "count": count,
        }
        for (provider, model, dim), count in sorted(counter.items(), key=lambda item: str(item[0]))
    ]


def _sources_for_reingest(chunks: list[dict[str, Any]], sources: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    affected = sorted({chunk.get("source_id", "") for chunk in chunks})
    output = []
    for source_id in affected:
        source = sources.get(source_id, {})
        output.append(
            {
                "source_id": source_id,
                "source_type": source.get("source_type", ""),
                "locator": source.get("locator", ""),
                "raw_path": source.get("raw_path", ""),
            }
        )
    return output


def _loads_payload(payload_json: str) -> dict[str, Any]:
    try:
        return json.loads(payload_json)
    except json.JSONDecodeError:
        return {}


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _read_text(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def _blocking_issues(checks: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    issues = []
    for name, check in checks.items():
        if check.get("blocking"):
            issues.append(
                {
                    "issue_id": f"preflight_{name}",
                    "severity": "blocking",
                    "capability": name,
                    "status": check.get("status", ""),
                    "reason": check.get("reason", ""),
                    "owner_action": _owner_action(name, check),
                }
            )
    return issues


def _artifact_blocking_issues(output_dir: Path) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    generated_manifest = _read_json(output_dir / "generated_asset_manifest.json")
    rag_gate = _read_json(output_dir / "rag_gate_report.json")
    qa_report = _read_text(output_dir / "qa-report.md").lower()

    rag_gate_text = json.dumps(rag_gate, ensure_ascii=False).lower()
    image2_status = str(generated_manifest.get("image2_status", "")).lower()
    if image2_status.startswith("deferred") or "openai_api_key missing" in rag_gate_text:
        issues.append(
            {
                "issue_id": "preflight_image2_generation",
                "severity": "blocking",
                "capability": "image2_generation",
                "status": "not_executed",
                "reason": "Image2 bitmap generation was not executed for this LP artifact.",
                "owner_action": "OPENAI_API_KEYの読み込み、課金/クレジット、画像生成model availabilityを確認してImage2生成を再実行してください。",
            }
        )

    if "gemini ocr was not run" in qa_report or "gemini_api_key is absent" in qa_report:
        issues.append(
            {
                "issue_id": "preflight_gemini_ocr",
                "severity": "blocking",
                "capability": "gemini_ocr",
                "status": "not_executed",
                "reason": "Gemini OCR was not executed for official/owned image assets.",
                "owner_action": "GEMINI_API_KEY、google-genai、課金/クレジットを確認して画像OCRを再実行してください。",
            }
        )

    return issues


def _owner_action(name: str, check: dict[str, Any]) -> str:
    if name == "dpro_mcp":
        return check.get("owner_action") or "DPro MCPサーバー接続とセッション内tool露出を確認してください。"
    if name == "openai":
        return "OPENAI_API_KEYの読み込み、課金/クレジット、対象model availabilityを確認してください。"
    if name == "gemini":
        return "GEMINI_API_KEY、google-genai、課金/クレジット、Gemini Embedding 2 availabilityを確認してください。"
    if name == "real_embedding":
        return "repo管理のcanonical Gemini embedding runtime policyで再投入し、GEMINI_API_KEYとベクトル空間の整合性を確認してください。"
    return "Capabilityを復旧してpreflightを再実行してください。"


def _should_update_blocking_issues(output_dir: Path) -> bool:
    return output_dir.name == "outputs" and (
        (output_dir / "rag_gate_report.json").exists()
        or (output_dir / "qa-report.md").exists()
        or (output_dir / "blocking_issues.json").exists()
    )


def _write_json(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def _write_text(path: Path, payload: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload, encoding="utf-8")
    return path


def _api_report_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# API Capability Gate Report",
        "",
        f"- Generated at: {report['generated_at']}",
        f"- Target output: {report['target_output']}",
        f"- Status: {'BLOCKING' if report['blocking'] else 'PASS'}",
        f"- Blocking count: {report['summary']['blocking_count']}",
        "",
        "## Capabilities",
    ]
    for name, check in report["capabilities"].items():
        lines.append(f"- {name}: {check.get('status')} (required={check.get('required')}, blocking={check.get('blocking')})")
        if check.get("reason"):
            lines.append(f"  - reason: {check['reason']}")
    lines.extend(["", "## Rule", "- Required failures stop LP/RAG production before RAG ingest, LP generation, or owner-facing completion."])
    return "\n".join(lines) + "\n"


def _embedding_audit_markdown(audit: dict[str, Any]) -> str:
    lines = [
        "# Embedding Audit Report",
        "",
        f"- Runtime dir: {audit['runtime_dir']}",
        f"- SQLite chunks: {audit['sqlite']['chunk_count']}",
        f"- LanceDB vectors: {audit['lancedb']['vector_count']}",
        f"- Blocking reasons: {', '.join(audit['blocking_reasons']) or 'none'}",
        "",
        "## SQLite Embedding Groups",
    ]
    for group in audit["sqlite"]["embedding_groups"]:
        lines.append(f"- {group['embedding_provider']}/{group['embedding_model']} dim={group['embedding_dim']}: {group['count']}")
    lines.extend(["", "## Reingest Sources", f"- Count: {len(audit['real_embedding_reingest_sources'])}"])
    return "\n".join(lines) + "\n"


def _owner_notice_markdown(report: dict[str, Any]) -> str:
    if not report["blocking"]:
        return "# Owner Blocking Notice\n\nPreflight passed. LP/RAG production may start.\n"
    lines = [
        "# Owner Blocking Notice",
        "",
        "Preflight failed. Do not start LP/RAG production until these blocking issues are resolved.",
        "",
    ]
    for issue in report["blocking_issues"]:
        lines.append(f"- {issue['capability']}: {issue['status']} - {issue['reason']}")
        lines.append(f"  - owner action: {issue['owner_action']}")
    return "\n".join(lines) + "\n"


def _production_reaudit_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Production RAG Reaudit",
        "",
        f"- Status: {'BLOCKING' if report['blocking'] else 'PASS'}",
        f"- Runtime dir: {report['run_dir']}",
        "",
        "## Quality Impact",
    ]
    for issue in report["blocking_issues"]:
        lines.append(f"- {issue['capability']}: {issue['reason']}")
    lines.extend(
        [
            "",
            "## Re-run After Recovery",
            "- Reconfigure real embeddings with Gemini Embedding 2 and reingest affected sources.",
            "- Re-run Image2 generation and Gemini OCR when those required capabilities pass preflight.",
            "- Re-run DPro MCP market collection only after DPro MCP live call passes.",
        ]
    )
    return "\n".join(lines) + "\n"


def _safe_error(message: str) -> str:
    output = message
    for key_name, secret in os.environ.items():
        if (
            key_name not in {"OPENAI_API_KEY", "DPRO_API_KEY", "GEMINI_API_KEY"}
            and not key_name.startswith("GEMINI_API_KEY_")
        ):
            continue
        if secret:
            output = output.replace(secret, "[redacted]")
    return output[:800]


def _safe_dpro_reason(message: str) -> str:
    sanitized = _safe_error(message)
    replacements = {
        "DPro API key not found": "DPro MCP bridge could not complete its live call",
        "API key missing": "DPro MCP live call could not be completed",
        "DPRO_API_KEY": "DPro MCP credential",
        "API key": "MCP credential",
    }
    for old, new in replacements.items():
        sanitized = sanitized.replace(old, new)
    return sanitized[:800]
