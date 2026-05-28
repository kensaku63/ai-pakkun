#!/usr/bin/env python3
"""Validate and normalize a short_ad_brief.json file.

The script intentionally does not call DPro, MARAG, or generation APIs. It only
checks whether the brief is complete enough for the short-ad workflow.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml


URL_RE = re.compile(r"^https?://")


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def default_for(key: str, templates: dict[str, Any]) -> Any:
    defaults = templates.get("defaults", {})
    if key in defaults:
        return defaults[key]
    if key == "forbidden_claims":
        return templates.get("forbidden_claims_default", [])
    if key == "brand_policy":
        return {
            "logo_usage": "key_sections_only",
            "tone": "native_short_ad",
            "audio_rights": "original_or_licensed_only",
        }
    if key == "owner_confirmed_slots":
        return []
    return None


def is_empty(value: Any) -> bool:
    return value in (None, "", [], {})


def validate_slot(key: str, spec: dict[str, Any], value: Any, templates: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    slot_type = spec.get("type")
    if slot_type == "list" and value == [] and spec.get("min_items", 0) == 0:
        return []
    if is_empty(value):
        return ["missing"]

    if slot_type == "string":
        if not isinstance(value, str):
            errors.append("not_string")
        else:
            if len(value) < spec.get("min_len", 0):
                errors.append(f"length_lt_{spec['min_len']}")
            if "max_len" in spec and len(value) > spec["max_len"]:
                errors.append(f"length_gt_{spec['max_len']}")
    elif slot_type == "url":
        if not isinstance(value, str) or not URL_RE.match(value):
            errors.append("not_http_url")
    elif slot_type == "int":
        if not isinstance(value, int) or isinstance(value, bool):
            errors.append("not_int")
        elif "range" in spec:
            lo, hi = spec["range"]
            if value < lo or value > hi:
                errors.append(f"out_of_range_{lo}_{hi}")
    elif slot_type == "enum":
        enum_ref = spec.get("enum_ref")
        valid = set(templates.get(enum_ref, {}).keys())
        if value not in valid:
            errors.append(f"not_in_enum:{sorted(valid)}")
    elif slot_type == "list":
        if not isinstance(value, list):
            errors.append("not_list")
        else:
            if len(value) < spec.get("min_items", 0):
                errors.append(f"items_lt_{spec['min_items']}")
            enum_ref = spec.get("enum_ref")
            if enum_ref:
                valid = set(templates.get(enum_ref, {}).keys())
                invalid = [item for item in value if item not in valid]
                if invalid:
                    errors.append(f"invalid_items:{invalid}")
    elif slot_type == "structured":
        if not isinstance(value, dict):
            errors.append("not_object")
        else:
            for sub_key in spec.get("sub_keys", []):
                if sub_key not in value or is_empty(value[sub_key]):
                    errors.append(f"missing_sub_key:{sub_key}")
    return errors


def normalize_brief(brief: dict[str, Any], templates: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    normalized = dict(brief)
    filled: list[str] = []
    defaulted: list[str] = []
    missing: list[str] = []
    validation_errors: dict[str, list[str]] = {}
    acquisition_plan: list[dict[str, Any]] = []

    for spec in templates.get("required_slots", []):
        key = spec["key"]
        value = normalized.get(key)
        if is_empty(value):
            default_value = default_for(key, templates)
            if default_value is not None:
                normalized[key] = default_value
                value = default_value
                defaulted.append(key)

        errors = validate_slot(key, spec, value, templates)
        if errors == ["missing"]:
            missing.append(key)
            acquisition_plan.append({"slot": key, "acquire": spec.get("acquire", ["ask"])})
        elif errors:
            validation_errors[key] = errors
        else:
            filled.append(key)

    if "project_slug" not in normalized:
        normalized["project_slug"] = slugify(str(normalized.get("project_id") or templates["defaults"]["project_slug_fallback"]))
    if "cta_label" not in normalized:
        normalized["cta_label"] = "詳しく見る"

    status = {
        "schema_version": templates.get("schema_version"),
        "filled": sorted(filled),
        "defaulted": sorted(defaulted),
        "missing": missing,
        "validation_errors": validation_errors,
        "acquisition_plan": acquisition_plan,
        "ready": not missing and not validation_errors,
        "normalized_brief": normalized,
    }
    return normalized, status


def slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-").lower()
    return slug[:64] or "short-ad"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--brief", required=True, type=Path)
    parser.add_argument("--templates", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--normalized-out", type=Path)
    parser.add_argument("--strict", action="store_true")
    args = parser.parse_args(argv)

    templates = load_yaml(args.templates)
    brief = load_json(args.brief)
    normalized, status = normalize_brief(brief, templates)

    text = json.dumps(status, ensure_ascii=False, indent=2)
    print(text)
    if args.out:
        write_json(args.out, status)
    if args.normalized_out:
        write_json(args.normalized_out, normalized)

    if args.strict and not status["ready"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
