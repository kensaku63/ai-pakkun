#!/usr/bin/env python3
"""notion-bulk-insert emit script: records JSON → Notion pages配列JSON

ピボット契約3に従い、DB毎の変換規則は presets.yaml に宣言。
コードに if 分岐は最小化。

使い方:
  python3 emit_pages.py \\
    --records <path/to/records.json> \\
    --preset <preset_name> \\
    --presets <path/to/presets.yaml> \\
    [--offset N] [--limit N] [--out PATH]

stdout: 進捗情報（stderr）+ JSON配列（stdout）
"""
import argparse
import json
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("ERROR: PyYAML not installed (pip install PyYAML)", file=sys.stderr)
    sys.exit(1)


def trunc(s, n):
    if s is None:
        return ""
    return str(s)[:n]


def to_property_value(value, col_spec):
    """presets.yaml の type に従って値を変換"""
    t = col_spec.get("type", "text")

    if value is None:
        return None if col_spec.get("optional") else ""

    if t == "text":
        s = str(value)
        max_chars = col_spec.get("max_chars")
        return s[:max_chars] if max_chars else s

    if t == "select":
        return str(value) if value else ""

    if t == "multi_select_json":
        # value は list 想定。JSON 文字列に変換
        if isinstance(value, list):
            return json.dumps(value, ensure_ascii=False)
        if isinstance(value, str):
            return value  # 既にJSON文字列ならそのまま
        return json.dumps([], ensure_ascii=False)

    if t == "number":
        try:
            return float(value)
        except (TypeError, ValueError):
            return 0.0

    if t == "url":
        return str(value) if value else None

    return str(value)


def emit_pages(records, preset, offset=0, limit=50):
    """records[offset:offset+limit] を Notion pages 配列に変換"""
    keys_map = preset["record_keys_to_property"]
    sliced = records[offset:offset + limit]
    pages = []

    for r in sliced:
        props = {}
        for col_name, col_spec in keys_map.items():
            val = r.get(col_name)
            converted = to_property_value(val, col_spec)
            if converted is None and col_spec.get("optional"):
                continue  # optional な None はキー自体を出さない
            props[col_name] = converted
        pages.append({"properties": props})

    return pages


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--records", required=True, help="入力 records JSON のパス")
    ap.add_argument("--preset", required=True, help="presets.yaml 内のプリセット名")
    ap.add_argument("--presets", required=True, help="presets.yaml のパス")
    ap.add_argument("--offset", type=int, default=0, help="既存投入済件数（スキップ件数）")
    ap.add_argument("--limit", type=int, default=None, help="1バッチサイズ（デフォルト presets.batch_size_default）")
    ap.add_argument("--out", help="出力先JSON（省略時は stdout）")
    args = ap.parse_args()

    records = json.load(open(args.records, encoding="utf-8"))
    presets = yaml.safe_load(open(args.presets, encoding="utf-8"))
    preset = presets["presets"][args.preset]

    limit = args.limit or presets.get("batch_size_default", 50)

    print(f"=== notion-bulk-insert emit ===", file=sys.stderr)
    print(f"  preset       : {args.preset}", file=sys.stderr)
    print(f"  data_source  : {preset['data_source_id']}", file=sys.stderr)
    print(f"  total records: {len(records)}", file=sys.stderr)
    print(f"  offset       : {args.offset}", file=sys.stderr)
    print(f"  limit        : {limit}", file=sys.stderr)

    pages = emit_pages(records, preset, args.offset, limit)
    print(f"  emitted      : {len(pages)} pages", file=sys.stderr)

    payload = json.dumps(pages, ensure_ascii=False, separators=(",", ":"))

    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
        print(f"  → {args.out}", file=sys.stderr)
    else:
        print(payload)


if __name__ == "__main__":
    main()
