#!/usr/bin/env python3
"""positioning_map.py — STP セグメント群を 2軸でプロットしてポジショニングマップ生成。

軸選定は presets.yaml の positioning_axes_pool から、
- セグメント間の分散が最も大きい軸ペアを自動選定
- またはオーナー指定
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


# 軸→評価関数（簡易ヒューリスティック）
AXIS_SCORERS = {
    "価格": lambda s: -s["avg_cost"],   # 安いほど高スコア（軸の正方向）
    "品質": lambda s: s["avg_digg"],
    "手軽さ": lambda s: 1 if "簡便訴求" in s["winning_axes_top3"] else 0,
    "専門性": lambda s: 1 if "権威訴求" in s["winning_axes_top3"] else 0,
    "スピード": lambda s: 1 if "速度訴求" in s["winning_axes_top3"] else 0,
    "確実性": lambda s: 1 if "結果訴求" in s["winning_axes_top3"] else 0,
    "侵襲性": lambda s: -1 if "安全訴求" in s["winning_axes_top3"] else 0,  # 安全=非侵襲
    "効果持続": lambda s: 1 if "結果訴求" in s["winning_axes_top3"] else 0,
    "短期効果": lambda s: 1 if "速度訴求" in s["winning_axes_top3"] else 0,
    "根本治療": lambda s: 1 if "結果訴求" in s["winning_axes_top3"] else 0,
    "単発": lambda s: 1 if "限定訴求" in s["winning_axes_top3"] else 0,
    "リピート前提": lambda s: -1 if "限定訴求" in s["winning_axes_top3"] else 0,
    "個人購買": lambda s: -1 if "関係性訴求" in s["winning_axes_top3"] else 0,
    "家族購買": lambda s: 1 if "関係性訴求" in s["winning_axes_top3"] else 0,
    "機能優位": lambda s: 1 if "結果訴求" in s["winning_axes_top3"] else 0,
    "関係性優位": lambda s: 1 if "関係性訴求" in s["winning_axes_top3"] else 0,
}


def score_axis_pair(segments: list, axis_x: str, axis_y: str) -> tuple[float, list]:
    """軸ペアの分散スコア（高いほど良い）"""
    fx = AXIS_SCORERS.get(axis_x, lambda s: 0)
    fy = AXIS_SCORERS.get(axis_y, lambda s: 0)
    points = [(s["segment_id"], fx(s), fy(s)) for s in segments]
    if not points:
        return 0.0, []
    xs = [p[1] for p in points]
    ys = [p[2] for p in points]
    var_x = max(xs) - min(xs)
    var_y = max(ys) - min(ys)
    return var_x + var_y, points


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--stp", required=True, type=Path)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--axis-x", default=None)
    ap.add_argument("--axis-y", default=None)
    ap.add_argument("--skill1-knowledge", type=Path,
                    help="Skill 1 のknowledge dir。暗黙価値観仮説で軸選定にバイアス")
    args = ap.parse_args(argv)

    presets = yaml.safe_load(args.presets.read_text(encoding="utf-8"))
    stp = json.loads(args.stp.read_text(encoding="utf-8"))
    segments = stp["segments"]

    pool = presets.get("positioning_axes_pool", [])
    if args.axis_x and args.axis_y:
        chosen = (args.axis_x, args.axis_y)
    else:
        # 分散最大のペアを選定
        best = (0.0, None, None)
        for pair in pool:
            ax_x, ax_y = pair
            score, _ = score_axis_pair(segments, ax_x, ax_y)
            if score > best[0]:
                best = (score, ax_x, ax_y)
        chosen = (best[1] or "価格", best[2] or "品質")
        print(f"[positioning] auto-selected: {chosen[0]} × {chosen[1]} (score={best[0]:.2f})")

    score, points = score_axis_pair(segments, chosen[0], chosen[1])
    out = {
        "_meta": {
            "skill": "market-analysis-rag-builder",
            "stage": "positioning_map",
            "axis_x": chosen[0],
            "axis_y": chosen[1],
            "variance_score": score,
        },
        "axes": {"x": chosen[0], "y": chosen[1]},
        "points": [{"segment_id": p[0], "x": p[1], "y": p[2]} for p in points],
        "segments_meta": [
            {"segment_id": s["segment_id"], "size": s["size"], "winning_axes_top3": s["winning_axes_top3"]}
            for s in segments
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[positioning] axis={chosen[0]}×{chosen[1]} points={len(points)} → {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
