#!/usr/bin/env python3
"""OCR結果を db4_v2_blocks.json に統合。

51 image ブロックに seq 順で OCR テキストをマップ：
- ref_block_content を OCR結果で置換（旧「灰色プレースホルダー」を上書き）
- image_text 新フィールドに生OCR保持
- バックアップを source/_archive/ に作成

仮定：HTML内の画像出現順 = db4_v2_blocks.json の image ブロックの block_no 順。
不整合があれば後で手動修正可能（image_text フィールドで OCR 内容を確認できる）。

使い方:
    python3 update_blocks_with_ocr.py \\
        --blocks source/db4_v2_blocks.json \\
        --ocr source/ref_image_texts.json \\
        --backup source/_archive/db4_v2_blocks_pre-ocr-2026-04-30.json
"""
import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--blocks", required=True, help="db4_v2_blocks.json")
    ap.add_argument("--ocr", required=True, help="ref_image_texts.json")
    ap.add_argument("--backup", required=True, help="バックアップ先パス")
    ap.add_argument("--mapping-out", default="source/ref_image_block_mapping.json",
                    help="block_no ↔ seq_no 対応表の出力先")
    args = ap.parse_args()

    blocks = json.load(open(args.blocks, encoding="utf-8"))
    ocr_results = json.load(open(args.ocr, encoding="utf-8"))

    # OCR を seq_no で索引化
    ocr_by_seq = {r["seq_no"]: r for r in ocr_results}

    # block_type='image' を block_no 順で抽出
    image_blocks = [b for b in blocks if b.get("block_type") == "image"]
    image_blocks_sorted = sorted(image_blocks, key=lambda b: int(b["block_no"]))

    print(f"image ブロック: {len(image_blocks_sorted)}件", file=sys.stderr)
    print(f"OCR 結果   : {len(ocr_results)}件", file=sys.stderr)
    print(f"→ 先頭 {len(image_blocks_sorted)} 件を順序マッピング", file=sys.stderr)

    # バックアップ
    Path(args.backup).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(args.blocks, args.backup)
    print(f"バックアップ → {args.backup}", file=sys.stderr)

    # マッピングと統合
    mapping = []
    for i, b in enumerate(image_blocks_sorted, start=1):
        seq = i  # seq_no=1 が最初の image ブロック（block_no=002）に対応
        ocr = ocr_by_seq.get(seq)
        block_no = b["block_no"]

        if not ocr:
            mapping.append({
                "block_no": block_no, "seq_no": seq,
                "status": "no_ocr_data", "ocr_chars": 0
            })
            b["image_text"] = ""
            continue

        ocr_text = ocr.get("ocr_text", "")
        ocr_status = ocr.get("ocr_status", "unknown")

        # ref_block_content を OCR結果で置換（旧「灰色プレースホルダー」を上書き）
        b["image_text"] = ocr_text
        b["image_local_path"] = ocr.get("local_path", "")
        b["image_url"] = ocr.get("url", "")
        b["ocr_status"] = ocr_status
        b["ocr_model"] = "gemini-3-pro-preview"
        b["ocr_date"] = str(date.today())

        if ocr_status == "ok" and ocr_text:
            # 中身があるなら ref_block_content を OCR で置換（プレースホルダー上書き）
            old_content = b.get("ref_block_content", "")
            b["ref_block_content"] = ocr_text
            b["ref_block_content_legacy"] = old_content  # 旧値保持
        # no_text/fail は ref_block_content を変えない

        mapping.append({
            "block_no": block_no, "seq_no": seq,
            "status": ocr_status, "ocr_chars": len(ocr_text)
        })

    # 保存
    Path(args.blocks).write_text(
        json.dumps(blocks, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )
    Path(args.mapping_out).write_text(
        json.dumps(mapping, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

    # サマリ
    ok = sum(1 for m in mapping if m["status"] == "ok")
    no_text = sum(1 for m in mapping if m["status"] == "no_text")
    fail = sum(1 for m in mapping if m["status"] in ("fail", "no_ocr_data"))
    print(f"\n=== 統合完了 ===", file=sys.stderr)
    print(f"  ok      : {ok}件（ref_block_content 置換済）", file=sys.stderr)
    print(f"  no_text : {no_text}件（画像内テキスト無し・ref_block_content 維持）", file=sys.stderr)
    print(f"  fail    : {fail}件", file=sys.stderr)
    print(f"  blocks  → {args.blocks}", file=sys.stderr)
    print(f"  mapping → {args.mapping_out}", file=sys.stderr)


if __name__ == "__main__":
    main()
