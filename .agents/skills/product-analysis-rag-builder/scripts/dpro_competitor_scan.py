#!/usr/bin/env python3
"""dpro_competitor_scan.py — DPro 軽スキャン20-30件で USP/コアコンピタンスの他社差分を定量化。

DPro MCP は Claude が呼ぶので、本スクリプトは2フェーズ動作：
  Phase A (--phase plan): query plan JSON を出力。親 Claude が MCP を順次呼び結果を保存
  Phase B (--phase aggregate): 親が保存した raw 結果を集計して competitor_summary.json を生成

ピボット契約1（外部依存確認）: 近傍keyword はオーナー1分確認後の brief.dpro_lite_scan_keywords_confirmed
を使う。空なら ASSERT FAIL でストップ。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml


def load_brief(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_presets(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def emit_query_plan(brief: dict, presets: dict, out_path: Path) -> int:
    keywords = brief.get("dpro_lite_scan_keywords_confirmed") or []
    if not keywords:
        print("[ASSERT FAIL] dpro_lite_scan_keywords_confirmed が空。", file=sys.stderr)
        print("  親 Claude が AskUserQuestion で keyword を確認した結果を brief に書き戻してから再実行。", file=sys.stderr)
        return 2

    cfg = presets["dpro_lite_scan"]
    n_target = cfg.get("n_items_target", 25)
    sort_by = cfg["filter"]["sort_by"]
    direction = cfg["filter"]["direction"]

    # 親 Claude が叩く DPro MCP 呼び出し計画を組む
    plan = {
        "skill": "product-analysis-rag-builder",
        "stage": "dpro_competitor_scan_plan",
        "slug": brief["slug"],
        "n_target": n_target,
        "n_min": cfg.get("n_items_min", 20),
        "n_max": cfg.get("n_items_max", 30),
        "purpose": cfg.get("purpose", "").strip(),
        "queries": [
            # 1) products 検索：keyword ごとに上位を取り genre 推定
            *[
                {
                    "step": f"search_products_{i}",
                    "tool": "mcp__<redacted_uuid>__search_products_with_relevance_api_v1_products_get",
                    "params": {"query": kw, "limit": 5},
                    "purpose": f"'{kw}' 関連の商品・ジャンル特定",
                }
                for i, kw in enumerate(keywords)
            ],
            # 2) items（CR）取得：keyword 横断で n_target 件、cost_difference 降順
            {
                "step": "get_items_main",
                "tool": "mcp__<redacted_uuid>__get_items_by_rds_api_v1_items_get",
                "params": {
                    "keywords": keywords,
                    "limit": n_target,
                    "sort_by": sort_by,
                    "direction": direction,
                },
                "purpose": "売れ強度上位の競合CR取得",
            },
        ],
        "save_to": str(Path("source") / brief["slug"] / "dpro_raw.jsonl"),
        "next": (
            "親 Claude:\n"
            "  1. 各 query を MCP で順次実行\n"
            "  2. 結果（items 配列）を JSONL として save_to に書き出す\n"
            "     各行は {item_id, advertiser_name, product_name, ad_sentence, narration, "
            "cost, cost_difference, play_count, digg_count, transition_url, query_keyword} 形式\n"
            "  3. dpro_competitor_scan.py --phase aggregate で集計"
        ),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[dpro plan] keywords={keywords} n_target={n_target}")
    print(f"  out={out_path}")
    return 0


# USP定量化のキー語彙（presets ではなくここに集約：軽スキャン用語彙はスキル内固定で十分）
USP_AXIS_PATTERNS = {
    "短時間": [r"\d+\s*分", r"短時間", r"スピード", r"即日", r"日帰り"],
    "全国網": [r"全国", r"\d+\s*院", r"\d+\s*店舗", r"\d+\s*拠点"],
    "非侵襲": [r"非手術", r"切らない", r"レーザー", r"麻酔", r"ダウンタイム"],
    "低価格": [r"\d+\s*円(税込|込)?", r"無料", r"モニター価格", r"返金"],
    "権威性": [r"院長", r"医師", r"博士", r"監修", r"症例\s*\d+"],
    "実証性": [r"\d+\s*%", r"治験", r"エビデンス", r"データ", r"〇〇\s*率"],
    "安心感": [r"保証", r"返金", r"プライバシー", r"個室", r"清潔"],
    "簡便性": [r"簡単", r"ワンクリック", r"スマホ", r"オンライン", r"自宅"],
    "限定性": [r"先着", r"\d+\s*名様限定", r"残り\s*\d+", r"締切"],
}


def aggregate(brief: dict, presets: dict, raw_path: Path, out_path: Path) -> int:
    if not raw_path.exists():
        print(f"[ASSERT FAIL] raw_path が存在しません: {raw_path}", file=sys.stderr)
        return 2

    items: list[dict[str, Any]] = []
    with raw_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            items.append(json.loads(line))

    n_min = presets["dpro_lite_scan"].get("n_items_min", 20)
    if len(items) < n_min:
        print(f"[degraded] dpro 取得件数 {len(items)} < n_min {n_min}", file=sys.stderr)

    # USP軸別の出現分布
    axis_counter: dict[str, int] = Counter()
    axis_examples: dict[str, list[str]] = defaultdict(list)
    for it in items:
        text = " ".join([
            str(it.get("ad_sentence") or ""),
            str(it.get("narration") or ""),
            str(it.get("product_name") or ""),
        ])
        for axis, patterns in USP_AXIS_PATTERNS.items():
            for pat in patterns:
                m = re.search(pat, text)
                if m:
                    axis_counter[axis] += 1
                    if len(axis_examples[axis]) < 3:
                        axis_examples[axis].append({
                            "item_id": it.get("item_id"),
                            "advertiser": it.get("advertiser_name"),
                            "match": m.group(0),
                            "snippet": text[max(0, m.start()-20):m.end()+20],
                        })
                    break  # axis 内で1回マッチすれば次の軸へ

    # 上位広告主 / 上位 transition_url
    top_advertisers = Counter(it.get("advertiser_name") for it in items if it.get("advertiser_name"))
    top_urls = Counter(it.get("transition_url") for it in items if it.get("transition_url"))

    # 既知シードのUSP候補との対比（差分定量化）
    known_seeds = brief.get("known_seeds", {})
    usp_candidates = known_seeds.get("usp_candidates") or []
    usp_diff = []
    for cand in usp_candidates:
        # 各候補語が dpro_raw でどれだけ重なっているか
        cnt = 0
        for it in items:
            text = (str(it.get("ad_sentence") or "") + " " + str(it.get("narration") or ""))
            if cand.replace("（", "").replace("）", "") in text:
                cnt += 1
        usp_diff.append({
            "candidate": cand,
            "competitor_overlap": cnt,
            "competitor_overlap_ratio": cnt / max(1, len(items)),
            "uniqueness_score": 1.0 - (cnt / max(1, len(items))),  # 高いほど独自
        })

    summary = {
        "_meta": {
            "skill": "product-analysis-rag-builder",
            "stage": "dpro_competitor_scan_aggregate",
            "slug": brief["slug"],
            "n_items_collected": len(items),
            "keywords": brief.get("dpro_lite_scan_keywords_confirmed", []),
            "degraded": [] if len(items) >= n_min else [f"under_min:{len(items)}<{n_min}"],
        },
        "usp_axis_distribution": [
            {"axis": ax, "count": cnt, "ratio": cnt / max(1, len(items)),
             "examples": axis_examples.get(ax, [])}
            for ax, cnt in axis_counter.most_common()
        ],
        "top_advertisers": [
            {"name": name, "count": cnt}
            for name, cnt in top_advertisers.most_common(10)
        ],
        "top_transition_urls": [
            {"url": url, "count": cnt}
            for url, cnt in top_urls.most_common(10) if url
        ],
        "usp_candidate_uniqueness": usp_diff,
        "raw_items_count": len(items),
        "raw_items_path": str(raw_path),
    }

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[dpro aggregate] n={len(items)} axes={len(axis_counter)} → {out_path}")
    print()
    print("USP独自性スコア（高いほど独自）:")
    for d in usp_diff:
        print(f"  {d['candidate']:30s} overlap={d['competitor_overlap_ratio']:.0%} uniq={d['uniqueness_score']:.2f}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", required=True, type=Path)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--phase", choices=["plan", "aggregate"], required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--raw", type=Path,
                    help="phase=aggregate のとき必須。dpro_raw.jsonl のパス")
    args = ap.parse_args(argv)

    brief = load_brief(args.brief)
    presets = load_presets(args.presets)

    if args.phase == "plan":
        return emit_query_plan(brief, presets, args.out)
    else:
        if not args.raw:
            print("[ASSERT FAIL] --raw が必要です", file=sys.stderr)
            return 2
        return aggregate(brief, presets, args.raw, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
