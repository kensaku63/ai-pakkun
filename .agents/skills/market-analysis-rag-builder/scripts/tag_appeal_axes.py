#!/usr/bin/env python3
"""tag_appeal_axes.py — DPro 各CR に appeal_axes を多重ラベル付与。

ルールベース（YAML appeal_axes_taxonomy）+ LLM 補完（任意）のハイブリッド。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import yaml


# 軸別キー語彙（ルールベース）
AXIS_PATTERNS = {
    "量訴求": [r"\d+\s*件", r"\d+\s*台", r"\d+\s*回", r"\d+\s*万", r"\d+\s*億"],
    "質訴求": [r"高品質", r"最高級", r"特上", r"プレミアム", r"上質"],
    "コスト訴求": [r"\d+\s*円", r"無料", r"割引", r"\d+\s*%\s*OFF", r"格安"],
    "速度訴求": [r"\d+\s*分", r"即日", r"最短", r"スピード", r"瞬時"],
    "自動化訴求": [r"自動", r"AI", r"システム化", r"ロボット"],
    "権威訴求": [r"医師", r"博士", r"監修", r"受賞", r"院長", r"専門医"],
    "安全訴求": [r"安心", r"保証", r"無痛", r"返金", r"切らない"],
    "限定訴求": [r"残り", r"わずか", r"先着", r"モニター", r"締切", r"SOLD\s*OUT"],
    "結果訴求": [r"改善", r"解放", r"できるよう", r"治る", r"効果"],
    "共感訴求": [r"わかります", r"つらい", r"悩み", r"〇〇ですよね", r"同じ"],
    "仮想敵訴求": [r"古い\W*\w+", r"〇〇の常識", r"〇〇\W*に\W*縛られ", r"なぜ", r"〇〇\W*しない"],
    "物語訴求": [r"ビフォー", r"アフター", r"変わった", r"人生", r"気づい"],
    "簡便訴求": [r"簡単", r"手軽", r"ワンクリック", r"誰でも", r"スマホ"],
    "関係性訴求": [r"家族", r"妻", r"夫", r"子供", r"パートナー", r"職場"],
}


def tag_one(text: str) -> list[str]:
    if not text or text in ("-", "_"):
        return []
    axes = set()
    for axis, patterns in AXIS_PATTERNS.items():
        for p in patterns:
            if re.search(p, text):
                axes.add(axis)
                break
    return sorted(axes)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, type=Path)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)

    presets = yaml.safe_load(args.presets.read_text(encoding="utf-8"))
    valid_axes = set(presets.get("appeal_axes_taxonomy", []))

    out_lines = []
    n = 0
    n_tagged = 0
    axis_counts = {}
    with args.raw.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            n += 1
            r = json.loads(line)
            text = " ".join([
                str(r.get("ad_sentence") or ""),
                str(r.get("ad_all_sentence") or ""),
                str(r.get("narration") or ""),
                str(r.get("product_name") or ""),
            ])
            axes = tag_one(text)
            # YAML 内に存在しない軸は無視
            axes = [a for a in axes if a in valid_axes]
            if axes:
                n_tagged += 1
                for a in axes:
                    axis_counts[a] = axis_counts.get(a, 0) + 1
            r["appeal_axes"] = axes
            out_lines.append(json.dumps(r, ensure_ascii=False))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    print(f"[tag] n={n} tagged={n_tagged} ({n_tagged*100//max(1,n)}%)")
    print("  軸別出現回数:")
    for axis, cnt in sorted(axis_counts.items(), key=lambda x: -x[1]):
        print(f"    {axis:15s} {cnt}")
    print(f"  → {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
