#!/usr/bin/env python3
"""emit_hypothesis.py — taxonomy13 + competitor_summary から H-MACRO-PRODUCT-{NNN}.md を生成。

ナレッジ自生成プロトコル（agentic-rag-protocol.md）準拠：
- hypothesis_id: H-MACRO-PRODUCT-{seq:03d}
- type: core-competence | usp-quantification | implicit-values | authority-augment | etc.
- source_refs: 参照したチャンク・DPro 結果のパス
- confidence: 0.0-1.0
- 観察 / 仮説 / 反証条件 / 検証案 の4節

Claude API を呼ぶか、プロンプトのみ出力するか mode で切替可能。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import yaml


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def build_hypothesis_prompt(slug: str, taxonomy: dict, competitor: dict | None,
                            chunks_meta: dict | None) -> str:
    axes = taxonomy.get("axes", [])
    # priority=max の軸（コアコンピタンス・USP）に絞った要約をプロンプト先頭に置く
    priority_axes = [a for a in axes if a.get("id") in ("core_competence", "usp")]
    other_axes_summary = []
    for a in axes:
        if a.get("id") in ("core_competence", "usp"):
            continue
        ev = a.get("evidence", [])
        if not ev:
            continue
        avg = sum(float(e.get("confidence") or 0) for e in ev) / len(ev)
        other_axes_summary.append(f"- {a['id']}: {len(ev)}件 avg_conf={avg:.2f}")

    pri_text = []
    for a in priority_axes:
        for ev in a.get("evidence", []):
            pri_text.append(f"  [{a['id']}|conf={ev.get('confidence',0):.2f}] {ev.get('text','')}")

    comp_text = ""
    if competitor:
        usp_diff = competitor.get("usp_candidate_uniqueness", [])
        if usp_diff:
            comp_text = "\n## DPro軽スキャンによるUSP独自性スコア:\n"
            for d in usp_diff:
                comp_text += f"  - {d['candidate']}: overlap={d['competitor_overlap_ratio']:.0%}, uniqueness={d['uniqueness_score']:.2f}\n"
        ax_dist = competitor.get("usp_axis_distribution", [])[:5]
        if ax_dist:
            comp_text += "\n## DProでの主要訴求軸（上位5）:\n"
            for d in ax_dist:
                comp_text += f"  - {d['axis']}: {d['count']}件 ({d['ratio']:.0%})\n"

    degraded = []
    if chunks_meta:
        degraded = chunks_meta.get("degraded", [])
    deg_text = ""
    if degraded:
        deg_text = "\n## degraded フラグ（補強推奨の根拠）:\n  - " + "\n  - ".join(degraded)

    prompt = f"""あなたは商品セールスライティングの戦略家。商品分析13軸の抽出結果から、
「次のセールスライティングで使える仮説」を3〜6本生成してください。

## 仮説生成の方針
1. 必ず「コアコンピタンス」「USP定量化」「暗黙的価値観」「権威性補強」の各テーマで最低1本ずつ検討
2. degradedフラグがあれば、それに対応する「補強推奨」仮説を必ず1本入れる
3. confidence は厳しく分布させる（0.6-0.95）。安易に1.0にしない
4. 反証条件は具体的に（時間軸・他社の挙動など）
5. 検証案は次工程の Skill 2（市場分析RAG）で実施可能なものを優先

## 商品分析の重要軸（priority=max）の evidence
slug: {slug}

{chr(10).join(pri_text) if pri_text else "(該当なし)"}

## その他の軸の充足度
{chr(10).join(other_axes_summary)}
{comp_text}{deg_text}

## 出力フォーマット（JSON のみ。前後に説明を書かない）
```json
{{
  "hypotheses": [
    {{
      "type": "core-competence" | "usp-quantification" | "implicit-values" |
              "authority-augment" | "scarcity-pivot" | "ideal-future-narrative" |
              "evidence-augment",
      "title": "仮説の一行サマリ（30字以内）",
      "confidence": 0.82,
      "source_refs": ["rag/macro/products/<slug>/chunks/<chunk_id>", ...],
      "observation": "観察（事実）2-3文",
      "hypothesis": "仮説（解釈）2-3文",
      "falsification": "反証条件 1文",
      "verification_plan": "検証案 1-2文（Skill 2 で実施可能なものを優先）"
    }}
  ]
}}
```
"""
    return prompt


def call_claude(prompt: str, model: str) -> str:
    import anthropic
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY 未設定")
    client = anthropic.Anthropic(api_key=api_key)
    msg = client.messages.create(
        model=model,
        max_tokens=8000,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text


def parse_llm_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        lines = raw.split("\n")
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        raw = "\n".join(lines)
    return json.loads(raw)


def write_hypothesis_md(out_dir: Path, seq: int, slug: str, hyp: dict, generated_by: str) -> Path:
    hid = f"H-MACRO-PRODUCT-{seq:03d}"
    fname = out_dir / f"{hid}.md"
    front = {
        "hypothesis_id": hid,
        "type": hyp.get("type", "core-competence"),
        "project": slug,
        "source_refs": hyp.get("source_refs", []),
        "confidence": hyp.get("confidence", 0.7),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+09:00"),
        "generated_by": generated_by,
    }
    body = (
        f"---\n"
        f"hypothesis_id: {front['hypothesis_id']}\n"
        f"type: {front['type']}\n"
        f"project: {front['project']}\n"
        f"source_refs:\n"
        + "".join(f"  - {r}\n" for r in front['source_refs'])
        + f"confidence: {front['confidence']}\n"
        f"generated_at: {front['generated_at']}\n"
        f"generated_by: {front['generated_by']}\n"
        f"---\n\n"
        f"# {hyp.get('title','(無題)')}\n\n"
        f"## 観察\n{hyp.get('observation','')}\n\n"
        f"## 仮説\n{hyp.get('hypothesis','')}\n\n"
        f"## 反証条件\n{hyp.get('falsification','')}\n\n"
        f"## 検証案\n{hyp.get('verification_plan','')}\n"
    )
    fname.write_text(body, encoding="utf-8")
    return fname


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--taxonomy", required=True, type=Path)
    ap.add_argument("--chunks", type=Path,
                    help="build_product_chunks.py の出力（degraded取得用）")
    ap.add_argument("--competitor", type=Path,
                    help="competitor_summary.json")
    ap.add_argument("--out-dir", required=True, type=Path)
    ap.add_argument("--mode", choices=["local-llm-call", "emit-prompt-only"],
                    default="local-llm-call")
    args = ap.parse_args(argv)

    presets = load_yaml(args.presets)
    taxonomy = load_json(args.taxonomy)
    competitor = load_json(args.competitor) if args.competitor and args.competitor.exists() else None
    chunks_meta = None
    if args.chunks and args.chunks.exists():
        chunks_data = load_json(args.chunks)
        chunks_meta = chunks_data.get("_meta") if isinstance(chunks_data, dict) else None

    prompt = build_hypothesis_prompt(args.slug, taxonomy, competitor, chunks_meta)

    args.out_dir.mkdir(parents=True, exist_ok=True)

    if args.mode == "emit-prompt-only":
        prompt_path = args.out_dir / "_hypothesis_prompt.txt"
        prompt_path.write_text(prompt, encoding="utf-8")
        print(f"[emit-prompt-only] {prompt_path}")
        return 0

    model = presets["models"]["llm_taxonomy"]
    print(f"[emit_hypothesis] model={model}")
    raw = call_claude(prompt, model)
    parsed = parse_llm_json(raw)

    hypotheses = parsed.get("hypotheses", [])
    out_paths = []
    for i, hyp in enumerate(hypotheses, start=1):
        p = write_hypothesis_md(args.out_dir, i, args.slug, hyp, model)
        out_paths.append(p)
        print(f"  H-MACRO-PRODUCT-{i:03d} type={hyp.get('type')} conf={hyp.get('confidence')} → {p.name}")

    # サマリも書く
    summary_path = args.out_dir / "_hypotheses_summary.json"
    summary_path.write_text(json.dumps({
        "_meta": {
            "skill": "product-analysis-rag-builder",
            "stage": "emit_hypothesis",
            "slug": args.slug,
            "model": model,
            "n": len(hypotheses),
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S+09:00"),
        },
        "hypotheses": hypotheses,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  summary → {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
