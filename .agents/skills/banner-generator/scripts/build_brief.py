#!/usr/bin/env python3
"""build_brief.py — 必須スロット契約のチェッカー

partial brief JSON を templates.yaml の required_slots と照合し、
欠落と acquisition_plan を JSON で出す。--strict なら missing>0 で exit 1。

Usage:
  python build_brief.py --brief partial.json --templates templates.yaml [--strict] [--out brief_status.json]
"""

import argparse
import json
import re
import sys
from pathlib import Path

import yaml


URL_RE = re.compile(r"^https?://")


def load_yaml(path: Path):
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_json(path: Path):
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def validate_slot(key: str, spec: dict, value, templates: dict) -> list[str]:
    """単一スロットを spec に照らして検証。エラーメッセージのリストを返す（空ならOK）。"""
    errors = []
    t = spec.get("type")

    # presence
    if value in (None, "", [], {}):
        # default が宣言されていれば missing 扱いしない（呼び出し側で default 充填）
        if "default" in spec:
            return []
        return [f"missing"]

    # type-level
    if t == "string":
        if not isinstance(value, str):
            errors.append("not a string")
        else:
            if "min_len" in spec and len(value) < spec["min_len"]:
                errors.append(f"length<{spec['min_len']}")
            if "max_len" in spec and len(value) > spec["max_len"]:
                errors.append(f"length>{spec['max_len']}")
            if "pattern" in spec and not re.search(spec["pattern"], value):
                errors.append(f"pattern mismatch ({spec['pattern']})")

    elif t == "url":
        if not isinstance(value, str) or not URL_RE.match(value):
            errors.append("not an http(s) URL")

    elif t == "enum":
        ref = spec.get("enum_ref")
        valid = list(templates.get(ref, {}).keys()) if ref else []
        if value not in valid:
            errors.append(f"not in enum {valid}")

    elif t == "structured":
        if not isinstance(value, dict):
            errors.append("not a dict")
        else:
            for sk in spec.get("sub_keys", []):
                if not value.get(sk):
                    errors.append(f"sub_key '{sk}' empty")

    elif t == "list":
        if not isinstance(value, list):
            errors.append("not a list")
        else:
            if "min_items" in spec and len(value) < spec["min_items"]:
                errors.append(f"items<{spec['min_items']}")
            if "item_max_len" in spec:
                for i, item in enumerate(value):
                    if isinstance(item, str) and len(item) > spec["item_max_len"]:
                        errors.append(f"item[{i}] length>{spec['item_max_len']}")

    elif t == "int":
        if not isinstance(value, int) or isinstance(value, bool):
            errors.append("not an int")
        elif "range" in spec:
            lo, hi = spec["range"]
            if not (lo <= value <= hi):
                errors.append(f"out of range [{lo},{hi}]")

    return errors


def fallback_benefit_key_visual(value) -> str:
    """旧 key_visual_direction から benefit_key_visual を互換生成する。"""
    if isinstance(value, dict):
        parts = [
            value.get("after"),
            value.get("emotional_core"),
            value.get("change_metaphor"),
            value.get("before"),
        ]
        text = " / ".join(str(part).strip() for part in parts if str(part or "").strip())
    else:
        text = str(value or "").strip()
    return text[:40]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", required=True, type=Path)
    ap.add_argument("--templates", required=True, type=Path)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    templates = load_yaml(args.templates)
    brief = load_json(args.brief) if args.brief.exists() else {}

    required = templates.get("required_slots", [])
    rag_routing = templates.get("rag_routing", {})

    warnings = []
    if not brief.get("benefit_key_visual") and brief.get("key_visual_direction"):
        fallback = fallback_benefit_key_visual(brief.get("key_visual_direction"))
        if fallback:
            brief["benefit_key_visual"] = fallback
            warnings.append(
                "benefit_key_visual was filled from legacy key_visual_direction; "
                "use benefit_key_visual in new briefs"
            )

    filled, missing, validation_errors, plan = {}, [], {}, []

    # compose_prompts.py が機械算出する slot（build_brief 段階では missing 判定から除外）
    auto_derived_in_compose = {"hook_assignments"}

    for spec in required:
        key = spec["key"]
        value = brief.get(key)

        # default 充填
        if value in (None, "", [], {}) and "default" in spec:
            value = spec["default"]
            brief[key] = value

        # 後段 script で機械算出されるスロットはスキップ（compose_prompts.py が埋める）
        if key in auto_derived_in_compose:
            filled[key] = "<auto: compose_prompts.py>"
            continue

        errs = validate_slot(key, spec, value, templates)
        if errs == ["missing"] or any(e == "missing" for e in errs):
            missing.append(key)
        elif errs:
            validation_errors[key] = errs
        else:
            filled[key] = value

        if key in missing:
            acquire = spec.get("acquire", ["ask"])
            plan.append({"slot": key, "acquire_strategy": acquire})

    status = {
        "brief_path": str(args.brief),
        "templates_path": str(args.templates),
        "filled_count": len(filled),
        "missing_count": len(missing),
        "validation_error_count": len(validation_errors),
        "filled": list(filled.keys()),
        "missing": missing,
        "validation_errors": validation_errors,
        "warnings": warnings,
        "acquisition_plan": plan,
        "ready_to_compose": (len(missing) == 0 and len(validation_errors) == 0),
    }

    out_text = json.dumps(status, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(out_text, encoding="utf-8")
    print(out_text)

    if args.strict and not status["ready_to_compose"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
