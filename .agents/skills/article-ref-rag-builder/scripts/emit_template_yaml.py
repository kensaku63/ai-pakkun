#!/usr/bin/env python3
"""emit_template_yaml.py — structure.json から H-MICRO-BLOCKTEMPLATE-{NNN}.md を生成。

ナレッジ自生成プロトコル準拠。「同じ構造で別記事を起こす」ためのテンプレ仮説として
保存し、後段のセールスライティング Skill が参照できるようにする。
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--structure", required=True, type=Path)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--seq", type=int, default=1)
    args = ap.parse_args(argv)

    s = json.loads(args.structure.read_text(encoding="utf-8"))
    meta = s.get("_meta", {})
    tmpl = s.get("structure_template", {})
    compressed = tmpl.get("transition_sequence_compressed", [])
    abst = tmpl.get("abstraction_distribution", {})
    coverage = tmpl.get("image_text_coverage", 0)

    hid = f"H-MICRO-BLOCKTEMPLATE-{args.seq:03d}"
    out_path = args.out_dir / f"{hid}.md"

    body = f"""---
hypothesis_id: {hid}
type: block-sequence-pattern
project: {args.slug}
source_refs:
  - templates/{args.slug}/structure.json
  - source/{args.slug}/blocks_with_ocr.json
sequence: {compressed}
abstraction_distribution: {abst}
image_text_coverage: {coverage:.3f}
n_blocks: {meta.get('n_blocks')}
sequence_length_compressed: {meta.get('sequence_length')}
degraded: {meta.get('degraded', [])}
confidence: {0.75 if not meta.get('degraded') else 0.55}
generated_at: {time.strftime('%Y-%m-%dT%H:%M:%S+09:00')}
generated_by: claude-opus-4-7
---

# 構造テンプレート: {' → '.join(compressed)}

## 観察

`{args.slug}` の記事LP {meta.get('n_blocks')} ブロックから抽出した transition role の連続パターン:

```
{' → '.join(compressed)}
```

- 抽象度分布: {abst}
- block_type 分布: {tmpl.get('block_type_distribution', {})}
- 画像内テキスト網羅率: {coverage:.0%}

## 仮説

このsequenceは、本案件の市場（医療クリニック・短時間治療系）における**汎用構造テンプレート**として機能する可能性。
別案件で「{compressed[0] if compressed else '?'}」型のFVを起こす際、本テンプレを起点として
セクション順序を継承し、各セクションのコピーだけ商品依存で書き換えることで再利用可能。

## 反証条件

- 別案件（同カテゴリ）で同 sequence を適用したが CVR が大幅に低下した場合
- 本sequence内のいずれかのrole（特に「権威付け」「社会的証明」）が当該商品で不在の場合

## 検証案

- Skill 2（market-analysis-rag-builder）の good_segments と組み合わせ、上位 2-3 セグメントの transition_url で同様の構造抽出を実行
- 共通 sequence が抽出できれば「医療クリニック汎用テンプレ」として銘打ち、Banner / セールスコピー Skill から参照可能化
"""
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_path.write_text(body, encoding="utf-8")
    print(f"[emit] {hid} → {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
