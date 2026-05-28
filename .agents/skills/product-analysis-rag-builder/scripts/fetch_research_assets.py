#!/usr/bin/env python3
"""fetch_research_assets.py — research_brief.json に従って素材を取得。

- source_url（HTML）を curl で取得
- 既存 article-ref-rag-builder/scripts/{ref_image_fetcher,ref_image_ocr,...} 互換のパスに blocks_with_ocr を作る
- 公式LP・競合LP・PDF 等の追加素材は research_sources_selected に従って取得指示を生成

ピボット契約5（画像内テキストOCR必須）の遵守：画像/動画 OCR は必ず article-ref-rag-builder の
スクリプト群へ委譲する。本スクリプトはオーケストレーション層に専念し、OCR本体は呼ばない。
"""
from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path

import yaml


PROJECT_ROOT = Path.cwd()
ARTICLE_REF_SKILL = PROJECT_ROOT / "skills" / "article-ref-rag-builder" / "scripts"


def load_brief(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def load_presets(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def fetch_html(source_url: str, slug: str, source_preset: str) -> Path:
    """Squad beyond preview / generic-html / その他から HTML をダウンロード。

    article-ref-rag-builder の SKILL.md と同じ命名規則に揃える：
    assets/ref-articles/<slug>/html/raw.html
    """
    out_dir = PROJECT_ROOT / "assets" / "ref-articles" / slug / "html"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "raw.html"

    user_agent = "Mozilla/5.0 product-analysis-rag-builder/1.0"
    cmd = [
        "curl", "-sL",
        "-A", user_agent,
        "--max-time", "30",
        source_url,
        "-o", str(out_path),
    ]
    print(f"[fetch_html] {source_url} → {out_path}")
    subprocess.run(cmd, check=True)
    if not out_path.exists() or out_path.stat().st_size < 1000:
        raise RuntimeError(f"HTML 取得失敗 size={out_path.stat().st_size if out_path.exists() else 0}")
    return out_path


def emit_orchestration_plan(brief: dict, presets: dict) -> dict:
    """親 Claude が実行する OCR / Embedding 委譲手順を JSON で返す。

    本スクリプトは subprocess で article-ref-rag-builder のスクリプト群を順次実行する代わりに、
    実行手順を出力する（親 Claude が Bash で順次叩くか、scripts同士を import する形に）。
    """
    slug = brief["slug"]
    source_preset = brief.get("source_preset") or "generic-html"
    images_dir = PROJECT_ROOT / "assets" / "ref-articles" / slug / "images"
    mapping_path = PROJECT_ROOT / "source" / slug / "image_mapping.json"
    image_texts_path = PROJECT_ROOT / "source" / slug / "image_texts.json"
    blocks_path = PROJECT_ROOT / "source" / slug / "blocks.json"
    blocks_with_ocr_path = PROJECT_ROOT / "source" / slug / "blocks_with_ocr.json"

    plan = {
        "slug": slug,
        "source_preset": source_preset,
        "steps": [
            {
                "name": "extract_blocks_from_html",
                "cmd": [
                    "python3",
                    str(PROJECT_ROOT / ".agents/skills/article-ref-rag-builder/scripts/extract_blocks_from_html.py"),
                    "--html", str(PROJECT_ROOT / "assets/ref-articles" / slug / "html/raw.html"),
                    "--out", str(blocks_path),
                ],
                "fallback": "失敗時は手動で blocks_path に最低 [{block_no, block_type, content}] を埋める",
            },
            {
                "name": "fetch_images",
                "cmd": [
                    "python3",
                    str(ARTICLE_REF_SKILL / "fetch_images.py"),
                    "--html", str(PROJECT_ROOT / "assets/ref-articles" / slug / "html/raw.html"),
                    "--out", str(images_dir),
                    "--mapping", str(mapping_path),
                ],
            },
            {
                "name": "ocr_images",
                "cmd": [
                    "python3",
                    str(ARTICLE_REF_SKILL / "ocr_images.py"),
                    "--mapping", str(mapping_path),
                    "--out", str(image_texts_path),
                ],
                "depends_on_env": ["GEMINI_API_KEY"],
            },
            {
                "name": "update_blocks_with_ocr",
                "cmd": [
                    "python3",
                    str(ARTICLE_REF_SKILL / "update_blocks_with_ocr.py"),
                    "--blocks", str(blocks_path),
                    "--ocr", str(image_texts_path),
                    "--backup", str(PROJECT_ROOT / "source" / slug / "_archive" / "blocks_pre_ocr.json"),
                    "--mapping-out", str(PROJECT_ROOT / "source" / slug / "image_block_mapping.json"),
                ],
            },
        ],
        "outputs": {
            "blocks_with_ocr": str(blocks_with_ocr_path),
            "image_texts": str(image_texts_path),
            "blocks_raw": str(blocks_path),
        },
    }
    return plan


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", required=True, type=Path)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path,
                    help="orchestration plan JSON 出力先")
    ap.add_argument("--fetch-html", action="store_true",
                    help="curl で HTML を取得する（指定なしならスキップ）")
    args = ap.parse_args(argv)

    brief = load_brief(args.brief)
    presets = load_presets(args.presets)

    # 契約1 検証：research_sources_pending_confirm が true ならエラー
    if brief.get("research_sources_pending_confirm", True):
        print("[ASSERT FAIL] research_sources_pending_confirm=True のまま。", file=sys.stderr)
        print("  AskUserQuestion で素材を確認後、brief.research_sources_pending_confirm=False にしてから再実行。", file=sys.stderr)
        return 2

    slug = brief["slug"]
    print(f"[fetch_research_assets] slug={slug}")
    print(f"  selected={brief.get('research_sources_selected')}")

    # HTML 取得
    if args.fetch_html and brief.get("source_url"):
        fetch_html(brief["source_url"], slug, brief.get("source_preset", "generic-html"))

    # 委譲手順を生成
    plan = emit_orchestration_plan(brief, presets)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"  orchestration_plan → {args.out}")
    print()
    print("NEXT (親 Claude):")
    print("  plan.steps を順次 Bash で実行（各 cmd を Bash tool で叩く）")
    print("  完了後 blocks_with_ocr.json を extract_taxonomy13.py の input にする")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
