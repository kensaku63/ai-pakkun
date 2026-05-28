#!/usr/bin/env python3
"""embed_chunks.py — chunks.json を Gemini Embedding 2 (3072D) でベクトル化。

step1_product_rag.py のベクトル保存パターンを継承：
- 個別ベクトル: rag/macro/products/<slug>/embeddings/<vector_id>.json （前方互換）
- 統合: rag/macro/products/<slug>/embeddings.parquet （pyarrow）

ピボット契約2: モデル ID は presets.yaml から（assert）
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import yaml


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--chunks", required=True, type=Path,
                    help="build_product_chunks.py の出力 chunks.json")
    ap.add_argument("--out-dir", required=True, type=Path,
                    help="rag/macro/products/<slug>/")
    ap.add_argument("--retry-max", type=int, default=3)
    args = ap.parse_args(argv)

    presets = load_yaml(args.presets)
    expected = "gemini-embedding-2"
    if presets["models"]["embedding"] != expected:
        print(f"[ASSERT FAIL] models.embedding != {expected}", file=sys.stderr)
        return 2
    expected_dim = 3072
    if presets["models"]["embedding_dim"] != expected_dim:
        print(f"[ASSERT FAIL] models.embedding_dim != {expected_dim}", file=sys.stderr)
        return 2

    chunks_data = load_json(args.chunks)
    chunks = chunks_data["chunks"] if isinstance(chunks_data, dict) and "chunks" in chunks_data else chunks_data
    print(f"[embed] n_chunks={len(chunks)} model={expected} dim={expected_dim}")

    from google import genai
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("[ASSERT FAIL] GEMINI_API_KEY 未設定", file=sys.stderr)
        return 2
    client = genai.Client(api_key=api_key)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    indiv_dir = args.out_dir / "embeddings"
    indiv_dir.mkdir(exist_ok=True)

    records = []
    fail_ids = []
    interval = float(presets.get("embed", {}).get("call_interval_sec", 0.4))

    for chunk in chunks:
        cid = chunk["chunk_id"]
        text = chunk["text"]
        emb = None
        for attempt in range(args.retry_max):
            try:
                resp = client.models.embed_content(
                    model=expected,
                    contents=text,
                )
                emb = resp.embeddings[0].values
                break
            except Exception as e:
                wait = 2 ** attempt
                print(f"  [{cid}] retry {attempt+1}: {e} (wait {wait}s)", file=sys.stderr)
                time.sleep(wait)
        if emb is None:
            fail_ids.append(cid)
            print(f"  [{cid}] FAILED", file=sys.stderr)
            continue

        # 個別ファイル（前方互換）
        vector_id = chunk.get("vector_id") or cid
        (indiv_dir / f"{vector_id}.json").write_text(json.dumps({
            "vector_id": vector_id,
            "chunk_id": cid,
            "text": text,
            "embedding": list(emb),
            "model": expected,
            "dim": len(emb),
            "axis": chunk.get("axis"),
            "lp_section": chunk.get("lp_section"),
            "concept_level": chunk.get("concept_level"),
            "confidence": chunk.get("confidence"),
        }, ensure_ascii=False), encoding="utf-8")

        preview = ",".join(f"{v:.4f}" for v in list(emb)[:8])
        records.append({
            **chunk,
            "vector_id": vector_id,
            "vector_preview_first8": preview,
            "embedding_dim": len(emb),
        })
        time.sleep(interval)

    # parquet 出力
    parquet_path = args.out_dir / "embeddings.parquet"
    try:
        import pandas as pd
        df = pd.DataFrame(records)
        df.to_parquet(parquet_path, index=False)
        print(f"[embed] parquet → {parquet_path} (rows={len(df)})")
    except Exception as e:
        # parquet 失敗時は JSONL でフォールバック
        jsonl_path = args.out_dir / "embeddings.jsonl"
        with jsonl_path.open("w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"[embed] parquet失敗→jsonl → {jsonl_path}: {e}", file=sys.stderr)

    # records.json も出す（chunks.json + vector_preview を統合した DB1 投入用）
    enriched_path = args.out_dir / "chunks_enriched.json"
    enriched_path.write_text(json.dumps({
        "_meta": {
            "skill": "product-analysis-rag-builder",
            "stage": "embed_chunks",
            "slug": args.slug,
            "model": expected,
            "dim": expected_dim,
            "n_records": len(records),
            "n_failed": len(fail_ids),
            "failed_ids": fail_ids,
        },
        "chunks": records,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[embed] enriched → {enriched_path}")

    if fail_ids:
        print(f"[degraded] failed_ids={fail_ids}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
