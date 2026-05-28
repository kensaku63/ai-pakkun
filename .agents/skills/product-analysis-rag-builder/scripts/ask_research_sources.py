#!/usr/bin/env python3
"""ask_research_sources.py — Skill 1 起動直後の AskUserQuestion 指示を生成。

ピボット契約1（外部依存確認）の正規実装。
このスクリプトは AskUserQuestion を直接呼ばず、親 Claude が読み取って AskUserQuestion を発火する
ための JSON 仕様を stdout / out ファイルに出力する。

Pivot 1 の本質：「リサーチ素材選定の瞬間にオーナー1分確認」。
案件slug 既知の projects[] エントリがあれば既選択肢として埋めるが、
それでもオーナーには毎回確認する（「自動採用しない」が契約）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml


def load_presets(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_question_spec(presets: dict, slug: str) -> dict:
    """親 Claude が AskUserQuestion 呼び出しに使う JSON 仕様を組む。"""
    options_def = presets["research_source_options"]
    project = presets.get("projects", {}).get(slug, {})
    pre_selected = set(project.get("research_sources_selected") or [])
    known_seeds = project.get("known_seeds") or {}

    # 弱点シグナル → 補強推奨を文言に追加
    weakness_signals = []
    if known_seeds.get("authority_status") == "missing":
        weakness_signals.append("authority軸が弱い → 公式LP・院長プロフィール・医師インタビューを推奨")
    if known_seeds.get("cta_quality") == "weak":
        weakness_signals.append("CTAが弱い → 既存セールス資料・問い合わせ動線資料を推奨")

    options = []
    for opt in options_def:
        is_pre = opt["id"] in pre_selected
        options.append({
            "id": opt["id"],
            "label": opt["label"] + (" ✓ 既選択" if is_pre else ""),
            "description": opt.get("note", ""),
            "default_selected": opt.get("default_selected", False) or is_pre,
            "recommended": "recommend_when" in opt,
            "recommend_when": opt.get("recommend_when", ""),
        })

    base_message = presets.get("ask_research_sources_message", "").strip()
    if weakness_signals:
        base_message += "\n\n弱点シグナル検知:\n- " + "\n- ".join(weakness_signals)

    return {
        "skill": "product-analysis-rag-builder",
        "stage": "ask_research_sources",
        "slug": slug,
        "question": base_message,
        "header": "リサーチ素材",
        "multiSelect": True,
        "options": options,
        "weakness_signals": weakness_signals,
        "pre_selected_from_project": list(pre_selected),
        "known_seeds_summary": {
            k: v for k, v in known_seeds.items()
            if k in ("fv_headline", "usp_candidates", "authority_status", "cta_quality", "pricing")
        },
    }


def build_initial_brief(presets: dict, slug: str, question_spec: dict) -> dict:
    """research_brief.json の初期版を組む。AskUserQuestion で得た回答は親 Claude が後段で merge する。"""
    project = presets.get("projects", {}).get(slug, {})
    return {
        "skill": "product-analysis-rag-builder",
        "slug": slug,
        "source_url": project.get("source_url"),
        "source_preset": project.get("source_preset"),
        "research_sources_selected": project.get("research_sources_selected") or ["source_url"],
        "research_sources_pending_confirm": True,   # 親 Claude が AskUserQuestion 後に false にする
        "dpro_lite_scan_keywords_candidates": project.get("dpro_lite_scan_keywords_candidates") or [],
        "dpro_lite_scan_keywords_confirmed": [],   # オーナー1分確認後に親 Claude が埋める
        "known_seeds": project.get("known_seeds") or {},
        "ask_user_question_spec": question_spec,    # 親が読んで AskUserQuestion を発火する
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)

    presets = load_presets(args.presets)

    # 契約2 assert: モデルピン
    expected_embedding = "gemini-embedding-2"
    if presets["models"]["embedding"] != expected_embedding:
        print(f"[ASSERT FAIL] models.embedding != {expected_embedding}", file=sys.stderr)
        return 2

    qspec = build_question_spec(presets, args.slug)
    brief = build_initial_brief(presets, args.slug, qspec)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(brief, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[ask_research_sources] slug={args.slug}")
    print(f"  selected_pre_filled={qspec['pre_selected_from_project']}")
    print(f"  weakness_signals={len(qspec['weakness_signals'])}")
    print(f"  out={args.out}")
    print()
    print("NEXT (親 Claude):")
    print("  1. brief.ask_user_question_spec を読み AskUserQuestion を発火")
    print("  2. dpro_lite_scan_keywords_candidates から keyword 採用を別途 AskUserQuestion で確認")
    print("  3. 回答結果で research_sources_selected / dpro_lite_scan_keywords_confirmed を更新")
    print("  4. brief.research_sources_pending_confirm = false にしてから fetch_research_assets.py を実行")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
