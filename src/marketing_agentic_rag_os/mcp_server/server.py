"""Minimal stdio JSON-RPC runtime exposing the six local tools."""

from __future__ import annotations

import json
import os
import sys
from collections.abc import Callable
from typing import Any, TextIO

from marketing_agentic_rag_os import __version__
from marketing_agentic_rag_os.core.json_utils import dumps_json, loads_json
from marketing_agentic_rag_os.tools.create_insights import create_insights
from marketing_agentic_rag_os.tools.get_evidence import get_evidence
from marketing_agentic_rag_os.tools.get_marketing_brief import get_marketing_brief
from marketing_agentic_rag_os.tools.identify_missing_info import identify_missing_info
from marketing_agentic_rag_os.tools.ingest_sources import ingest_sources
from marketing_agentic_rag_os.tools.schemas import SIX_TOOL_NAMES, get_tool_schemas
from marketing_agentic_rag_os.tools.search_rag import search_rag


JSONRPC_VERSION = "2.0"
PROTOCOL_VERSION = "2025-06-18"
SERVER_NAME = "marketing-agentic-rag-os"

ToolCallable = Callable[..., Any]

TOOL_DISPATCH: dict[str, ToolCallable] = {
    "ingest_sources": ingest_sources,
    "search_rag": search_rag,
    "get_evidence": get_evidence,
    "create_insights": create_insights,
    "get_marketing_brief": get_marketing_brief,
    "identify_missing_info": identify_missing_info,
}


def main() -> int:
    """Run the stdio server until stdin closes."""

    run_server(sys.stdin, sys.stdout)
    return 0


def run_server(reader: TextIO, writer: TextIO) -> None:
    """Read newline-delimited JSON-RPC requests and write responses."""

    for line in reader:
        response = handle_line(line)
        if response is None:
            continue
        writer.write(dumps_json(response) + "\n")
        writer.flush()


def handle_line(line: str) -> dict[str, Any] | None:
    """Parse and handle a single JSON-RPC line."""

    try:
        request = json.loads(line)
    except json.JSONDecodeError as exc:
        return _jsonrpc_error(None, -32700, "Parse error", str(exc))

    if not isinstance(request, dict):
        return _jsonrpc_error(None, -32600, "Invalid Request", "request must be a JSON object")
    return handle_request(request)


def handle_request(request: dict[str, Any]) -> dict[str, Any] | None:
    request_id = request.get("id")
    method = request.get("method")
    params = request.get("params", {})
    if params is None:
        params = {}
    is_notification = "id" not in request

    if method == "notifications/initialized":
        return None

    if not isinstance(method, str) or not method:
        if is_notification:
            return None
        return _jsonrpc_error(request_id, -32600, "Invalid Request", "method is required")
    if not isinstance(params, dict):
        if is_notification:
            return None
        return _jsonrpc_error(request_id, -32602, "Invalid params", "params must be an object")

    try:
        if method == "initialize":
            result = _initialize(params)
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = _tools_list()
        elif method == "tools/call":
            result = _tools_call(params)
        else:
            if is_notification:
                return None
            return _jsonrpc_error(request_id, -32601, "Method not found", f"unknown method: {method}")
    except InvalidToolRequest as exc:
        if is_notification:
            return None
        return _jsonrpc_error(request_id, -32602, "Invalid params", str(exc))
    except Exception as exc:
        if is_notification:
            return None
        return _jsonrpc_error(request_id, -32603, "Internal error", _sanitize_error(str(exc)))

    if is_notification:
        return None
    return {"jsonrpc": JSONRPC_VERSION, "id": request_id, "result": result}


def _initialize(params: dict[str, Any]) -> dict[str, Any]:
    requested_version = params.get("protocolVersion")
    protocol_version = requested_version if isinstance(requested_version, str) and requested_version else PROTOCOL_VERSION
    return {
        "protocolVersion": protocol_version,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": {
            "name": SERVER_NAME,
            "version": __version__,
        },
    }


def _tools_list() -> dict[str, Any]:
    schemas = get_tool_schemas()
    tools = []
    for name in SIX_TOOL_NAMES:
        schema = schemas[name]
        tools.append(
            {
                "name": name,
                "description": schema["description"],
                "inputSchema": schema["input_schema"],
                "outputSchema": schema["output_schema"],
            }
        )
    return {"tools": tools}


def _tools_call(params: dict[str, Any]) -> dict[str, Any]:
    name = params.get("name")
    arguments = params.get("arguments", {})
    if arguments is None:
        arguments = {}
    if not isinstance(name, str) or not name:
        raise InvalidToolRequest("tool name is required")
    if not isinstance(arguments, dict):
        raise InvalidToolRequest("tool arguments must be an object")

    tool = TOOL_DISPATCH.get(name)
    if tool is None:
        raise InvalidToolRequest(f"unknown tool: {name}")

    _validate_tool_arguments(name, arguments)

    try:
        raw_result = tool(**arguments)
    except InvalidToolRequest:
        raise
    except Exception as exc:
        return _tool_execution_error(name, exc)

    result = _json_safe(raw_result)
    text = dumps_json(result)
    return {
        "content": [{"type": "text", "text": text}],
        "structuredContent": result,
        "isError": False,
    }


def _validate_tool_arguments(name: str, arguments: dict[str, Any]) -> None:
    schema = get_tool_schemas()[name]["input_schema"]
    properties = schema.get("properties", {})

    for field in schema.get("required", []):
        if field not in arguments or arguments[field] is None:
            raise InvalidToolRequest(f"{name} missing required argument: {field}")

    if schema.get("additionalProperties") is False:
        unknown_fields = sorted(set(arguments) - set(properties))
        if unknown_fields:
            raise InvalidToolRequest(f"{name} unknown argument: {unknown_fields[0]}")

    for field, value in arguments.items():
        field_schema = properties.get(field)
        if field_schema is None:
            continue
        _validate_json_schema_value(name, field, value, field_schema)


def _validate_json_schema_value(name: str, path: str, value: Any, schema: dict[str, Any]) -> None:
    expected_type = schema.get("type")
    if expected_type is not None and not _matches_json_type(value, expected_type):
        raise InvalidToolRequest(f"{name} argument {path} must be {_json_type_label(expected_type)}")

    if value is None:
        return

    minimum = schema.get("minimum")
    if minimum is not None and isinstance(value, (int, float)) and not isinstance(value, bool) and value < minimum:
        raise InvalidToolRequest(f"{name} argument {path} must be >= {minimum}")

    items_schema = schema.get("items")
    if isinstance(value, list) and isinstance(items_schema, dict):
        for index, item in enumerate(value):
            _validate_json_schema_value(name, f"{path}[{index}]", item, items_schema)


def _matches_json_type(value: Any, expected_type: str | list[str]) -> bool:
    expected_types = [expected_type] if isinstance(expected_type, str) else expected_type
    return any(_matches_single_json_type(value, candidate) for candidate in expected_types)


def _matches_single_json_type(value: Any, expected_type: str) -> bool:
    if expected_type == "null":
        return value is None
    if expected_type == "string":
        return isinstance(value, str)
    if expected_type == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected_type == "boolean":
        return isinstance(value, bool)
    if expected_type == "array":
        return isinstance(value, list)
    if expected_type == "object":
        return isinstance(value, dict)
    return True


def _json_type_label(expected_type: str | list[str]) -> str:
    if isinstance(expected_type, str):
        return expected_type
    return " or ".join(expected_type)


def _tool_execution_error(name: str, exc: Exception) -> dict[str, Any]:
    message = _sanitize_error(str(exc))
    result = {
        "ok": False,
        "tool_name": name,
        "error": {
            "code": _error_code(exc),
            "message": message,
        },
    }
    return {
        "content": [{"type": "text", "text": dumps_json(result)}],
        "structuredContent": result,
        "isError": True,
    }


def _jsonrpc_error(request_id: Any, code: int, message: str, detail: str | None = None) -> dict[str, Any]:
    error: dict[str, Any] = {"code": code, "message": message}
    if detail:
        error["data"] = {"detail": _sanitize_error(detail)}
    return {"jsonrpc": JSONRPC_VERSION, "id": request_id, "error": error}


def _json_safe(value: Any) -> Any:
    return loads_json(dumps_json(value))


def _error_code(exc: Exception) -> str:
    if isinstance(exc, (TypeError, ValueError, FileNotFoundError)):
        return "validation_error"
    return "tool_execution_error"


def _sanitize_error(message: str) -> str:
    sanitized = message
    for key, value in os.environ.items():
        key_upper = key.upper()
        if not value:
            continue
        if any(marker in key_upper for marker in ("KEY", "TOKEN", "SECRET", "PASSWORD", "AUTHORIZATION")):
            sanitized = sanitized.replace(value, "[redacted]")
    return sanitized


class InvalidToolRequest(ValueError):
    """Raised when a tools/call request has protocol-level invalid params."""


if __name__ == "__main__":
    raise SystemExit(main())
