#!/usr/bin/env python3
"""emit_segment_yaml.py — good_demand_segments から H-MACRO-SEGMENT-{NNN}.md を生成。

ナレッジ自生成プロトコル準拠：観察 / 仮説 / 反証 / 検証 の4節構成。
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def write_segment_md(out_dir: Path, seq: int, slug: str, seg: dict, axes: dict) -> Path:
    hid = f"H-MACRO-SEGMENT-{seq:03d}"
    out_path = out_dir / f"{hid}.md"
    rules = seg.get("good_demand_rules_matched", [])
    rules_str = ", ".join(r["rule_id"] for r in rules)
    samples = seg.get("sample_ad_sentences", [])
    samples_str = "\n".join(f"  - {s}" for s in samples[:3]) or "  (該当なし)"
    advertisers = seg.get("advertiser_density", {})
    adv_str = "\n".join(f"  - {k} ({v}件)" for k, v in advertisers.items()) or "  (なし)"

    body = f"""---
hypothesis_id: {hid}
type: stp-good-demand
project: {slug}
segment_id: {seg.get('segment_id')}
matched_rules: {[r['rule_id'] for r in rules]}
size: {seg.get('size')}
avg_cost: {seg.get('avg_cost')}
avg_cost_difference: {seg.get('avg_cost_difference')}
winning_axes_top3: {seg.get('winning_axes_top3', [])}
positioning_axes: [{axes.get('x')}, {axes.get('y')}]
confidence: {round(seg.get('good_demand_score', 0.5), 3)}
generated_at: {time.strftime('%Y-%m-%dT%H:%M:%S+09:00')}
generated_by: claude-opus-4-7
---

# {seg.get('segment_id')} 良需要セグメント仮説

## 観察

DPro 取得CR から K-Means k=10 によりクラスタリングした segment_id={seg.get('segment_id')}。
- size: {seg.get('size')} 件
- 平均消化額（cost_difference）: {seg.get('avg_cost_difference'):,} 円
- 主要訴求軸 top3: {", ".join(seg.get('winning_axes_top3', []))}
- 主要広告主:
{adv_str}

代表的な ad_sentence:
{samples_str}

## 仮説

本セグメントは以下のルールで「良需要」と判定された:
- {rules_str}

つまり「{ ', '.join(r['label'] for r in rules) }」の条件を同時に満たすセグメントとして、
ヒロキの USP/コアコンピタンスを当てに行く価値がある可能性が高い。

ポジショニングマップ上では `{axes.get('x')} × {axes.get('y')}` 軸の交点に位置する。

## 反証条件

- このセグメントの `avg_cost_difference` が次回スキャン（30日後）で50%以下に減少 → 旬を過ぎた可能性
- 競合（advertiser_density）が新規参入で5件以上に増加 → 脳内未占拠の前提が崩れる
- Skill 1 の暗黙価値観マッチが Skill 3 の構造分析でズレが判明 → 仮説再構築

## 検証案

- Squad beyond 配信開始後 14 日で本セグメント仮説に基づくバナー（banner-generator）の CTR / CVR を測定
- 30日後に同 keyword で DPro 再スキャンし、本セグメントの cost_difference 推移を確認
- Skill 3（article-ref-rag-builder 拡張）で本セグメント内の transition_url を構造分析し、共通ブロックパターンを抽出
"""
    out_path.write_text(body, encoding="utf-8")
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--good", required=True, type=Path)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--slug", default=None)
    args = ap.parse_args(argv)

    good = json.loads(args.good.read_text(encoding="utf-8"))
    segments = good.get("good_segments", [])
    axes = good.get("axes") or {"x": "?", "y": "?"}
    slug = args.slug or args.out_dir.name

    args.out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for i, seg in enumerate(segments, start=1):
        p = write_segment_md(args.out_dir, i, slug, seg, axes)
        written.append(p)
        print(f"  H-MACRO-SEGMENT-{i:03d} {seg.get('segment_id')} → {p.name}")
    print(f"[emit] {len(written)} segments → {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
