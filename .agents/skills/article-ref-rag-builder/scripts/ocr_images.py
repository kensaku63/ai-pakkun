#!/usr/bin/env python3
"""Gemini Vision で参考記事画像を一括OCR。

ピボット契約2に従い、モデル名は1箇所固定（環境変数オーバーライド禁止）。
ピボット契約4（Image2プロンプト指針）に従い、日本語プロンプト・コンテキスト含む。

使い方:
    python3 ref_image_ocr.py \\
        --mapping source/ref_image_mapping.json \\
        --out source/ref_image_texts.json
"""
import argparse
import json
import os
import sys
import time
import warnings
from pathlib import Path

# noisy warning 抑制
warnings.filterwarnings("ignore", category=FutureWarning)

# モデル固定（最新APIモデル契約2準拠）
MODEL_VISION = "gemini-3-pro-preview"

# 画像内テキスト抽出プロンプト（日本語・コンテキスト・意図含む。指針4準拠）
PROMPT = """この画像は、BtoB SaaS（AI営業エージェント）の記事LPに移植する参考素材です。
記事LP（ブリッジLP）では、画像内のテキストも重要なセールスライティング要素なので、取りこぼし禁止。

【抽出する情報】
- メインコピー・サブコピー（キャッチ）
- 商品名・サービス名・ブランド名
- 説明文・本文
- 数字訴求（◯◯%、◯◯円、◯万人 など）
- ボタン文言・CTA
- 注釈・小さい文字（※印付き含む）
- 図表内のラベル・凡例・軸ラベル

【出力ルール】
- 前置きや説明は **書かない**。抽出テキスト本体だけを出力する
- 上から下、左から右の自然な読み順で、改行を保持
- 強調・記号は可能な限り再現
- 文字が一切ない場合（人物写真のみ・装飾のみ）：単に「（画像内テキスト無し）」とだけ出力

【禁止】
- 意訳・要約・推測
- 「画像には〜が書かれています」のような説明文
"""


def ocr_image(client, image_path):
    """1画像をOCR。失敗時は (None, error_str) を返す"""
    from google.genai import types

    try:
        img_bytes = Path(image_path).read_bytes()
        # 拡張子から MIME type 推定
        ext = Path(image_path).suffix.lower().lstrip(".")
        mime_map = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png",
                    "gif": "image/gif", "webp": "image/webp"}
        mime = mime_map.get(ext, "image/jpeg")

        resp = client.models.generate_content(
            model=MODEL_VISION,
            contents=[
                types.Part.from_bytes(data=img_bytes, mime_type=mime),
                PROMPT,
            ],
        )
        return resp.text.strip(), None
    except Exception as e:
        return None, str(e)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mapping", required=True, help="ref_image_mapping.json（fetcherの出力）")
    ap.add_argument("--out", required=True, help="OCR結果JSON出力先")
    ap.add_argument("--limit", type=int, default=None, help="件数制限（テスト用）")
    ap.add_argument("--sleep", type=float, default=0.8, help="API呼び出し間隔（秒）")
    args = ap.parse_args()

    # google-genai 遅延 import（モジュール単位で警告を抑える）
    from google import genai
    client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY"))

    mapping = json.load(open(args.mapping, encoding="utf-8"))
    targets = [m for m in mapping if m.get("status") == "ok"]
    if args.limit:
        targets = targets[: args.limit]

    print(f"=== Gemini Vision OCR: {MODEL_VISION} ===", file=sys.stderr)
    print(f"対象: {len(targets)}件", file=sys.stderr)

    results = []
    ok = 0
    no_text = 0
    fail = 0
    for i, m in enumerate(targets, 1):
        seq_no = m["seq_no"]
        path = m["local_path"]

        text, err = ocr_image(client, path)
        if err:
            results.append({**m, "ocr_text": "", "ocr_status": "fail", "ocr_error": err})
            fail += 1
            print(f"  [{i:3d}/{len(targets)}] seq_{seq_no:03d} FAIL: {err[:100]}", file=sys.stderr)
        else:
            no_text_marker = "（画像内テキスト無し）" in text and len(text) < 30
            results.append({
                **m,
                "ocr_text": text,
                "ocr_status": "no_text" if no_text_marker else "ok",
                "ocr_chars": len(text),
                "ocr_error": "",
            })
            if no_text_marker:
                no_text += 1
                print(f"  [{i:3d}/{len(targets)}] seq_{seq_no:03d} no_text", file=sys.stderr)
            else:
                ok += 1
                preview = text.replace("\n", " ")[:60]
                print(f"  [{i:3d}/{len(targets)}] seq_{seq_no:03d} ok ({len(text)}字) {preview}", file=sys.stderr)

        time.sleep(args.sleep)

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n=== 完了 ===", file=sys.stderr)
    print(f"  ok       : {ok}件", file=sys.stderr)
    print(f"  no_text  : {no_text}件（人物写真・装飾のみ）", file=sys.stderr)
    print(f"  fail     : {fail}件", file=sys.stderr)
    print(f"  → {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
