#!/usr/bin/env python3
"""参考記事HTMLから data-src を抽出して画像を一括ダウンロード。

使い方:
    python3 ref_image_fetcher.py \\
        --html assets/ref-articles/v2/html/shintyou_raw.html \\
        --out  assets/ref-articles/v2/images \\
        --mapping source/ref_image_mapping.json
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path
from urllib.request import urlopen, Request


def extract_image_urls(html_text):
    """img タグの data-src 属性を出現順に抽出（lazy.png は除外）"""
    # data-src の値を全件取る
    pattern = re.compile(r'<img[^>]*?data-src="([^"]+)"', re.IGNORECASE)
    urls = pattern.findall(html_text)
    # 重複は出現順を保ったまま除去（dict.fromkeys）
    seen = []
    seq_index = []
    for i, u in enumerate(urls):
        if u not in seen:
            seen.append(u)
            seq_index.append((i, u))
    return seq_index


def get_extension(url):
    """URL から拡張子推定"""
    m = re.search(r"\.(jpg|jpeg|png|gif|webp)(?:\?|$)", url, re.IGNORECASE)
    return m.group(1).lower() if m else "jpg"


def download(url, dest, timeout=30):
    """URL から画像をダウンロード"""
    req = Request(url, headers={"User-Agent": "Mozilla/5.0 ref-image-fetcher/1.0"})
    with urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    dest.write_bytes(data)
    return len(data)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--html", required=True)
    ap.add_argument("--out", required=True, help="画像保存ディレクトリ")
    ap.add_argument("--mapping", required=True, help="seq_no → URL のマッピングJSON")
    ap.add_argument("--limit", type=int, default=None, help="件数制限（テスト用）")
    args = ap.parse_args()

    html = Path(args.html).read_text(encoding="utf-8")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    image_urls = extract_image_urls(html)
    print(f"抽出: {len(image_urls)}件 ユニーク画像URL", file=sys.stderr)

    if args.limit:
        image_urls = image_urls[: args.limit]

    mapping = []
    fail_count = 0
    for seq, (orig_idx, url) in enumerate(image_urls, 1):
        ext = get_extension(url)
        filename = f"ref_v2_seq_{seq:03d}.{ext}"
        dest = out_dir / filename
        try:
            size = download(url, dest)
            print(f"  [{seq:03d}/{len(image_urls)}] {filename} ({size//1024}KB) ← {url[:80]}", file=sys.stderr)
            mapping.append({
                "seq_no": seq,
                "orig_html_index": orig_idx,
                "url": url,
                "local_path": str(dest.relative_to(Path.cwd())) if dest.is_relative_to(Path.cwd()) else str(dest),
                "size_bytes": size,
                "status": "ok",
            })
        except Exception as e:
            print(f"  [{seq:03d}] FAIL: {e}", file=sys.stderr)
            fail_count += 1
            mapping.append({
                "seq_no": seq,
                "orig_html_index": orig_idx,
                "url": url,
                "local_path": "",
                "size_bytes": 0,
                "status": "fail",
                "error": str(e),
            })
        time.sleep(0.3)  # レート制限配慮

    Path(args.mapping).parent.mkdir(parents=True, exist_ok=True)
    Path(args.mapping).write_text(json.dumps(mapping, ensure_ascii=False, indent=2), encoding="utf-8")
    ok = sum(1 for m in mapping if m["status"] == "ok")
    print(f"\n完了: 成功 {ok}件 / 失敗 {fail_count}件 / 合計 {len(mapping)}件", file=sys.stderr)
    print(f"mapping → {args.mapping}", file=sys.stderr)


if __name__ == "__main__":
    main()
