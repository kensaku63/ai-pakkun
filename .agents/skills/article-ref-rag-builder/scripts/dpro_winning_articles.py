#!/usr/bin/env python3
"""dpro_winning_articles.py — DPro `read_transition_url_text_content` で売れ記事の HTML+OCR を取得。

phase=plan: MCP 呼び出し計画を出力（親 Claude が発火）
phase=ingest: 親が保存した raw を blocks 形式に変換し、article-ref-rag-builder の既存パイプに繋ぐ
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def emit_plan(slug: str, item_id: str, transition_url: str, out: Path) -> int:
    plan = {
        "skill": "article-ref-rag-builder",
        "stage": "dpro_winning_articles_plan",
        "slug": slug,
        "item_id": item_id,
        "transition_url": transition_url,
        "queries": [
            {
                "step": "fetch_text_content",
                "tool": "mcp__<redacted_uuid>__read_transition_url_text_content_api_v1_transition_urls",
                "params": {"transition_url": transition_url},
                "purpose": "HTML本文 + 画像内OCRテキストの一括取得",
            },
            {
                "step": "fetch_sections",
                "tool": "mcp__<redacted_uuid>__read_transition_url_sections_api_v1_transition_urls_sect",
                "params": {"transition_url": transition_url},
                "purpose": "セクション別 (FV/PROBLEM/MECHANISM/AUTHORITY/OFFER) メトリクス取得",
            },
        ],
        "save_to": {
            "raw_text": f"source/{slug}/dpro_winning_{item_id}_raw.json",
            "sections": f"source/{slug}/dpro_winning_{item_id}_sections.json",
        },
        "next": (
            "親 Claude:\n"
            "  1. 各 query を MCP で実行し save_to に保存\n"
            "  2. dpro_winning_articles.py --phase ingest で blocks_with_ocr.json 形式に変換"
        ),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[dpro_winning plan] item_id={item_id} url={transition_url}")
    print(f"  → {out}")
    return 0


def ingest(slug: str, raw_text_path: Path, sections_path: Path, out: Path) -> int:
    """raw text + sections を blocks_with_ocr.json 形式に変換。
    既存 article-ref-rag-builder の embed_blocks.py に繋ぐ。"""
    if not raw_text_path.exists():
        print(f"[ASSERT FAIL] raw_text_path not found: {raw_text_path}", file=sys.stderr)
        return 2

    raw = json.loads(raw_text_path.read_text(encoding="utf-8"))
    sections = json.loads(sections_path.read_text(encoding="utf-8")) if sections_path and sections_path.exists() else {}

    # raw が text_content の場合：1ブロック=1段落として分割
    text_content = raw.get("text_content") or raw.get("html_text") or ""
    paragraphs = [p.strip() for p in text_content.split("\n") if p.strip()]

    blocks = []
    for i, p in enumerate(paragraphs, start=1):
        blocks.append({
            "block_no": f"{i:03d}",
            "block_type": "text",
            "section": "未分類",
            "ref_block_content": p,
            "image_url": "",
            "video_url": "",
            "vector_id": f"{slug}-dpro-{i:03d}",
            "sl_elements": [],
        })

    # sections がある場合は section メトリクスを meta に保存
    out_data = {
        "_meta": {
            "skill": "article-ref-rag-builder",
            "stage": "dpro_winning_articles_ingest",
            "slug": slug,
            "n_blocks": len(blocks),
            "sections_metadata": sections,
        },
        "blocks": blocks,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(out_data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[dpro_winning ingest] n_blocks={len(blocks)} → {out}")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--phase", choices=["plan", "ingest"], required=True)
    ap.add_argument("--item-id", help="phase=plan のとき必要")
    ap.add_argument("--transition-url", help="phase=plan のとき必要")
    ap.add_argument("--raw-text", type=Path, help="phase=ingest のとき必要")
    ap.add_argument("--sections", type=Path, help="phase=ingest で sections JSON")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)

    if args.phase == "plan":
        if not args.item_id or not args.transition_url:
            print("[ASSERT FAIL] --item-id と --transition-url が必要", file=sys.stderr)
            return 2
        return emit_plan(args.slug, args.item_id, args.transition_url, args.out)
    else:
        if not args.raw_text:
            print("[ASSERT FAIL] --raw-text が必要", file=sys.stderr)
            return 2
        return ingest(args.slug, args.raw_text, args.sections, args.out)


if __name__ == "__main__":
    raise SystemExit(main())
