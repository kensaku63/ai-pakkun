#!/usr/bin/env python3
"""good_demand_segments.py — STPセグメント群から良需要を抽出。

3ルール（presets.yaml: good_demand_rules）:
  1. high_spend_low_density - 消化額上位×競合密度低
  2. emerging_axis - 新興軸
  3. persona_unique_to_skill1 - Skill 1 暗黙価値観マッチ

Skill 1 の H-MACRO-PRODUCT-*.md を意味マッチに使用（embedding 類似度で実装、
本スクリプトでは簡易キーワードマッチ版を実装）。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


def load_skill1_implicit_text(knowledge_dir: Path) -> str:
    """Skill 1 の implicit_values + core_competence 仮説のテキストを連結。"""
    if not knowledge_dir or not knowledge_dir.exists():
        return ""
    out = []
    for md in sorted(knowledge_dir.glob("H-MACRO-PRODUCT-*.md")):
        text = md.read_text(encoding="utf-8")
        # implicit_values と core_competence の type のみ抽出
        if "type: implicit-values" in text or "type: core-competence" in text:
            out.append(text)
    return "\n".join(out)


def keyword_match_score(seg_text: str, query: str) -> float:
    """簡易キーワード重なりスコア。本来はembedding類似度。"""
    if not seg_text or not query:
        return 0.0
    keys = set()
    for tok in ("家族", "パートナー", "妻", "夫", "関係", "承認", "短時間", "全国", "店舗",
                "引き締め", "焼く", "コスト", "簡単", "誰でも", "プレミアム", "高品質"):
        if tok in seg_text and tok in query:
            keys.add(tok)
    if "関係" in seg_text or "家族" in seg_text:
        keys.add("relational")
    return len(keys) / 10.0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stp", required=True, type=Path)
    ap.add_argument("--positioning", required=True, type=Path)
    ap.add_argument("--skill1-knowledge", type=Path)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)

    presets = yaml.safe_load(args.presets.read_text(encoding="utf-8"))
    stp = json.loads(args.stp.read_text(encoding="utf-8"))
    pos = json.loads(args.positioning.read_text(encoding="utf-8"))
    rules = presets.get("good_demand_rules", [])

    skill1_text = load_skill1_implicit_text(args.skill1_knowledge) if args.skill1_knowledge else ""

    segments = stp["segments"]
    good_segments = []
    for seg in segments:
        seg_text = " ".join([
            seg.get("segment_id", ""),
            *seg.get("winning_axes_top3", []),
            *(seg.get("sample_ad_sentences") or []),
        ])
        applied_rules = []
        for rule in rules:
            rid = rule["id"]
            cond = rule.get("condition", {})
            ok = True
            if "cost_difference_avg_min" in cond:
                if seg.get("avg_cost_difference", 0) < cond["cost_difference_avg_min"]:
                    ok = False
            if "competitor_density_max" in cond:
                if len(seg.get("advertiser_density", {})) > cond["competitor_density_max"]:
                    ok = False
            if "semantic_match_with_skill1_implicit_values" in cond:
                threshold = cond.get("match_threshold", 0.5)
                score = keyword_match_score(seg_text, skill1_text)
                if score < threshold:
                    ok = False
            if ok:
                applied_rules.append({"rule_id": rid, "label": rule.get("label")})
        if applied_rules:
            good_segments.append({
                **seg,
                "good_demand_rules_matched": applied_rules,
                "good_demand_score": len(applied_rules) / max(1, len(rules)),
            })

    out = {
        "_meta": {
            "skill": "market-analysis-rag-builder",
            "stage": "good_demand_segments",
            "n_segments_total": len(segments),
            "n_good_segments": len(good_segments),
            "rules_evaluated": [r["id"] for r in rules],
            "skill1_knowledge_loaded": bool(skill1_text),
        },
        "good_segments": good_segments,
        "axes": pos.get("axes"),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[good_demand] {len(good_segments)}/{len(segments)} 良需要セグメント → {args.out}")
    for s in good_segments:
        rids = [r['rule_id'] for r in s['good_demand_rules_matched']]
        print(f"  {s['segment_id']} score={s['good_demand_score']:.2f} rules={rids}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
