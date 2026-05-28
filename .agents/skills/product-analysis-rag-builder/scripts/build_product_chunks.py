#!/usr/bin/env python3
"""build_product_chunks.py — taxonomy13.json から DB1 商品理解RAG schema 互換の chunks.json を組む。

DB1 schema（既存 step1_product_rag.py / Notion DB1 互換）:
  chunk_id, text, lp_section, sl_elements, target, concept_level, vector_id,
  vector_preview_first8 (← embed_chunks.py で後付け), source_url

加えて 2.0 の新スキーマ:
  axis (13軸のうちどれか), confidence, degraded_flag, block_refs

ピボット契約3: schema は presets.notion.property_mapping 経由で再利用、ハードコード if 文を書かない
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def derive_lp_section(evidence: dict, blocks: list[dict]) -> str:
    """evidence.block_refs から元ブロックの section / block_type を取り、lp_section を推定。"""
    block_refs = evidence.get("block_refs") or []
    if not block_refs:
        return "未指定"
    # 最初の参照ブロックの section を採用
    target_no = block_refs[0]
    for b in blocks:
        bn = b.get("block_no") or b.get("seq")
        if bn == target_no:
            return b.get("section") or b.get("block_type") or "未指定"
    return "未指定"


def build_chunks(slug: str, taxonomy: dict, blocks: list[dict], brief: dict,
                 degraded_rules: list[dict]) -> dict:
    chunks = []
    seq_counter = {}  # axis_id ごとの連番
    degraded_meta = list(taxonomy.get("_meta", {}).get("degraded", []))

    source_url = brief.get("source_url") or ""
    axes = taxonomy.get("axes", [])

    for ax in axes:
        ax_id = ax["id"]
        evidences = ax.get("evidence", [])
        if not evidences:
            # 軸が空 → degraded 検知
            for rule in degraded_rules:
                if rule["id"] == "authority_missing" and ax_id == "authority":
                    degraded_meta.append("authority_missing:0_chunks")
                if rule["id"] == "implicit_values_underfilled" and ax_id == "implicit_values":
                    degraded_meta.append(f"implicit_values_underfilled:0_chunks")
        for ev in evidences:
            seq_counter[ax_id] = seq_counter.get(ax_id, 0) + 1
            seq = seq_counter[ax_id]
            chunk_id = f"{slug}-{ax_id}-{seq:03d}"
            text = ev.get("text", "").strip()
            if not text:
                continue
            confidence = float(ev.get("confidence") or 0.5)
            lp_section = derive_lp_section(ev, blocks)
            chunks.append({
                "chunk_id": chunk_id,
                "text": text,
                "lp_section": lp_section,
                "sl_elements": ev.get("sl_elements") or [],
                "target": ev.get("target") or [],
                "concept_level": ev.get("concept_level") or "Lv.1機能",
                "vector_id": chunk_id,                  # vector_id == chunk_id 規約
                "source_url": source_url,
                "axis": ax_id,
                "axis_name": ax["name"],
                "confidence": round(confidence, 3),
                "degraded_flag": confidence < 0.6,
                "block_refs": ev.get("block_refs") or [],
            })

    # axis別カバー率の degraded 検知
    low_conf_axes = 0
    for ax in axes:
        ev = ax.get("evidence", [])
        if not ev:
            continue
        avg = sum(float(e.get("confidence") or 0) for e in ev) / len(ev)
        if avg < 0.6:
            low_conf_axes += 1
    if low_conf_axes >= 4:
        degraded_meta.append(f"low_confidence_axes:{low_conf_axes}_axes")

    return {
        "_meta": {
            "skill": "product-analysis-rag-builder",
            "stage": "build_product_chunks",
            "slug": slug,
            "n_chunks": len(chunks),
            "n_axes_with_chunks": sum(1 for ax in axes if ax.get("evidence")),
            "n_axes_total": len(axes),
            "degraded": degraded_meta,
            "source_url": source_url,
        },
        "chunks": chunks,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slug", required=True)
    ap.add_argument("--presets", required=True, type=Path)
    ap.add_argument("--taxonomy", required=True, type=Path)
    ap.add_argument("--blocks", required=True, type=Path)
    ap.add_argument("--brief", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)

    presets = load_yaml(args.presets)
    taxonomy = load_json(args.taxonomy)
    blocks_data = load_json(args.blocks)
    blocks = blocks_data["blocks"] if isinstance(blocks_data, dict) and "blocks" in blocks_data else blocks_data
    brief = load_json(args.brief)

    out = build_chunks(
        slug=args.slug,
        taxonomy=taxonomy,
        blocks=blocks,
        brief=brief,
        degraded_rules=presets.get("degraded_rules", []),
    )

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[build_product_chunks] n_chunks={out['_meta']['n_chunks']} axes_with={out['_meta']['n_axes_with_chunks']}/{out['_meta']['n_axes_total']}")
    if out['_meta']['degraded']:
        print(f"  degraded: {out['_meta']['degraded']}")
    print(f"  → {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
