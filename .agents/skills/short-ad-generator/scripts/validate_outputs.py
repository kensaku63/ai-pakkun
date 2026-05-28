#!/usr/bin/env python3
"""Validate a short-ad run directory before render or production handoff."""
from __future__ import annotations

import argparse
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


def jaccard(a: str, b: str) -> float:
    tokens_a = set(tokenize(a))
    tokens_b = set(tokenize(b))
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def tokenize(text: str) -> list[str]:
    return [t for t in re.split(r"[\s、。,.!?！？「」『』（）()]+", text) if t]


def collect_text(pattern: dict[str, Any]) -> str:
    parts = []
    for scene in pattern.get("scenes", []):
        parts.append(str(scene.get("on_screen_text", "")))
        parts.append(str(scene.get("spoken_line", "")))
    return " ".join(parts)


def gate(status: str, reason: Any) -> dict[str, Any]:
    return {"status": status, "reason": reason}


def resolve_run_path(run_dir: Path, value: Any) -> Path:
    path = Path(str(value or ""))
    if path.is_absolute():
        return path
    return run_dir / path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--templates", required=True, type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    templates = load_yaml(args.templates)
    required_files = [
        name
        for name in templates["output_contract"]["required_files"]
        if name != "qa_report.json"
    ]
    missing_files = [name for name in required_files if not (args.run_dir / name).exists()]

    report: dict[str, Any] = {}
    if missing_files:
        report["spec_gate"] = gate("block", {"missing_files": missing_files})
        report["final_status"] = "blocked"
        out_path = args.out or args.run_dir / "qa_report.json"
        write_json(out_path, report)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1

    scripts = load_json(args.run_dir / "scripts.json")
    props = load_json(args.run_dir / "remotion_props.json")
    brief = load_json(args.run_dir / "brief.json")
    generation_mode = brief.get("generation_mode", templates["defaults"]["generation_mode"])
    conditional_required = templates["output_contract"].get("conditional_required_files", {}).get(generation_mode, [])
    missing_conditional = [name for name in conditional_required if not (args.run_dir / name).exists()]

    width_ok = props.get("width") == templates["defaults"]["width"]
    height_ok = props.get("height") == templates["defaults"]["height"]
    fps_ok = props.get("fps") == templates["defaults"]["fps"]
    length_sec = int(brief.get("length_sec") or templates["defaults"]["length_sec"])
    duration_ok = props.get("durationInFrames") == length_sec * templates["defaults"]["fps"]
    report["spec_gate"] = gate(
        "pass" if all([width_ok, height_ok, fps_ok, duration_ok]) and not missing_conditional else "block",
        {
            "width_ok": width_ok,
            "height_ok": height_ok,
            "fps_ok": fps_ok,
            "duration_ok": duration_ok,
            "generation_mode": generation_mode,
            "missing_conditional_files": missing_conditional,
        },
    )

    patterns = scripts.get("patterns", [])
    hook_ids = [p.get("hook_id") for p in patterns]
    dimensions = {p.get("dimension") for p in patterns if p.get("dimension")}
    duplicate_hooks = sorted({hid for hid in hook_ids if hook_ids.count(hid) > 1})
    min_dims = templates["n_pattern_rules"]["min_dimensions_used"]
    effective_min_dims = min(min_dims, max(1, len(patterns)))
    report["hook_diversity_gate"] = gate(
        "pass" if not duplicate_hooks and len(dimensions) >= effective_min_dims else "block",
        {
            "duplicate_hooks": duplicate_hooks,
            "dimension_count": len(dimensions),
            "min_required": effective_min_dims,
            "template_min_required": min_dims,
            "pattern_count": len(patterns),
        },
    )

    threshold = float(templates["n_pattern_rules"]["copy_similarity_threshold"])
    similarity_violations = []
    for i, left in enumerate(patterns):
        for right in patterns[i + 1 :]:
            score = jaccard(collect_text(left), collect_text(right))
            if score > threshold:
                similarity_violations.append(
                    {
                        "pattern_a": left.get("pattern_id"),
                        "pattern_b": right.get("pattern_id"),
                        "jaccard": round(score, 4),
                    }
                )
    report["copy_similarity_gate"] = gate(
        "pass" if not similarity_violations else "block",
        {"threshold": threshold, "violations": similarity_violations},
    )

    forbidden = list(templates.get("forbidden_claims_default", [])) + list(brief.get("forbidden_claims", []))
    all_text = "\n".join(collect_text(pattern) for pattern in patterns)
    forbidden_hits = [claim for claim in forbidden if claim and claim in all_text]
    dpro_misuse_terms = ["DProで売れている", "消化額が高いから売れている", "売上証明", "CVR証明", "CPA証明"]
    dpro_hits = [term for term in dpro_misuse_terms if term in all_text]
    report["claim_evidence_gate"] = gate(
        "block" if forbidden_hits else "warn",
        {"forbidden_claim_hits": forbidden_hits, "note": "Machine check only. Confirm proof_refs for major claims manually."},
    )
    report["dpro_misuse_gate"] = gate(
        "pass" if not dpro_hits else "block",
        {"dpro_misuse_hits": dpro_hits, "policy": templates["dpro_proxy_policy"]["disclaimer"]},
    )

    local_render_report_path = args.run_dir / "local_render_report.json"
    if local_render_report_path.exists():
        local_render_report = load_json(local_render_report_path)
        local_safe_gate = local_render_report.get("critical_text_safe_zone_gate", {})
        report["safe_zone_gate"] = gate(
            "pass" if local_safe_gate.get("status") == "pass" else "block",
            {
                "source": "local_render_report.json",
                "critical_text_safe_zone_gate": local_safe_gate,
            },
        )
        report["ocr_caption_gate"] = gate(
            "warn",
            {
                "sample_frames_dir": local_render_report.get("sample_frames_dir"),
                "reason": "Representative frames exist, but OCR engine was not configured in this validator.",
            },
        )
    else:
        report["safe_zone_gate"] = gate("not_run", "Requires rendered frame bounding-box or screenshot inspection.")
        report["ocr_caption_gate"] = gate("not_run", "Requires representative frame OCR after render.")

    audio_rights = brief.get("brand_policy", {}).get("audio_rights", "Confirm original or licensed audio before production.")
    report["audio_rights_gate"] = gate(
        "pass" if "silent" in str(audio_rights).lower() else "warn",
        audio_rights,
    )
    voiceover_manifest_path = args.run_dir / "voiceover_manifest.json"
    if generation_mode == "keyframe_i2v_composite":
        voiceover_errors: list[dict[str, Any]] = []
        if not voiceover_manifest_path.exists():
            voiceover_errors.append({"error": "missing_voiceover_manifest"})
        else:
            voiceover_manifest = load_json(voiceover_manifest_path)
            reference_id = str(voiceover_manifest.get("reference_id", ""))
            if not reference_id or reference_id == "FISH_AUDIO_VOICE_ID_TO_BE_PROVIDED":
                voiceover_errors.append({"error": "fish_audio_reference_id_missing_or_placeholder"})
            for stem in voiceover_manifest.get("stems", []):
                stem_path = resolve_run_path(args.run_dir, stem.get("audio_path"))
                if stem.get("status") not in {"generated", "approved", "completed"}:
                    voiceover_errors.append(
                        {
                            "pattern_id": stem.get("pattern_id"),
                            "error": "voiceover_stem_not_generated",
                            "status": stem.get("status"),
                        }
                    )
                if not stem_path.exists():
                    voiceover_errors.append(
                        {
                            "pattern_id": stem.get("pattern_id"),
                            "error": "voiceover_file_missing",
                            "path": str(stem_path),
                        }
                    )
                if not stem.get("request_id_or_job_id"):
                    voiceover_errors.append(
                        {
                            "pattern_id": stem.get("pattern_id"),
                            "error": "voiceover_request_id_or_job_id_missing",
                        }
                    )
        report["voiceover_gate"] = gate(
            "pass" if not voiceover_errors else "block",
            {
                "provider": "fish_audio",
                "manifest": "voiceover_manifest.json",
                "errors": voiceover_errors,
            },
        )
    if generation_mode == "keyframe_i2v_composite":
        plan_path = args.run_dir / "keyframe_i2v_plan.json"
        keyframe_errors: list[dict[str, Any]] = []
        generated_statuses = {"generated", "approved", "completed", "rendered"}
        clip_statuses = {"generated", "approved", "completed", "rendered"}
        if plan_path.exists():
            plan = load_json(plan_path)
            for pattern in plan.get("patterns", []):
                for scene in pattern.get("scenes", []):
                    start_keyframe = scene.get("start_keyframe", {})
                    end_keyframe = scene.get("end_keyframe", {})
                    i2v_clip = scene.get("i2v_clip", {})
                    overlay = scene.get("remotion_overlay", {})
                    if not start_keyframe.get("prompt") or not start_keyframe.get("path"):
                        keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "missing_start_keyframe"})
                    else:
                        start_path = resolve_run_path(args.run_dir, start_keyframe.get("path"))
                        if not start_path.exists():
                            keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "start_keyframe_file_missing", "path": str(start_path)})
                        if start_keyframe.get("status") not in generated_statuses:
                            keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "start_keyframe_not_generated", "status": start_keyframe.get("status")})
                    if not end_keyframe.get("prompt") or not end_keyframe.get("path"):
                        keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "missing_end_keyframe"})
                    else:
                        end_path = resolve_run_path(args.run_dir, end_keyframe.get("path"))
                        if not end_path.exists():
                            keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "end_keyframe_file_missing", "path": str(end_path)})
                        if end_keyframe.get("status") not in generated_statuses:
                            keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "end_keyframe_not_generated", "status": end_keyframe.get("status")})
                    if not i2v_clip.get("prompt") or not i2v_clip.get("path"):
                        keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "missing_i2v_clip"})
                    else:
                        clip_path = resolve_run_path(args.run_dir, i2v_clip.get("path"))
                        if not clip_path.exists():
                            keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "i2v_clip_file_missing", "path": str(clip_path)})
                        if i2v_clip.get("status") not in clip_statuses:
                            keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "i2v_clip_not_generated", "status": i2v_clip.get("status")})
                        if not i2v_clip.get("job_id"):
                            keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "i2v_job_id_missing"})
                    if overlay.get("owns_critical_text") is not True:
                        keyframe_errors.append({"scene_id": scene.get("scene_id"), "error": "critical_text_not_owned_by_remotion"})
        else:
            keyframe_errors.append({"error": "missing_keyframe_i2v_plan"})
        report["keyframe_i2v_gate"] = gate(
            "pass" if not keyframe_errors else "block",
            {
                "provider_outputs_manifested": "planned_or_generated_assets_manifest_required",
                "errors": keyframe_errors,
                "baked_text_policy": "Critical text must stay in Remotion overlays.",
            },
        )

        production_report_path = args.run_dir / "production_render_report.json"
        if production_report_path.exists():
            production_report = load_json(production_report_path)
            output_video = resolve_run_path(args.run_dir, production_report.get("output_video"))
            frame_render = production_report.get("frame_render", {})
            audio_mux = production_report.get("audio_mux", {})
            production_errors = []
            if not output_video.exists():
                production_errors.append({"error": "production_video_missing", "path": str(output_video)})
            if frame_render.get("ffmpeg_return_code") != 0:
                production_errors.append({"error": "frame_render_failed", "return_code": frame_render.get("ffmpeg_return_code")})
            if audio_mux.get("ffmpeg_return_code") != 0:
                production_errors.append({"error": "audio_mux_failed", "return_code": audio_mux.get("ffmpeg_return_code")})
            if int(production_report.get("width", 0)) != templates["defaults"]["width"]:
                production_errors.append({"error": "production_width_mismatch", "width": production_report.get("width")})
            if int(production_report.get("height", 0)) != templates["defaults"]["height"]:
                production_errors.append({"error": "production_height_mismatch", "height": production_report.get("height")})
            if int(production_report.get("fps", 0)) != templates["defaults"]["fps"]:
                production_errors.append({"error": "production_fps_mismatch", "fps": production_report.get("fps")})
            if round(float(production_report.get("duration_sec", 0)), 2) != float(length_sec):
                production_errors.append({"error": "production_duration_mismatch", "duration_sec": production_report.get("duration_sec")})
            report["production_render_gate"] = gate(
                "pass" if not production_errors else "block",
                {
                    "report": "production_render_report.json",
                    "output_video": str(output_video),
                    "errors": production_errors,
                },
            )
        else:
            report["production_render_gate"] = gate(
                "not_run",
                "Requires production_render_report.json after generated I2V clips and Fish Audio voiceover are composited.",
            )

    blocking = [name for name, value in report.items() if isinstance(value, dict) and value.get("status") == "block"]
    if blocking:
        report["final_status"] = "blocked"
        exit_code = 1
    else:
        if report.get("production_render_gate", {}).get("status") == "pass":
            report["final_status"] = "production_validated_with_warnings"
        else:
            report["final_status"] = "draft_validated_needs_render_qa"
        exit_code = 0

    out_path = args.out or args.run_dir / "qa_report.json"
    write_json(out_path, report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
