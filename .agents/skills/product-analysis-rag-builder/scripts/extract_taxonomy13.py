#!/usr/bin/env python3
"""extract_taxonomy13.py — Claude API で 13軸タクソノミ抽出。

Input:
  - blocks_with_ocr.json (article-ref-rag-builder の出力)
  - research_brief.json (slug + known_seeds)
  - competitor_summary.json (DPro軽スキャン結果)

Output:
  - taxonomy13.json: 13軸 × evidence対 × confidence × concept_level

ピボット契約2: モデル ID は presets.yaml から読む（assert）
ピボット契約3: タクソノミ定義は YAML 駆動
ピボット契約1: confidence < 0.6 軸は親 Claude の AskUserQuestion 待機フラグを立てる

このスクリプトは Claude API を直接呼ばず、Claude (本体プロセス) が読み取って LLM call を実行する
形と、anthropic SDK 直接 call の形の両方をサポート。--mode local-llm-call で SDK call。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

import yaml


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def build_extract_prompt(taxonomy13: list[dict], known_seeds: dict, blocks: list[dict],
                         competitor_summary: dict | None) -> str:
    """LLM 用プロンプト組み立て。日本語必須・コンテキスト含む（契約4）。"""
    blocks_text = []
    for b in blocks[:200]:  # 上限保護
        bn = b.get("block_no") or b.get("seq") or "?"
        bt = b.get("block_type") or "text"
        content = b.get("content") or b.get("ref_block_content") or ""
        image_text = b.get("image_text") or ""
        section = b.get("section") or ""
        line = f"[{bn}|{bt}|{section}] {content}"
        if image_text:
            line += f" [画像内テキスト: {image_text}]"
        blocks_text.append(line)
    blocks_str = "\n".join(blocks_text)

    axes_str = "\n".join([
        f"- {a['id']} ({a['name']}, concept={a.get('concept_level','lv1')}, "
        f"priority={a.get('priority','-')}): {a.get('description','')}"
        for a in taxonomy13
    ])

    seeds_str = json.dumps(known_seeds, ensure_ascii=False, indent=2)
    comp_str = ""
    if competitor_summary:
        usp_diff = competitor_summary.get("usp_candidate_uniqueness", [])
        if usp_diff:
            comp_str = "\n## DPro軽スキャンによるUSP独自性スコア（参考）:\n"
            for d in usp_diff:
                comp_str += f"  - {d['candidate']}: overlap={d['competitor_overlap_ratio']:.0%}, uniqueness={d['uniqueness_score']:.2f}\n"

    prompt = f"""あなたは商品セールスライティングの専門家です。記事LPのブロック群から、商品の本質的価値を13軸タクソノミで抽出します。

## タスクの目的
案件LPに含まれる商品の「コアコンピタンス（暗黙的なものまで含む）」と「USP」を最大化する形で構造化抽出する。
他のAIエージェントが自律的に参照できる商品分析RAGを構築するための、根拠のあるチャンク化が目的。

## 13軸の定義
{axes_str}

## 既知のシード値（オーナーから事前提供）
{seeds_str}
{comp_str}

## 抽出対象のブロック群（HTML+画像内OCRから抽出済）
```
{blocks_str}
```

## 抽出ルール（重要）
1. 各軸ごとに 0〜10件のチャンク（evidence）を抽出する。「該当なし」は空配列で良い（無理に詰めない）
2. 各 evidence には以下を必須で付与:
   - `text`: 元ブロックから抽出した一文または短文（必要に応じて要約。元の意味を改変しない）
   - `block_refs`: 参照したブロック番号の配列（例: [3, 14]）
   - `confidence`: 0.0〜1.0（分布させる。安易に1.0にしない）
   - `concept_level`: "Lv.1機能" / "Lv.2カテゴリ信念" / "Lv.3世界観信念" のいずれか
   - `sl_elements`: ["興味喚起", "ベネフィット", "簡便性", "数字訴求", "オファー", "リスク軽減",
     "実証", "結果", "権威性", "安心感", "仮想敵", "共感", "限定性", "数字訴求"] から複数選択
   - `target`: 対象セグメント（例: ["BtoC", "中年男性", "いびきに悩む", "妻と別室の人"]）
3. **コアコンピタンス・USP は priority=max**: 暗黙的なもの（明示されていないが裏に宿る独自性）まで掘る
4. **権威性・実証・証拠が空の場合は明示**: `_meta.degraded` に "axis_empty:authority" 等を記録
5. 競合overlap が高いUSP候補は uniqueness を下げる（DPro軽スキャン参考）
6. 暗黙的価値観は Lv.3世界観信念 で表現（哲学・ストーリー・思想）

## 出力フォーマット（JSON のみ。前後に説明文を書かない）
```json
{{
  "_meta": {{
    "model": "claude-opus-4-7",
    "blocks_count": <int>,
    "extracted_at": "<ISO8601>",
    "degraded": ["axis_empty:..." | "low_confidence:..."]
  }},
  "axes": [
    {{
      "id": "core_competence",
      "name": "コアコンピタンス",
      "evidence": [
        {{"text": "...", "block_refs": [3], "confidence": 0.82, "concept_level": "Lv.3世界観信念",
          "sl_elements": ["権威性", "ベネフィット"], "target": ["..."]}}
      ]
    }},
    ...
  ]
}}
```

JSONのみ出力してください。
"""
    return prompt


def call_claude(prompt: str, model: str) -> str:
    """anthropic SDK で Claude を呼ぶ。失敗時は raise。"""
    import anthropic
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY が未設定")
    client = anthropic.Anthropic(api_key=api_key)
    msg = client.messages.create(
        model=model,
        max_tokens=16000,
        messages=[{"role": "user", "content": prompt}],
    )
    return msg.content[0].text


def parse_llm_json(raw: str) -> dict:
    """JSON部分を取り出す（```json ... ``` 囲みなどを剥がす）。"""
    raw = raw.strip()
    if raw.startswith("```"):
        # ```json ... ``` を剥がす
        lines = raw.split("\n")
        # 最初と最後の ``` 行を除去
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        raw = "\n".join(lines)
    return json.loads(raw)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--brief", required=True, type=Path)
    ap.add_argument("--blocks", required=True, type=Path,
                    help="blocks_with_ocr.json")
    ap.add_argument("--competitor", type=Path,
                    help="competitor_summary.json (オプション、DPro軽スキャン結果)")
    ap.add_argument("--out", required=True, type=Path,
                    help="taxonomy13.json 出力先")
    ap.add_argument("--mode", choices=["local-llm-call", "emit-prompt-only"],
                    default="local-llm-call",
                    help="local-llm-call: 本スクリプト内でClaude SDK呼び出し / "
                         "emit-prompt-only: プロンプトを出力して親 Claude が手動実行")
    args = ap.parse_args(argv)

    presets = load_yaml(args.presets)
    brief = load_json(args.brief)

    # 契約2 assert
    expected_llm = "claude-opus-4-7"
    if presets["models"]["llm_taxonomy"] != expected_llm:
        print(f"[ASSERT FAIL] models.llm_taxonomy != {expected_llm}", file=sys.stderr)
        return 2

    blocks_data = load_json(args.blocks)
    if isinstance(blocks_data, dict) and "blocks" in blocks_data:
        blocks = blocks_data["blocks"]
    else:
        blocks = blocks_data

    competitor = None
    if args.competitor and args.competitor.exists():
        competitor = load_json(args.competitor)

    prompt = build_extract_prompt(
        taxonomy13=presets["taxonomy13"],
        known_seeds=brief.get("known_seeds", {}),
        blocks=blocks,
        competitor_summary=competitor,
    )

    if args.mode == "emit-prompt-only":
        prompt_path = args.out.with_suffix(".prompt.txt")
        prompt_path.parent.mkdir(parents=True, exist_ok=True)
        prompt_path.write_text(prompt, encoding="utf-8")
        print(f"[emit-prompt-only] {prompt_path}")
        print("親 Claude に渡して結果 JSON を args.out に保存してください。")
        return 0

    # local-llm-call
    model = presets["models"]["llm_taxonomy"]
    print(f"[extract_taxonomy13] model={model} blocks={len(blocks)}")
    raw = call_claude(prompt, model)
    parsed = parse_llm_json(raw)
    parsed["_meta"]["extracted_at"] = time.strftime("%Y-%m-%dT%H:%M:%S+09:00")
    parsed["_meta"]["slug"] = args.slug
    parsed["_meta"]["model"] = model
    parsed["_meta"]["blocks_count"] = len(blocks)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")

    # 統計
    axes = parsed.get("axes", [])
    print(f"[extract_taxonomy13] axes={len(axes)}")
    for ax in axes:
        ev = ax.get("evidence", [])
        if not ev:
            continue
        avg_conf = sum(e.get("confidence", 0) for e in ev) / len(ev)
        print(f"  {ax['id']:25s} n={len(ev)} avg_conf={avg_conf:.2f}")
    print(f"  → {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
