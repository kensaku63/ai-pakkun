#!/usr/bin/env python3
"""embed_dpro.py — DPro tagged JSONL を Gemini Embedding 2 でベクトル化。

ピボット契約2: モデル ID は presets から（assert）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import yaml


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tagged", required=True, type=Path)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path,
                    help="rag/macro/market/<slug>/embeddings.jsonl 推奨")
    args = ap.parse_args(argv)

    presets = yaml.safe_load(args.presets.read_text(encoding="utf-8"))
    expected = "gemini-embedding-2"
    if presets["models"]["embedding"] != expected:
        print(f"[ASSERT FAIL] models.embedding != {expected}", file=sys.stderr)
        return 2

    from google import genai
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        print("[ASSERT FAIL] GEMINI_API_KEY 未設定", file=sys.stderr)
        return 2
    client = genai.Client(api_key=api_key)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    n_failed = 0
    failed_ids = []
    with args.out.open("w", encoding="utf-8") as out_f:
        with args.tagged.open("r", encoding="utf-8") as in_f:
            for line in in_f:
                line = line.strip()
                if not line:
                    continue
                r = json.loads(line)
                # embedding 対象テキスト：ad_sentence + narration + product_name
                text = " ".join([
                    str(r.get("ad_sentence") or ""),
                    str(r.get("narration") or ""),
                    str(r.get("product_name") or ""),
                ]).strip()
                if not text or text in ("-", "_"):
                    text = str(r.get("product_name") or r.get("advertiser_name") or "")
                emb = None
                for attempt in range(3):
                    try:
                        resp = client.models.embed_content(model=expected, contents=text)
                        emb = list(resp.embeddings[0].values)
                        break
                    except Exception as e:
                        time.sleep(2 ** attempt)
                        print(f"  [{r.get('item_id')}] retry {attempt+1}: {e}", file=sys.stderr)
                if emb is None:
                    n_failed += 1
                    failed_ids.append(r.get("item_id"))
                    continue
                r["embedding"] = emb
                r["embedding_dim"] = len(emb)
                r["vector_id"] = f"dpro_{r.get('item_id')}"
                out_f.write(json.dumps(r, ensure_ascii=False) + "\n")
                n += 1
                time.sleep(0.4)

    print(f"[embed] n_ok={n} n_failed={n_failed}")
    if failed_ids:
        print(f"  failed: {failed_ids[:10]}{'...' if len(failed_ids)>10 else ''}")
    print(f"  → {args.out}")
    return 0 if n_failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
