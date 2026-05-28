#!/usr/bin/env python3
"""dpro_full_scan.py — DPro 300+CR 取得の query plan emit + 結果集計。

phase=plan: 親 Claude が DPro MCP を順次叩く query plan JSON を出力
phase=aggregate: 親が保存した raw JSONL を集計して 売れ/不売/消化額別に分類

ピボット契約1（外部依存確認）：近傍 genre 選定は AskUserQuestion 必須。
ピボット契約3（YAML駆動）：filter 閾値は presets.yaml から読む。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml


def load_yaml(p: Path):
    return yaml.safe_load(p.read_text(encoding="utf-8"))


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def emit_plan(slug: str, presets: dict, skill1_summary: dict, out: Path) -> int:
    cfg = presets["dpro_scan"]
    n_target = cfg.get("preferred_n", 350)
    # Skill 1 軽スキャン由来の product_id を継承（直接競合）
    seed_product_ids = []
    for adv in skill1_summary.get("top_advertisers", [])[:5]:
        # advertiser → product 検索は親 Claude 側で
        pass
    seed_urls = [u["url"] for u in skill1_summary.get("top_transition_urls", [])[:5] if u.get("url")]

    plan = {
        "skill": "market-analysis-rag-builder",
        "stage": "dpro_full_scan_plan",
        "slug": slug,
        "n_target": n_target,
        "filters_yaml": cfg["filters"],
        "queries": [
            {
                "step": "ask_neighbor_genres",
                "tool": "AskUserQuestion",
                "purpose": "近傍genre/keyword選定の1分確認（契約1）",
                "options_hint": [
                    "Skill 1 dpro_lite_scan_keywords を踏襲",
                    "近傍genre拡張：『病院・クリニック』『医療サービス』『医療痩身』",
                    "新規追加keyword（例：睡眠時無呼吸／クリニック予約／医療レーザー）",
                ],
            },
            {
                "step": "search_genres",
                "tool": "mcp__<redacted_uuid>__search_genres_api_v1_genres_get",
                "params_template": {"genre_name": "<keyword>"},
                "purpose": "近傍 genre_id を確定",
            },
            {
                "step": "search_products_per_genre",
                "tool": "mcp__<redacted_uuid>__search_products_with_relevance_api_v1_products_get",
                "params_template": {"genre_id": "<from_step_above>", "limit": 50},
                "purpose": "各 genre の上位50商品取得 → product_id プール構築",
            },
            {
                "step": "get_items_by_product_id",
                "tool": "mcp__<redacted_uuid>__get_items_by_rds_api_v1_items_get",
                "params_template": {
                    "product_id": "<each>",
                    "sort": "cost_difference-desc",
                    "limit": 100,
                    "interval": 30,
                },
                "purpose": "各 product_id の売れ強度 top100 を取得（合計300+件目標）",
                "pagination": "next cursor で 100件×3 = 300件目標",
            },
        ],
        "save_to": f"source/{slug}/dpro_full_raw.jsonl",
        "save_format_per_line": {
            "item_id": "string",
            "product_id": "int",
            "advertiser_name": "string",
            "product_name": "string",
            "genre_id": "int",
            "genre_name": "string",
            "ad_sentence": "string",
            "ad_all_sentence": "string",
            "narration": "string",
            "cost": "string",
            "cost_difference": "string",
            "play_count": "string",
            "digg_count": "string",
            "transition_url": "string",
            "app_name": "string",
            "media_type": "string",
            "duration": "string",
        },
        "next": (
            "親 Claude:\n"
            "  1. AskUserQuestion で近傍genre/keyword確定\n"
            "  2. search_genres → search_products → get_items_by_rds の3段階で MCP 呼び出し\n"
            "  3. 結果を save_to に書き込み\n"
            "  4. dpro_full_scan.py --phase aggregate で集計"
        ),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[plan] n_target={n_target}, seed_urls={len(seed_urls)}")
    print(f"  → {out}")
    return 0


def aggregate(slug: str, presets: dict, raw_path: Path, out: Path) -> int:
    if not raw_path.exists():
        print(f"[ASSERT FAIL] raw not found: {raw_path}", file=sys.stderr)
        return 2
    items = []
    for line in raw_path.open("r", encoding="utf-8"):
        line = line.strip()
        if line:
            items.append(json.loads(line))

    n_min = presets["dpro_scan"]["min_n_items"]
    degraded = []
    if len(items) < n_min:
        degraded.append(f"under_min_n_items:{len(items)}<{n_min}")

    # 売れる/不売/消化額の3軸でフィルタ
    f = presets["dpro_scan"]["filters"]
    def to_int(v):
        try:
            return int(str(v).replace(",", ""))
        except (ValueError, TypeError):
            return 0

    selling = [i for i in items if to_int(i.get("play_count")) >= f["selling"]["min_play_count"]
               and to_int(i.get("digg_count")) >= f["selling"]["min_digg_count"]
               and to_int(i.get("cost")) >= f["selling"]["min_cost"]]
    not_selling = [i for i in items if to_int(i.get("play_count")) <= f["not_selling"]["max_play_count"]
                   and to_int(i.get("cost")) <= f["not_selling"]["max_cost"]]
    high_spend = [i for i in items if to_int(i.get("cost")) >= f["high_spend"]["min_cost"]]

    summary = {
        "_meta": {
            "skill": "market-analysis-rag-builder",
            "stage": "dpro_full_scan_aggregate",
            "slug": slug,
            "n_total": len(items),
            "n_min_required": n_min,
            "degraded": degraded,
        },
        "buckets": {
            "selling": {"count": len(selling), "items_preview": selling[:5]},
            "not_selling": {"count": len(not_selling), "items_preview": not_selling[:5]},
            "high_spend": {"count": len(high_spend), "items_preview": high_spend[:5]},
        },
        "raw_path": str(raw_path),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[aggregate] n={len(items)} selling={len(selling)} not_selling={len(not_selling)} high_spend={len(high_spend)}")
    print(f"  → {out}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--phase", choices=["plan", "aggregate"], required=True)
    ap.add_argument("--skill1-summary", type=Path, help="phase=plan で competitor_summary.json")
    ap.add_argument("--raw", type=Path, help="phase=aggregate で dpro_full_raw.jsonl")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)

    presets = load_yaml(args.presets)
    if args.phase == "plan":
        skill1 = load_json(args.skill1_summary) if args.skill1_summary else {}
        return emit_plan(args.slug, presets, skill1, args.out)
    else:
        return aggregate(args.slug, presets, args.raw, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
