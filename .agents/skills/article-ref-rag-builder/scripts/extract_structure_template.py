#!/usr/bin/env python3
"""extract_structure_template.py — blocks_with_ocr.json から block sequence pattern を抽出。

「同じ構造で別記事を起こせる」テンプレを生成:
- 各ブロックを (block_no, block_type, section, abstraction_level, transition_role, sl_elements_signature) に正規化
- 連続パターンを sequence として保存
- 抽象度ごとの分類

ピボット契約3：transition_role_taxonomy / abstraction_levels は YAML駆動。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml


# section → transition_role の自動推定マッピング（軽量推定。LLM 補完は別段階）
SECTION_TO_ROLE = {
    "FV": "不安喚起",
    "イントロ共感": "否定共感",
    "問題提起": "不安喚起",
    "解決策提示": "解決策提示",
    "権威・科学的根拠": "権威付け",
    "数字訴求": "数字訴求",
    "口コミ・社会証明": "社会的証明",
    "CTA": "CTA",
}


def infer_abstraction_level(block: dict) -> str:
    """block_type と content から concept_level を推定。"""
    content = (block.get("ref_block_content") or "") + " " + (block.get("image_text") or "")
    if any(k in content for k in ["人生", "理想", "世界観", "信じ"]):
        return "worldview-belief"
    if any(k in content for k in ["なぜ", "本当", "真実", "あなただけ"]):
        return "category-belief"
    return "function"


def signature_sl_elements(elements: list) -> str:
    """sl_elements の正規化シグネチャ"""
    return "+".join(sorted(elements)) if elements else ""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--blocks", required=True, type=Path,
                    help="blocks_with_ocr.json（既存パイプライン出力）")
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path,
                    help="templates/<slug>/structure.json")
    ap.add_argument("--slug", required=True)
    args = ap.parse_args(argv)

    presets = yaml.safe_load(args.presets.read_text(encoding="utf-8"))
    cfg = presets.get("structure_template", {})
    min_len = cfg.get("block_sequence_min_length", 8)

    blocks_data = json.loads(args.blocks.read_text(encoding="utf-8"))
    blocks = blocks_data["blocks"] if isinstance(blocks_data, dict) and "blocks" in blocks_data else blocks_data

    normalized = []
    for b in blocks:
        section = b.get("section", "未分類")
        role = SECTION_TO_ROLE.get(section, "未分類")
        normalized.append({
            "block_no": b.get("block_no"),
            "block_type": b.get("block_type"),
            "section": section,
            "transition_role": role,
            "abstraction_level": infer_abstraction_level(b),
            "sl_elements_signature": signature_sl_elements(b.get("sl_elements", [])),
            "has_image_text": bool(b.get("image_text") and b.get("image_text") != "（画像内テキスト無し）"),
        })

    # sequence pattern: section の transition_role を時系列で並べる
    sequence = [n["transition_role"] for n in normalized if n["transition_role"] != "未分類"]
    # 圧縮：連続同 role を1つに
    compressed = []
    for r in sequence:
        if not compressed or compressed[-1] != r:
            compressed.append(r)

    out = {
        "_meta": {
            "skill": "article-ref-rag-builder",
            "stage": "extract_structure_template",
            "slug": args.slug,
            "n_blocks": len(normalized),
            "sequence_length": len(compressed),
            "min_required_length": min_len,
            "degraded": [] if len(compressed) >= min_len else [f"sequence_too_short:{len(compressed)}<{min_len}"],
        },
        "structure_template": {
            "transition_sequence_compressed": compressed,
            "transition_sequence_full": sequence,
            "abstraction_distribution": {
                level: sum(1 for n in normalized if n["abstraction_level"] == level)
                for level in cfg.get("abstraction_levels", [])
            },
            "block_type_distribution": {
                bt: sum(1 for n in normalized if n["block_type"] == bt)
                for bt in set(n["block_type"] for n in normalized)
            },
            "image_text_coverage": sum(1 for n in normalized if n["has_image_text"]) / max(1, len(normalized)),
        },
        "normalized_blocks": normalized,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[structure] sequence_compressed: {' → '.join(compressed)}")
    print(f"  abstraction: {out['structure_template']['abstraction_distribution']}")
    print(f"  image_text_coverage: {out['structure_template']['image_text_coverage']:.0%}")
    print(f"  → {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
