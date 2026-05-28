#!/usr/bin/env python3
"""select_article_source.py — 記事LP分析時に「自社/競合/DPro売れ記事」を選定。

ピボット契約1（外部依存確認）：URL/article_uid 確定の瞬間にオーナー1分確認。
本スクリプトは AskUserQuestion 用の JSON spec を出力する（親 Claude が発火）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--good-segments", type=Path,
                    help="Skill 2 の good_demand_segments.json（DPro売れ記事の選定candidatesを抽出）")
    ap.add_argument("--source-hint", default=None,
                    choices=["own", "competitor", "dpro_winning", "preview"],
                    help="ソース型のヒント（オーナーの初期意図がある場合）")
    args = ap.parse_args(argv)

    presets = yaml.safe_load(args.presets.read_text(encoding="utf-8"))
    sources = presets.get("sources", {})

    # DPro winning candidates 抽出
    dpro_candidates = []
    if args.good_segments and args.good_segments.exists():
        good = json.loads(args.good_segments.read_text(encoding="utf-8"))
        for seg in good.get("good_segments", []):
            for item_id in seg.get("member_item_ids", [])[:3]:
                dpro_candidates.append({
                    "item_id": item_id,
                    "segment_id": seg.get("segment_id"),
                    "winning_axes_top3": seg.get("winning_axes_top3", []),
                })

    # ソース型 4種を選択肢に
    options = [
        {
            "id": "own",
            "label": "自社記事 (Squad beyond MCP)",
            "description": "Squad beyond `getArticleHtml` で自社記事を取得。article_uid が必要",
        },
        {
            "id": "preview",
            "label": "Squad beyond ドラフトURL (token付き)",
            "description": "公開前の case で、preview URL から取得。Skill 1 と同じ取得経路",
        },
        {
            "id": "competitor",
            "label": "競合記事LP (オーナー指定 URL)",
            "description": "オーナーから受領した競合の記事LP URL。承認確認必須",
        },
        {
            "id": "dpro_winning",
            "label": "DPro 売れ記事 (transition_url)",
            "description": f"DPro {len(dpro_candidates)}件の候補から選定。cost_difference 上位",
            "candidates": dpro_candidates[:10],
        },
    ]

    spec = {
        "skill": "article-ref-rag-builder",
        "stage": "select_article_source",
        "slug": args.slug,
        "question": "記事LP分析のソース型を選んでください（契約1：外部依存確認）",
        "header": "ソース型",
        "multiSelect": False,
        "options": options,
        "next_input_required_per_choice": {
            "own": "Squad beyond article_uid",
            "preview": "Squad beyond preview URL with token",
            "competitor": "競合記事LP の URL（承認後に保存）",
            "dpro_winning": "選定した item_id（dpro_candidates から1つ）",
        },
        "hint": args.source_hint,
        "presets_sources_available": list(sources.keys()),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[select_article_source] options={len(options)} dpro_candidates={len(dpro_candidates)}")
    print(f"  → {args.out}")
    print()
    print("NEXT (親 Claude):")
    print("  1. spec.question + options で AskUserQuestion 発火")
    print("  2. 回答後 source_type と URL/article_uid を確定")
    print("  3. 既存 fetch_images.py / ocr_images.py で取得開始")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
