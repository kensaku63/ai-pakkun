#!/usr/bin/env python3
"""lp-image-optimizer: 用途別プリセットによる画像圧縮。

ブロック定義JSONとpresets.yamlを参照し、各画像に最適なプリセットを選んでJPEG圧縮。
全画像一律圧縮による画質劣化事故（v3 FV事件）を防ぐ。

使い方:
    python3 compress.py \\
      --blocks <db4_blocks.json> \\
      --src <png_dir> \\
      --out <jpg_dir> \\
      --presets <presets.yaml> \\
      [--report <report.json>]
"""
import argparse
import json
import sys
from pathlib import Path
from PIL import Image

try:
    import yaml
except ImportError:
    print("ERROR: PyYAML not installed. Run: pip3 install PyYAML", file=sys.stderr)
    sys.exit(1)


def load_presets(path):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def select_preset(block, presets):
    """ブロック種別→プリセット名 を選択。"""
    no = block.get("block_no", "")
    section = block.get("section", "")
    salescopy = block.get("salescopy") or block.get("btob_converted") or ""

    # 1. block_no による上書き（最優先）
    overrides = presets.get("block_overrides", {})
    if no in overrides:
        return overrides[no]

    # 2. section ベースマッピング
    section_map = presets.get("section_to_preset", {})
    if section in section_map:
        candidate = section_map[section]
        # 「main」候補だが文字なしなら decoration へ降格
        if candidate == "main" and not block.get("has_text", True):
            return "decoration"
        return candidate

    # 3. salescopy長によるアイコン判定
    if len(salescopy) < 30 and salescopy.strip():
        return "icon"

    # 4. デフォルト
    return "decoration"


def check_source(img_path, preset, target_display_width=1080):
    """圧縮前チェック。元画像が表示幅の2倍以上あるか確認。"""
    img = Image.open(img_path)
    w, h = img.size
    long_edge = max(w, h)
    needed = target_display_width * 2
    warnings = []
    if long_edge < needed:
        warnings.append(
            f"  ⚠️  元画像長辺 {long_edge}px はデスクトップ表示幅({target_display_width}px)の2倍に不足。"
            f"アップスケール時に劣化する可能性。"
        )
    # 縦横比チェック
    aspect = h / w if w else 0
    if aspect > 1.2:
        orient = "縦長"
    elif aspect < 0.83:
        orient = "横長"
    else:
        orient = "正方"
    return img.size, orient, warnings


def compress_image(img_path, out_path, preset_def):
    """プリセットに従って圧縮。"""
    img = Image.open(img_path).convert("RGB")
    max_size = tuple(preset_def["max_size"])
    quality = preset_def["quality"]

    # アスペクト比保持リサイズ
    img.thumbnail(max_size, Image.LANCZOS)
    img.save(out_path, "JPEG", quality=quality, optimize=True)
    return img.size, out_path.stat().st_size


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--blocks", required=True, help="ブロック定義JSON")
    ap.add_argument("--src", required=True, help="元画像ディレクトリ（PNG）")
    ap.add_argument("--out", required=True, help="出力ディレクトリ（JPG）")
    ap.add_argument("--presets", required=True, help="presets.yaml")
    ap.add_argument("--report", help="圧縮レポートJSONの出力先（省略時 stdout のみ）")
    ap.add_argument("--display-width", type=int, default=1080, help="想定デスクトップ表示幅")
    args = ap.parse_args()

    blocks = json.load(open(args.blocks, encoding="utf-8"))
    presets = load_presets(args.presets)
    src_dir = Path(args.src)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 元画像ファイルマップ（block_no → ファイル）
    file_map = {}
    for f in src_dir.glob("*.png"):
        # ファイル名先頭のblock_noを推定（"068_dashboard_ui" → "068"）
        stem = f.stem
        if stem[:3].isdigit():
            file_map[stem[:3]] = f
        else:
            # FV など特殊
            file_map[stem] = f  # e.g. "fv_a"

    # 画像ブロックのみ処理
    image_blocks = [b for b in blocks if b.get("block_type") == "image"]

    report = []
    total_orig = 0
    total_comp = 0

    for b in image_blocks:
        no = b["block_no"]
        # FV (block_no=002) は3パターン (fv_a/b/c) を個別処理
        if no == "002":
            for letter in ("a", "b", "c"):
                key = f"fv_{letter}"
                if key not in file_map:
                    continue
                src = file_map[key]
                preset_name = "fv"
                preset_def = presets["fv"]
                out = out_dir / f"{key}.jpg"
                orig_size_px, orient, warnings = check_source(src, preset_def, args.display_width)
                new_size_px, new_bytes = compress_image(src, out, preset_def)
                orig_kb = src.stat().st_size // 1024
                new_kb = new_bytes // 1024
                total_orig += orig_kb
                total_comp += new_kb
                target_kb = preset_def.get("target_kb", 0)
                ok = new_kb <= target_kb * 1.3 if target_kb else True
                report.append({
                    "block_no": no, "image_id": key, "preset": preset_name,
                    "orig_size_px": orig_size_px, "new_size_px": new_size_px,
                    "orient": orient, "orig_kb": orig_kb, "new_kb": new_kb,
                    "target_kb": target_kb, "ok": ok, "warnings": warnings,
                })
                print(f"  {key}: {preset_name} {orig_kb}KB→{new_kb}KB "
                      f"({100-int(new_kb*100/orig_kb)}%削減) [{new_size_px[0]}×{new_size_px[1]}]")
            continue

        # 通常画像
        if no not in file_map:
            print(f"  ⚠️  block_no={no} の画像ファイルが見つからず - スキップ")
            continue
        src = file_map[no]
        preset_name = select_preset(b, presets)
        preset_def = presets[preset_name]
        out = out_dir / f"{src.stem}.jpg"
        orig_size_px, orient, warnings = check_source(src, preset_def, args.display_width)
        new_size_px, new_bytes = compress_image(src, out, preset_def)
        orig_kb = src.stat().st_size // 1024
        new_kb = new_bytes // 1024
        total_orig += orig_kb
        total_comp += new_kb
        target_kb = preset_def.get("target_kb", 0)
        ok = new_kb <= target_kb * 1.3 if target_kb else True
        report.append({
            "block_no": no, "image_id": src.stem, "preset": preset_name,
            "orig_size_px": orig_size_px, "new_size_px": new_size_px,
            "orient": orient, "orig_kb": orig_kb, "new_kb": new_kb,
            "target_kb": target_kb, "ok": ok, "warnings": warnings,
        })
        print(f"  {src.stem}: {preset_name} {orig_kb}KB→{new_kb}KB "
              f"({100-int(new_kb*100/orig_kb)}%削減) [{new_size_px[0]}×{new_size_px[1]}]"
              + (" ⚠️" if not ok else ""))
        for w in warnings:
            print(w)

    summary = {
        "total_images": len(report),
        "total_orig_kb": total_orig,
        "total_comp_kb": total_comp,
        "compression_ratio": (1 - total_comp / total_orig) if total_orig else 0,
    }
    print(f"\n=== Summary ===")
    print(f"  総画像数: {summary['total_images']}")
    print(f"  圧縮前: {summary['total_orig_kb']}KB")
    print(f"  圧縮後: {summary['total_comp_kb']}KB")
    print(f"  削減率: {summary['compression_ratio']*100:.1f}%")

    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as f:
            json.dump({"summary": summary, "items": report}, f, ensure_ascii=False, indent=2)
        print(f"  Report: {args.report}")


if __name__ == "__main__":
    main()
