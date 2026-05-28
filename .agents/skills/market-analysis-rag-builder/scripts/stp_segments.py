#!/usr/bin/env python3
"""stp_segments.py — embeddings + meta から K-Means k=10 でセグメンテーション。

LLM 命名は別段階で。本スクリプトは数値処理（クラスタリング+特徴集計）に集中。
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import yaml


def to_int(v) -> int:
    try:
        return int(str(v).replace(",", ""))
    except (ValueError, TypeError):
        return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--embeddings", required=True, type=Path,
                    help="embed_dpro.py 出力の embeddings.jsonl")
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--k", type=int, default=None)
    args = ap.parse_args(argv)

    presets = yaml.safe_load(args.presets.read_text(encoding="utf-8"))
    k = args.k or presets.get("segmentation", {}).get("default_k", 10)

    try:
        import numpy as np
        from sklearn.cluster import KMeans
    except ImportError:
        print("[ASSERT FAIL] numpy/sklearn 未インストール。`pip install numpy scikit-learn` で導入。", file=sys.stderr)
        return 2

    records = []
    embeddings = []
    with args.embeddings.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            emb = r.get("embedding")
            if not emb:
                continue
            records.append(r)
            embeddings.append(emb)

    if len(records) < k:
        print(f"[ASSERT FAIL] records {len(records)} < k {k}", file=sys.stderr)
        return 2

    X = np.array(embeddings)
    print(f"[stp] X shape={X.shape} k={k}")
    km = KMeans(n_clusters=k, random_state=42, n_init=10)
    labels = km.fit_predict(X)

    # クラスタごとに集計
    segments = []
    for cid in range(k):
        members = [records[i] for i, l in enumerate(labels) if l == cid]
        if not members:
            continue
        # 集計
        avg_cost = sum(to_int(m.get("cost")) for m in members) / len(members)
        avg_play = sum(to_int(m.get("play_count")) for m in members) / len(members)
        avg_digg = sum(to_int(m.get("digg_count")) for m in members) / len(members)
        avg_cost_diff = sum(to_int(m.get("cost_difference")) for m in members) / len(members)
        appeal_counter = Counter()
        for m in members:
            for a in m.get("appeal_axes", []):
                appeal_counter[a] += 1
        top_axes = [a for a, _ in appeal_counter.most_common(3)]
        advertisers = Counter(m.get("advertiser_name") for m in members if m.get("advertiser_name"))
        sample_ad_sentences = [m.get("ad_sentence") for m in members[:3] if m.get("ad_sentence") not in (None, "-", "_")]

        segments.append({
            "segment_id": f"S{cid:02d}",
            "size": len(members),
            "avg_cost": round(avg_cost),
            "avg_play": round(avg_play),
            "avg_digg": round(avg_digg),
            "avg_cost_difference": round(avg_cost_diff),
            "winning_axes_top3": top_axes,
            "advertiser_density": dict(advertisers.most_common(5)),
            "sample_ad_sentences": sample_ad_sentences,
            "member_item_ids": [m.get("item_id") for m in members[:20]],
        })

    out = {
        "_meta": {
            "skill": "market-analysis-rag-builder",
            "stage": "stp_segments",
            "n_records": len(records),
            "k": k,
            "n_segments": len(segments),
        },
        "segments": segments,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[stp] segments={len(segments)} → {args.out}")
    for s in segments:
        print(f"  {s['segment_id']} size={s['size']} cost_diff={s['avg_cost_difference']:>8d} top_axes={s['winning_axes_top3']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
