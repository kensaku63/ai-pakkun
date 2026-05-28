#!/usr/bin/env python3
"""Build a keyframe-to-I2V production plan from an existing short-ad run."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

import yaml


def load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def slugify(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", str(value)).strip("-").lower()
    return slug[:64] or "scene"


def strategy_value(brief: dict[str, Any], key: str, fallback: str) -> str:
    value = brief.get(key)
    if isinstance(value, list):
        return "、".join(str(item) for item in value if item)
    if isinstance(value, dict):
        return "、".join(f"{k}:{v}" for k, v in value.items() if v)
    return str(value or fallback)


def negative_prompt() -> str:
    return (
        "readable Japanese text, readable English text, subtitles, CTA buttons, legal claims, "
        "No.1 claims, guaranteed results, competitor names, platform UI, watermarks, brand logos "
        "not supplied as approved assets, human faces, real-person likenesses, distorted hands, malformed screens, tiny unreadable copy"
    )


def keyframe_prompt(
    brief: dict[str, Any],
    pattern: dict[str, Any],
    scene: dict[str, Any],
    phase: str,
) -> str:
    product_name = strategy_value(brief, "product_name", brief.get("product_id", "the product"))
    cta = strategy_value(brief, "cta_label", "詳しく見る")
    phase_note = {
        "start": "opening frame before the motion starts",
        "end": "ending frame after the motion completes, visually advanced from the start frame",
    }[phase]
    return (
        f"Create a vertical 9:16 keyframe for a Japanese social short ad. Product: {product_name}. "
        f"Pattern: {pattern.get('hook_label', '')} / {pattern.get('dimension', '')}. "
        f"Scene role: {scene.get('sales_role', '')}. Phase: {phase_note}. "
        f"Visual intent: {scene.get('visual_intent', '')}. "
        "Style: native TikTok/Reels/Shorts, polished but not overproduced, modern Japanese B2B SaaS, "
        "clean high-contrast composition, dynamic smartphone-first framing, subtle depth and motion cues. "
        "Use abstract product UI, devices, dashboards, cards, and signal objects; do not include human faces or real-person likenesses. "
        "Leave a clean central safe-zone area for Remotion overlays and captions. "
        f"The later Remotion overlay text will be '{scene.get('on_screen_text', '')}' and the CTA may be '{cta}', "
        "but do not render any readable text, CTA, numbers, captions, or claims inside the image. "
        "Avoid competitor references and avoid implying performance guarantees."
    )


def i2v_prompt(pattern: dict[str, Any], scene: dict[str, Any], duration_sec: float) -> str:
    return (
        f"Animate this {duration_sec:.2f}s vertical social-ad scene from the start keyframe to the end keyframe. "
        f"Scene role: {scene.get('sales_role', '')}. Visual direction: {scene.get('visual_intent', '')}. "
        "Use a native short-video feel: quick but readable movement, slight handheld camera energy, "
        "subtle UI/object motion, no excessive transitions, no new readable text, no subtitles, no CTA, "
        "no competitor names, no unsupported numbers. Preserve subject identity and composition so Remotion can "
        "place Japanese overlays safely on top."
    )


def scene_duration(scene: dict[str, Any]) -> float:
    start, end = scene.get("time_range", [0, 0])
    return round(max(0.0, float(end) - float(start)), 2)


def build_scene_plan(
    brief: dict[str, Any],
    templates: dict[str, Any],
    pattern: dict[str, Any],
    scene: dict[str, Any],
    provider: str,
) -> dict[str, Any]:
    pattern_id = pattern["pattern_id"]
    scene_id = slugify(scene["scene_id"])
    duration = scene_duration(scene)
    keyframe_dir = Path("assets") / "keyframes" / f"pattern-{pattern_id}"
    clip_dir = Path("assets") / "i2v_clips" / f"pattern-{pattern_id}"
    safe_zone = templates["platform_profiles"].get(pattern.get("target_platform", ""), {}).get("safe_zone", {})
    return {
        "scene_id": scene["scene_id"],
        "time_range": scene["time_range"],
        "duration_sec": duration,
        "start_keyframe": {
            "path": str(keyframe_dir / f"{scene_id}-start.png"),
            "model": templates["model_policy"].get("keyframe_image_model", templates["model_policy"].get("image_model")),
            "prompt": keyframe_prompt(brief, pattern, scene, "start"),
            "negative_prompt": negative_prompt(),
            "status": "planned",
        },
        "end_keyframe": {
            "path": str(keyframe_dir / f"{scene_id}-end.png"),
            "model": templates["model_policy"].get("keyframe_image_model", templates["model_policy"].get("image_model")),
            "prompt": keyframe_prompt(brief, pattern, scene, "end"),
            "negative_prompt": negative_prompt(),
            "status": "planned",
        },
        "i2v_clip": {
            "path": str(clip_dir / f"{scene_id}.mp4"),
            "provider": provider,
            "provider_mode": "openai_input_reference_first_frame" if provider.startswith("openai_sora") else "provider_specific_image_to_video",
            "input_reference_path": str(keyframe_dir / f"{scene_id}-start.png"),
            "target_reference_path": str(keyframe_dir / f"{scene_id}-end.png"),
            "job_id": "",
            "prompt": i2v_prompt(pattern, scene, duration),
            "duration_sec": duration,
            "aspect_ratio": "9:16",
            "status": "planned",
        },
        "remotion_overlay": {
            "owns_critical_text": True,
            "on_screen_text": scene.get("on_screen_text", ""),
            "spoken_line": scene.get("spoken_line", ""),
            "cta_role": scene.get("cta_role", "none"),
            "safe_zone_px": safe_zone,
        },
        "qa_notes": [
            "Reject keyframes or clips if readable text is generated.",
            "Reject clips that add competitor names, performance numbers, or unsupported claims.",
            "Final CTA, subtitles, and logo placement must be controlled in Remotion.",
        ],
    }


def build_plan(run_dir: Path, templates: dict[str, Any], provider: str) -> dict[str, Any]:
    brief = load_json(run_dir / "brief.json")
    scripts = load_json(run_dir / "scripts.json")
    run_id = scripts.get("run_id") or brief.get("run_id") or run_dir.name
    image_model = templates["model_policy"].get("keyframe_image_model", templates["model_policy"].get("image_model"))
    patterns = []
    for pattern in scripts.get("patterns", []):
        scene_plans = [
            build_scene_plan(brief, templates, pattern, scene, provider)
            for scene in pattern.get("scenes", [])
        ]
        patterns.append(
            {
                "pattern_id": pattern.get("pattern_id"),
                "hook_id": pattern.get("hook_id"),
                "hook_label": pattern.get("hook_label"),
                "target_platform": pattern.get("target_platform"),
                "target_length_sec": pattern.get("target_length_sec"),
                "scene_count": len(scene_plans),
                "scenes": scene_plans,
            }
        )

    return {
        "schema_version": 1,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "run_id": run_id,
        "generation_mode": "keyframe_i2v_composite",
        "image_model": image_model,
        "i2v_provider": provider,
        "baked_text_policy": "Critical ad text, CTA, captions, numbers, and claims must be rendered by Remotion, not baked into generated images or I2V clips.",
        "patterns": patterns,
        "provider_adapter_contract": templates["keyframe_i2v_policy"]["provider_adapter_contract"],
        "audio_bgm_plan": {
            "voiceover": {
                "provider": templates["model_policy"].get("voice_provider", "fish_audio"),
                "model": templates["model_policy"].get("voice_model", "s2-pro"),
                "status": "script_ready_needs_generation",
                "recommended_track": "Fish Audio Japanese narration using an owner-approved reference_id.",
                "policy": "Generate voiceover as a separate stem before final mix. Do not store API keys in manifests.",
            },
            "bgm": {
                "status": "platform_selection_recommended",
                "policy": "Render a no-BGM master and add TikTok Commercial Music Library or other platform-licensed music during platform finishing.",
            },
            "deliverables": [
                "master_no_bgm_voiceover.mp4",
                "voiceover_only.wav",
                "captions/pattern-<n>.srt",
            ],
        },
    }


def update_manifest(run_dir: Path, plan: dict[str, Any]) -> None:
    manifest_path = run_dir / "generated_assets_manifest.json"
    manifest = load_json(manifest_path) if manifest_path.exists() else {"assets": []}
    manifest["generation_mode"] = "keyframe_i2v_composite"
    manifest["keyframe_i2v_plan"] = "keyframe_i2v_plan.json"
    manifest.setdefault("required_before_final", [])
    for item in [
        "Generate and approve all start/end keyframes before I2V generation.",
        "Record I2V provider job ids and output paths for every planned clip.",
        "Reject generated footage with baked text, unsupported claims, or competitor names.",
        "Keep TikTok/Meta/YouTube platform music licensing separate from the no-BGM master.",
    ]:
        if item not in manifest["required_before_final"]:
            manifest["required_before_final"].append(item)

    planned_assets: list[dict[str, Any]] = []
    for pattern in plan["patterns"]:
        for scene in pattern["scenes"]:
            planned_assets.append(
                {
                    "pattern_id": pattern["pattern_id"],
                    "scene_id": scene["scene_id"],
                    "type": "start_keyframe",
                    "path": scene["start_keyframe"]["path"],
                    "status": "planned",
                    "model_or_provider": scene["start_keyframe"]["model"],
                }
            )
            planned_assets.append(
                {
                    "pattern_id": pattern["pattern_id"],
                    "scene_id": scene["scene_id"],
                    "type": "end_keyframe",
                    "path": scene["end_keyframe"]["path"],
                    "status": "planned",
                    "model_or_provider": scene["end_keyframe"]["model"],
                }
            )
            planned_assets.append(
                {
                    "pattern_id": pattern["pattern_id"],
                    "scene_id": scene["scene_id"],
                    "type": "i2v_clip",
                    "path": scene["i2v_clip"]["path"],
                    "status": "planned",
                    "model_or_provider": scene["i2v_clip"]["provider"],
                }
            )

    manifest["assets"] = planned_assets
    write_json(manifest_path, manifest)


def write_voiceover_scripts(run_dir: Path, plan: dict[str, Any]) -> None:
    for pattern in plan["patterns"]:
        lines = [f"# Pattern {pattern['pattern_id']} Voiceover Script", ""]
        for scene in pattern["scenes"]:
            start, end = scene["time_range"]
            lines.append(f"[{start:.2f}-{end:.2f}] {scene['remotion_overlay']['spoken_line']}")
        write_text(run_dir / "audio" / f"voiceover_script_pattern-{pattern['pattern_id']}.md", "\n".join(lines) + "\n")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--templates", required=True, type=Path)
    parser.add_argument("--i2v-provider", default="")
    args = parser.parse_args(argv)

    templates = load_yaml(args.templates)
    provider = args.i2v_provider or templates["model_policy"].get("i2v_provider_default", "configured_external_i2v")
    plan = build_plan(args.run_dir, templates, provider)
    write_json(args.run_dir / "keyframe_i2v_plan.json", plan)
    update_manifest(args.run_dir, plan)
    write_voiceover_scripts(args.run_dir, plan)
    print(f"wrote keyframe I2V plan: {args.run_dir / 'keyframe_i2v_plan.json'}")
    print(f"patterns={len(plan['patterns'])} provider={provider}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
