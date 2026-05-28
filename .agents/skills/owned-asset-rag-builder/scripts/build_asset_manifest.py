#!/usr/bin/env python3
"""Build a creative_asset ingestion manifest from owned asset files."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path


IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".avif"}
GIF_EXTENSIONS = {".gif"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".m4v"}
PDF_EXTENSIONS = {".pdf"}
TEXT_EXTENSIONS = {".md", ".txt", ".html", ".htm", ".json"}
SUPPORTED_EXTENSIONS = IMAGE_EXTENSIONS | GIF_EXTENSIONS | VIDEO_EXTENSIONS | PDF_EXTENSIONS | TEXT_EXTENSIONS


@dataclass(frozen=True)
class AssetRecord:
    asset_id_hint: str
    source_locator: str
    asset_type: str
    modality: str
    usage_hint: str
    reuse_permission: str
    best_for: list[str]
    text: str
    status: str
    missing_reason: str = ""


def main() -> int:
    parser = argparse.ArgumentParser(description="Build owned creative asset manifest and RAG input files.")
    parser.add_argument("--input", required=True, help="Asset file or directory to scan.")
    parser.add_argument("--project-slug", required=True)
    parser.add_argument("--reuse-permission", default="owned")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--project-id", default="<project_id>", help="Used only in generated ingest_commands.sh.")
    parser.add_argument("--product-id", default="<product_id>", help="Used only in generated ingest_commands.sh.")
    args = parser.parse_args()

    input_path = Path(args.input).expanduser().resolve()
    out_dir = Path(args.out_dir).expanduser().resolve()
    rag_inputs = out_dir / "rag_inputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    rag_inputs.mkdir(parents=True, exist_ok=True)

    records = [_record_for(path, args.project_slug, args.reuse_permission) for path in _iter_assets(input_path)]
    records = [record for record in records if record is not None]

    manifest = {
        "project_slug": args.project_slug,
        "input": str(input_path),
        "assets": [asdict(record) for record in records],
    }
    coverage = _coverage(records)

    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "coverage_report.json").write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _write_rag_inputs(records, rag_inputs)
    _write_ingest_commands(records, rag_inputs, out_dir / "ingest_commands.sh", args.project_id, args.product_id)

    print(f"Wrote {len(records)} assets to {out_dir}")
    print(f"Ready: {coverage['ready_count']} | Needs OCR/transcript: {coverage['needs_ocr_or_transcript_count']}")
    return 0


def _iter_assets(input_path: Path) -> list[Path]:
    if not input_path.exists():
        raise FileNotFoundError(input_path)
    if input_path.is_file():
        return [input_path] if _is_asset_file(input_path) else []
    return sorted(path for path in input_path.rglob("*") if _is_asset_file(path))


def _is_asset_file(path: Path) -> bool:
    if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
        return False
    sidecar_suffixes = (
        ".ocr.txt",
        ".transcript.txt",
        ".description.md",
        ".metadata.json",
    )
    return not path.name.endswith(sidecar_suffixes) and path.name not in {"manifest.json", "coverage_report.json"}


def _record_for(path: Path, project_slug: str, reuse_permission: str) -> AssetRecord | None:
    suffix = path.suffix.lower()
    asset_type = _asset_type(path)
    modality = _modality(path)
    text = _extract_existing_text(path)
    status = "ready" if text.strip() else "needs_ocr_or_transcript"
    missing_reason = "" if status == "ready" else f"No sidecar OCR/transcript/description text found for {path.name}."
    usage_hint = _usage_hint(asset_type)
    best_for = _best_for(asset_type)

    if suffix in TEXT_EXTENSIONS and path.name.endswith((".metadata.json", "manifest.json", "coverage_report.json")):
        return None

    return AssetRecord(
        asset_id_hint=f"{project_slug}-{_safe_slug(path.stem)}",
        source_locator=str(path),
        asset_type=asset_type,
        modality=modality,
        usage_hint=usage_hint,
        reuse_permission=reuse_permission,
        best_for=best_for,
        text=text.strip() or f"[needs OCR/transcript] {path.name}: {usage_hint}",
        status=status,
        missing_reason=missing_reason,
    )


def _asset_type(path: Path) -> str:
    name = path.name.lower()
    suffix = path.suffix.lower()
    if "logo" in name or "ロゴ" in name:
        return "logo"
    if "badge" in name or "award" in name or "バッジ" in name or "受賞" in name:
        return "badge"
    if "voice" in name or "review" in name or "testimonial" in name or "口コミ" in name:
        return "testimonial"
    if "authority" in name or "doctor" in name or "expert" in name or "権威" in name or "監修" in name:
        return "authority"
    if "compare" in name or "comparison" in name or "比較" in name:
        return "comparison"
    if "banner" in name or "バナー" in name:
        return "banner"
    if suffix in VIDEO_EXTENSIONS:
        return "video_ad"
    if suffix in PDF_EXTENSIONS:
        return "pdf"
    if suffix in IMAGE_EXTENSIONS | GIF_EXTENSIONS:
        return "product_image"
    return "document"


def _modality(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in IMAGE_EXTENSIONS or suffix in PDF_EXTENSIONS:
        return "image_ocr"
    if suffix in GIF_EXTENSIONS:
        return "gif_ocr"
    if suffix in VIDEO_EXTENSIONS:
        return "video_transcript"
    return "asset_description"


def _extract_existing_text(path: Path) -> str:
    suffix = path.suffix.lower()
    sidecars = [
        path.with_suffix(path.suffix + ".ocr.txt"),
        path.with_suffix(path.suffix + ".transcript.txt"),
        path.with_suffix(path.suffix + ".description.md"),
        path.with_suffix(".ocr.txt"),
        path.with_suffix(".transcript.txt"),
        path.with_suffix(".description.md"),
    ]
    parts = []
    if suffix in TEXT_EXTENSIONS and not path.name.endswith(".metadata.json"):
        parts.append(path.read_text(encoding="utf-8", errors="ignore"))
    for sidecar in sidecars:
        if sidecar.exists() and sidecar.is_file():
            parts.append(sidecar.read_text(encoding="utf-8", errors="ignore"))
    return "\n\n".join(part for part in parts if part.strip())


def _usage_hint(asset_type: str) -> str:
    hints = {
        "logo": "Use for brand recognition near the first view, header, footer, or CTA.",
        "badge": "Use near proof, authority, or CTA blocks to increase trust.",
        "testimonial": "Use as social proof in empathy, proof, and CTA repetition blocks.",
        "authority": "Use to support expert credibility, supervision, awards, or third-party proof.",
        "comparison": "Use in comparison or belief-shift blocks where alternatives are contrasted.",
        "banner": "Use as prior creative learning or visual direction, not as product proof by itself.",
        "video_ad": "Use transcript and on-screen copy as creative hook and pacing evidence.",
        "pdf": "Use as product, proof, sales material, or authority source depending on extracted text.",
        "product_image": "Use when explaining product mechanism, UI, offer, or tangible proof.",
    }
    return hints.get(asset_type, "Use when the asset supports proof, brand, authority, or visual explanation.")


def _best_for(asset_type: str) -> list[str]:
    mapping = {
        "logo": ["brand", "first_view", "cta"],
        "badge": ["authority", "proof", "cta"],
        "testimonial": ["proof", "empathy", "cta"],
        "authority": ["authority", "proof"],
        "comparison": ["comparison", "belief_shift"],
        "banner": ["hook", "key_visual", "learning"],
        "video_ad": ["hook", "sales_sequence", "learning"],
        "pdf": ["proof", "product_understanding", "authority"],
        "product_image": ["mechanism", "first_view", "comparison"],
    }
    return mapping.get(asset_type, ["brand", "proof"])


def _coverage(records: list[AssetRecord]) -> dict[str, object]:
    ready = [record for record in records if record.status == "ready"]
    missing = [record for record in records if record.status != "ready"]
    return {
        "total_count": len(records),
        "ready_count": len(ready),
        "needs_ocr_or_transcript_count": len(missing),
        "needs_ocr_or_transcript": [record.source_locator for record in missing],
        "gate_status": "pass" if records and not missing else "needs_media_text",
    }


def _write_rag_inputs(records: list[AssetRecord], rag_inputs: Path) -> None:
    for record in records:
        stem = _safe_slug(record.asset_id_hint)
        markdown = (
            f"# {record.asset_id_hint}\n\n"
            f"- asset_type: {record.asset_type}\n"
            f"- modality: {record.modality}\n"
            f"- source_locator: {record.source_locator}\n"
            f"- reuse_permission: {record.reuse_permission}\n"
            f"- usage_hint: {record.usage_hint}\n"
            f"- best_for: {', '.join(record.best_for)}\n"
            f"- status: {record.status}\n\n"
            "## Extracted Text\n\n"
            f"{record.text}\n"
        )
        metadata = {
            "asset_type": record.asset_type,
            "usage_hint": record.usage_hint,
            "reuse_permission": record.reuse_permission,
            "source_locator": record.source_locator,
            "file_path": record.source_locator,
            "best_for": record.best_for,
        }
        (rag_inputs / f"{stem}.md").write_text(markdown, encoding="utf-8")
        (rag_inputs / f"{stem}.metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_ingest_commands(
    records: list[AssetRecord],
    rag_inputs: Path,
    output_path: Path,
    project_id: str,
    product_id: str,
) -> None:
    lines = ["#!/usr/bin/env bash", "set -euo pipefail", ""]
    for record in records:
        stem = _safe_slug(record.asset_id_hint)
        lines.extend(
            [
                "uv run marag ingest_sources \\",
                f"  --project-id {project_id} \\",
                f"  --product-id {product_id} \\",
                f"  --path {rag_inputs / (stem + '.md')} \\",
                "  --domain creative_asset \\",
                f"  --modality {record.modality} \\",
                f"  --metadata-path {rag_inputs / (stem + '.metadata.json')}",
                "",
            ]
        )
    output_path.write_text("\n".join(lines), encoding="utf-8")
    output_path.chmod(0o755)


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", value.strip().lower()).strip("-")
    return slug or "asset"


if __name__ == "__main__":
    raise SystemExit(main())
