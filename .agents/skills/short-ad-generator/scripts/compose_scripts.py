#!/usr/bin/env python3
"""Compose short-ad scripts, shotlist, Remotion props, captions, and draft QA files."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-").lower()
    return slug[:64] or "short-ad"


def short_hash(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return hashlib.sha1(raw).hexdigest()[:10]


def load_optional_json(path: Path | None, fallback: Any) -> Any:
    if not path:
        return fallback
    if not path.exists():
        return fallback
    return load_json(path)


def select_hooks(templates: dict[str, Any], n: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    hooks = templates["hook_taxonomy"]
    rules = templates["n_pattern_rules"]
    selected: list[dict[str, Any]] = []
    used_ids: set[str] = set()
    used_dimensions: set[str] = set()
    last_dimension = ""
    for hook in hooks:
        if len(selected) >= n:
            break
        if rules.get("forbid_duplicate_hook_id", True) and hook["id"] in used_ids:
            continue
        if rules.get("forbid_same_dimension_consecutive", True) and hook["dimension"] == last_dimension:
            continue
        selected.append(hook)
        used_ids.add(hook["id"])
        used_dimensions.add(hook["dimension"])
        last_dimension = hook["dimension"]

    if len(selected) < n:
        for hook in hooks:
            if len(selected) >= n:
                break
            if hook["id"] not in used_ids:
                selected.append(hook)
                used_ids.add(hook["id"])
                used_dimensions.add(hook["dimension"])

    diagnostics = {
        "covered_dimensions": sorted(used_dimensions),
        "covered_dimensions_count": len(used_dimensions),
        "min_dimensions_required": rules.get("min_dimensions_used", 3),
        "degraded": len(used_dimensions) < rules.get("min_dimensions_used", 3),
    }
    return selected, diagnostics


def scene_ranges(length_sec: int, templates: dict[str, Any]) -> list[tuple[dict[str, Any], float, float]]:
    ranges = []
    for spec in templates["scene_templates"]:
        start_ratio, end_ratio = spec["time_ratio"]
        start = round(length_sec * float(start_ratio), 2)
        end = round(length_sec * float(end_ratio), 2)
        ranges.append((spec, start, end))
    return ranges


def clamp_text(text: str, max_chars: int) -> str:
    text = " ".join(str(text).split())
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1] + "…"


def strategy_value(brief: dict[str, Any], key: str, fallback: str) -> str:
    value = brief.get(key)
    if isinstance(value, list):
        return "、".join(str(item) for item in value if item)
    if isinstance(value, dict):
        return "、".join(f"{k}:{v}" for k, v in value.items() if v)
    return str(value or fallback)


def build_scenes(
    brief: dict[str, Any],
    hook: dict[str, Any],
    length_sec: int,
    templates: dict[str, Any],
    dpro_refs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    product_name = strategy_value(brief, "product_name", brief.get("product_id", "この商品"))
    existing = strategy_value(brief, "existing_belief", "今のやり方で何とかするしかない")
    new_belief = strategy_value(brief, "new_belief", "選び方を変えれば、次の一手はもっと軽くなる")
    core = strategy_value(brief, "core_message", f"{product_name}で迷いを行動に変える")
    proof = strategy_value(brief, "required_proof", "根拠は商品RAGと自社素材で確認する")
    cta = strategy_value(brief, "cta_label", "詳しく見る")
    demand = strategy_value(brief, "priority_demand", "今すぐ解決したい悩み")
    dimension_lines = {
        "pain": {
            "pain_context": f"{demand}を、今日も先送りしていませんか。",
            "belief_shift": "原因を一言で捉えると、次の行動は軽くなります。",
            "proof": f"{product_name}は、その迷いを整理するための選択肢です。",
        },
        "cognition": {
            "pain_context": f"「{existing}」という前提が、判断を止めています。",
            "belief_shift": f"見る順番を変えると「{new_belief}」に変わります。",
            "proof": f"{core}。根拠は商品理解と自社素材で確認します。",
        },
        "proof": {
            "pain_context": "雰囲気ではなく、先に確認すべき根拠があります。",
            "belief_shift": "納得できる材料から見ると、不安は小さくなります。",
            "proof": f"{proof}。証拠を見てから判断してください。",
        },
        "urgency": {
            "pain_context": "後回しのたびに、比較と迷いの時間が増えます。",
            "belief_shift": "今決めるべきことを絞れば、動き出せます。",
            "proof": f"{core}。まず判断軸を短くします。",
        },
        "aspiration": {
            "pain_context": "選べない時間の先にも、変えたい毎日があります。",
            "belief_shift": f"目指す状態は「{new_belief}」です。",
            "proof": f"{product_name}で、次の場面を具体化します。",
        },
        "economics": {
            "pain_context": "見えないコストは、お金より先に時間を奪います。",
            "belief_shift": "迷い続ける損を、判断軸で減らします。",
            "proof": f"{core}。無駄な比較を減らす設計です。",
        },
        "relation": {
            "pain_context": "同じ状況の人も、最初はそこで迷っていました。",
            "belief_shift": "自分だけの悩みではないと分かると、選び方が変わります。",
            "proof": f"{product_name}は、迷いを言語化して進めます。",
        },
        "clarity": {
            "pain_context": "選択肢が多いほど、最初の一歩は重くなります。",
            "belief_shift": "道順をひとつにすると、次に見るものが決まります。",
            "proof": f"{core}。迷う順番を整理します。",
        },
    }
    selected_lines = dimension_lines.get(hook.get("dimension"), dimension_lines["pain"])

    scene_text = {
        "hook": hook["opening_line"],
        "pain_context": selected_lines["pain_context"],
        "belief_shift": selected_lines["belief_shift"],
        "proof": selected_lines["proof"],
        "cta": f"{cta}",
    }
    visual_intent = {
        "hook": "Native vertical opening, face or hands close-up, fast pattern interrupt.",
        "pain_context": "Show the current stuck situation without overproduced advertising feel.",
        "belief_shift": "Show the moment the old belief flips into a new choice.",
        "proof": "Show product, UI, authority, or mechanism evidence from owned assets when available.",
        "cta": "Simple end card with brand, CTA, and LP transition intent inside safe zone.",
    }
    scenes = []
    for spec, start, end in scene_ranges(length_sec, templates):
        scene_id = spec["id"]
        text = clamp_text(scene_text[scene_id], int(spec["text_max_chars"]))
        scenes.append(
            {
                "scene_id": scene_id,
                "time_range": [start, end],
                "sales_role": spec["sales_role"],
                "spoken_line": scene_text[scene_id],
                "on_screen_text": text,
                "visual_intent": visual_intent[scene_id],
                "asset_refs": [],
                "proof_refs": [] if scene_id != "proof" else list(brief.get("owned_evidence_refs", [])),
                "dpro_refs": dpro_refs if scene_id in {"hook", "pain_context"} else [],
                "cta_role": "primary" if scene_id == "cta" else "none",
            }
        )
    return scenes


def srt_timestamp(seconds: float) -> str:
    whole = int(seconds)
    millis = int(round((seconds - whole) * 1000))
    hours = whole // 3600
    minutes = (whole % 3600) // 60
    secs = whole % 60
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def compose_srt(scenes: list[dict[str, Any]]) -> str:
    blocks = []
    for index, scene in enumerate(scenes, start=1):
        start, end = scene["time_range"]
        blocks.append(
            f"{index}\n{srt_timestamp(float(start))} --> {srt_timestamp(float(end))}\n{scene['spoken_line']}\n"
        )
    return "\n".join(blocks)


def dpro_reference_pool(dpro_patterns: Any) -> list[dict[str, Any]]:
    if isinstance(dpro_patterns, dict):
        candidates = dpro_patterns.get("patterns") or dpro_patterns.get("items") or dpro_patterns.get("dpro_refs") or []
    elif isinstance(dpro_patterns, list):
        candidates = dpro_patterns
    else:
        candidates = []
    refs = []
    for item in candidates[:12]:
        if not isinstance(item, dict):
            continue
        refs.append(
            {
                "item_id": item.get("item_id") or item.get("id") or item.get("chunk_id", ""),
                "app_name": item.get("app_name", ""),
                "transition_url": item.get("transition_url", ""),
                "usage": "structure_reference_only",
            }
        )
    return refs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--brief", required=True, type=Path)
    parser.add_argument("--templates", required=True, type=Path)
    parser.add_argument("--dpro-patterns", type=Path)
    parser.add_argument("--out-dir", required=True, type=Path)
    args = parser.parse_args(argv)

    templates = load_yaml(args.templates)
    brief = load_json(args.brief)
    dpro_patterns = load_optional_json(args.dpro_patterns, {})
    dpro_refs = dpro_reference_pool(dpro_patterns)

    n = int(brief.get("pattern_count_n") or templates["defaults"]["pattern_count_n"])
    length_sec = int(brief.get("length_sec") or templates["defaults"]["length_sec"])
    platforms = brief.get("platform_targets") or templates["defaults"]["platform_targets"]
    hooks, hook_diagnostics = select_hooks(templates, n)
    run_id = brief.get("run_id") or f"run-{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{short_hash(brief)}"

    out_dir = args.out_dir
    captions_dir = out_dir / "captions"
    videos_dir = out_dir / "videos"
    captions_dir.mkdir(parents=True, exist_ok=True)
    videos_dir.mkdir(parents=True, exist_ok=True)

    patterns = []
    shotlist = []
    for index, hook in enumerate(hooks, start=1):
        target_platform = platforms[(index - 1) % len(platforms)]
        scenes = build_scenes(brief, hook, length_sec, templates, dpro_refs[:3])
        pattern = {
            "pattern_id": index,
            "hook_id": hook["id"],
            "hook_label": hook["label"],
            "dimension": hook["dimension"],
            "target_platform": target_platform,
            "target_length_sec": length_sec,
            "dpro_refs": dpro_refs[:3],
            "owned_evidence_refs": brief.get("owned_evidence_refs", []),
            "scenes": scenes,
        }
        patterns.append(pattern)
        shotlist.append(
            {
                "pattern_id": index,
                "platform": target_platform,
                "hook": hook["label"],
                "shots": [
                    {
                        "time_range": scene["time_range"],
                        "scene_id": scene["scene_id"],
                        "visual_intent": scene["visual_intent"],
                        "on_screen_text": scene["on_screen_text"],
                    }
                    for scene in scenes
                ],
            }
        )
        write_text(captions_dir / f"pattern-{index}.srt", compose_srt(scenes))

    scripts = {
        "project_id": brief["project_id"],
        "product_id": brief["product_id"],
        "objective": brief["objective"],
        "lp_url": brief["lp_url"],
        "language": brief.get("language", templates["defaults"]["language"]),
        "run_id": run_id,
        "patterns": patterns,
        "dpro_proxy_disclaimer": templates["dpro_proxy_policy"]["disclaimer"],
    }
    safe_zones = {
        key: value["safe_zone"]
        for key, value in templates["platform_profiles"].items()
        if key in platforms
    }
    remotion_props = {
        "compositionId": "ShortAdComposite",
        "width": int(templates["defaults"]["width"]),
        "height": int(templates["defaults"]["height"]),
        "fps": int(templates["defaults"]["fps"]),
        "durationInFrames": length_sec * int(templates["defaults"]["fps"]),
        "patterns": patterns,
        "safeZonesByPlatform": safe_zones,
        "renderNotes": [
            "Render all important Japanese text in Remotion, not inside generated video pixels.",
            "Keep CTA and captions inside platform safe zones.",
        ],
    }
    asset_manifest = {
        "run_id": run_id,
        "generation_mode": brief.get("generation_mode", templates["defaults"]["generation_mode"]),
        "assets": [],
        "required_before_final": [
            "Record GPT Image/Sora prompts and job ids if generated assets are added.",
            "Record owned/official asset reuse permission before rendering.",
        ],
    }
    qa_report = {
        "spec_gate": {"status": "not_run", "reason": "MP4 render not yet inspected."},
        "safe_zone_gate": {"status": "not_run", "reason": "Text boxes must be checked in rendered frames."},
        "ocr_caption_gate": {"status": "not_run", "reason": "Representative frame OCR not yet run."},
        "claim_evidence_gate": {"status": "warn", "reason": "Draft scenes created; proof refs must be confirmed before production."},
        "dpro_misuse_gate": {"status": "pass", "reason": "DPro refs are marked structure_reference_only."},
        "copy_similarity_gate": {"status": "not_run", "reason": "Run validate_outputs.py after editing scripts."},
        "hook_diversity_gate": {
            "status": "pass" if not hook_diagnostics["degraded"] else "warn",
            "reason": hook_diagnostics,
        },
        "audio_rights_gate": {"status": "warn", "reason": brief.get("brand_policy", {}).get("audio_rights", "Confirm original or licensed audio.")},
        "final_status": "draft_ready_for_render",
    }
    strategy_brief = "\n".join(
        [
            "# Short Ad Strategy Brief",
            "",
            f"- Project: {brief['project_id']}",
            f"- Product: {brief['product_id']}",
            f"- Objective: {brief['objective']}",
            f"- LP: {brief['lp_url']}",
            f"- N1: {strategy_value(brief, 'n1_profile', '未指定')}",
            f"- Existing belief: {strategy_value(brief, 'existing_belief', '未指定')}",
            f"- New belief: {strategy_value(brief, 'new_belief', '未指定')}",
            f"- Core message: {strategy_value(brief, 'core_message', '未指定')}",
            "",
            "DPro is used as external market observation only. Do not reuse competitor copy or treat DPro spend as sales proof.",
        ]
    )
    final_decision = "\n".join(
        [
            "# Final Decision",
            "",
            "Status: draft_ready_for_render",
            "",
            "The run has scripts, shotlist, captions, and Remotion props. It is not production ready until MP4 render, frame OCR, safe-zone QA, claim evidence QA, and audio rights QA pass.",
        ]
    )
    dpro_query_plan = {
        "run_id": run_id,
        "mcp_first": True,
        "tools": templates["dpro_mcp_tools"],
        "seed": brief.get("dpro_seed", {}),
        "defaults": templates["dpro_query_defaults"],
        "save_policy": "Ingest saved DPro JSON through ingest_kind=dpro_mcp_json when adding to MARAG.",
    }
    dpro_pattern_report = {
        "run_id": run_id,
        "refs_loaded": dpro_refs,
        "usage_policy": templates["dpro_proxy_policy"],
        "copy_reuse": "forbidden",
    }

    write_json(out_dir / "brief.json", brief)
    write_json(out_dir / "dpro_query_plan.json", dpro_query_plan)
    write_json(out_dir / "dpro_pattern_report.json", dpro_pattern_report)
    write_text(out_dir / "strategy_brief.md", strategy_brief)
    write_json(out_dir / "scripts.json", scripts)
    write_json(out_dir / "shotlist.json", shotlist)
    write_json(out_dir / "remotion_props.json", remotion_props)
    write_json(out_dir / "generated_assets_manifest.json", asset_manifest)
    write_json(out_dir / "qa_report.json", qa_report)
    write_text(out_dir / "final_decision.md", final_decision)

    print(f"wrote short-ad run scaffold: {out_dir}")
    print(f"patterns={len(patterns)} length_sec={length_sec} run_id={run_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
