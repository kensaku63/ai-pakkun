#!/usr/bin/env python3
"""更新後の db4_v2_blocks.json から embeddings/article-ref-v2/ を再 embed。

対象：image_text が更新された image ブロック + 全 text/cta ブロック
モデル：gemini-embedding-2（3072次元、契約2準拠）

使い方:
    python3 reembed_articleref_v2.py \\
        --blocks source/db4_v2_blocks.json \\
        --out embeddings/article-ref-v2 \\
        --mode all  # all=全件、image-only=image ブロックのみ
"""
import argparse
import json
import os
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=FutureWarning)

EMBED_MODEL = "gemini-embedding-2"
DIM = 3072


def build_text_for_embedding(block):
    """ブロックから embedding 対象テキストを構築"""
    btype = block.get("block_type")
    if btype == "image":
        # image ブロックは画像内テキストを優先
        img_text = block.get("image_text", "").strip()
        if img_text and "（画像内テキスト無し）" not in img_text:
            return img_text
        # OCR でテキスト無しの場合は btob_converted を使う
        return block.get("btob_converted", "") or block.get("ref_block_content", "")
    else:
        # text/cta は ref_block_content を使う（demo-loop で使った構造踏襲）
        return block.get("ref_block_content", "") or block.get("btob_converted", "")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--blocks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", choices=["all", "image-only"], default="all")
    ap.add_argument("--sleep", type=float, default=0.4)
    ap.add_argument("--limit", type=int, default=None, help="件数制限（テスト用）")
    args = ap.parse_args()

    from google import genai
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

    blocks = json.load(open(args.blocks, encoding="utf-8"))

    if args.mode == "image-only":
        targets = [b for b in blocks if b.get("block_type") == "image"]
    else:
        targets = blocks

    if args.limit:
        targets = targets[: args.limit]

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    archive_dir = out_dir.parent / f"{out_dir.name}_pre-ocr-archive"

    print(f"=== Re-embed: {EMBED_MODEL}, dim={DIM} ===", file=sys.stderr)
    print(f"対象: {len(targets)}件 (mode={args.mode})", file=sys.stderr)

    ok = 0
    skipped = 0
    fail = 0

    for i, b in enumerate(targets, 1):
        vector_id = b.get("vector_id")
        block_no = b.get("block_no")
        if not vector_id:
            skipped += 1
            continue

        text = build_text_for_embedding(b)
        if not text or not text.strip():
            skipped += 1
            print(f"  [{i:3d}/{len(targets)}] {vector_id} SKIP (text empty)", file=sys.stderr)
            continue

        # 旧 vector をアーカイブ
        old_path = out_dir / f"{vector_id}.json"
        if old_path.exists():
            archive_dir.mkdir(parents=True, exist_ok=True)
            (archive_dir / f"{vector_id}.json").write_bytes(old_path.read_bytes())

        # 新 embedding
        try:
            resp = client.models.embed_content(
                model=EMBED_MODEL,
                contents=text,
            )
            # google-genai の response 構造: resp.embeddings[0].values
            emb = resp.embeddings[0].values
            data = {
                "vector_id": vector_id,
                "block_no": block_no,
                "text": text,
                "embedding": emb,
                "model": EMBED_MODEL,
                "dim": len(emb),
            }
            old_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            ok += 1
            preview = text.replace("\n", " ")[:50]
            print(f"  [{i:3d}/{len(targets)}] {vector_id} ok ({len(emb)}D) {preview}", file=sys.stderr)
        except Exception as e:
            fail += 1
            print(f"  [{i:3d}/{len(targets)}] {vector_id} FAIL: {str(e)[:120]}", file=sys.stderr)

        time.sleep(args.sleep)

    print(f"\n=== 完了 ===", file=sys.stderr)
    print(f"  ok      : {ok}件", file=sys.stderr)
    print(f"  skipped : {skipped}件", file=sys.stderr)
    print(f"  fail    : {fail}件", file=sys.stderr)
    print(f"  → {out_dir}", file=sys.stderr)


if __name__ == "__main__":
    main()
