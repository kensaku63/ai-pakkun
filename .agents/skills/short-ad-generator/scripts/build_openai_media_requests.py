#!/usr/bin/env python3
"""Build OpenAI image and Sora request manifests from keyframe_i2v_plan.json.

This script does not call paid generation APIs. It creates JSONL request files
that can be reviewed, approved, and later executed by a separate live runner.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Optional


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")


def openai_video_model(provider: str) -> str:
    if provider == "openai_sora_2":
        return "sora-2"
    return "sora-2-pro"


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--image-size", default="720x1280")
    parser.add_argument("--video-size", default="720x1280")
    parser.add_argument("--seconds-cap", type=int, default=8)
    args = parser.parse_args(argv)

    run_dir = args.run_dir
    plan = load_json(run_dir / "keyframe_i2v_plan.json")

    image_requests: list[dict[str, Any]] = []
    video_requests: list[dict[str, Any]] = []
    for pattern in plan.get("patterns", []):
        for scene in pattern.get("scenes", []):
            for role in ("start_keyframe", "end_keyframe"):
                keyframe = scene[role]
                image_requests.append(
                    {
                        "request_id": f"pattern-{pattern['pattern_id']}-{scene['scene_id']}-{role}",
                        "api": "openai.responses.image_generation",
                        "model": keyframe.get("model") or plan.get("image_model"),
                        "size": args.image_size,
                        "output_path": keyframe["path"],
                        "prompt": keyframe["prompt"],
                        "negative_prompt": keyframe.get("negative_prompt", ""),
                        "policy": "No readable text, CTA, claims, competitor names, or logos unless approved assets are supplied.",
                    }
                )

            clip = scene["i2v_clip"]
            duration = max(4, min(args.seconds_cap, int(round(float(clip.get("duration_sec") or 4)))))
            if duration not in {4, 8, 12, 16, 20}:
                duration = 4 if duration < 6 else 8
            provider = clip.get("provider") or plan.get("i2v_provider", "openai_sora_2_pro")
            video_requests.append(
                {
                    "request_id": f"pattern-{pattern['pattern_id']}-{scene['scene_id']}-i2v",
                    "api": "openai.videos.create",
                    "model": openai_video_model(provider),
                    "size": args.video_size,
                    "seconds": str(duration),
                    "input_reference": clip.get("input_reference_path") or scene["start_keyframe"]["path"],
                    "visual_target_reference": clip.get("target_reference_path") or scene["end_keyframe"]["path"],
                    "output_path": clip["path"],
                    "prompt": clip["prompt"],
                    "policy": "Use start keyframe as first-frame image reference. Do not generate readable text, captions, CTA, claims, or competitor names.",
                }
            )

    requests_dir = run_dir / "api_requests"
    write_jsonl(requests_dir / "openai_image_requests.jsonl", image_requests)
    write_jsonl(requests_dir / "openai_sora_i2v_requests.jsonl", video_requests)
    write_json(
        requests_dir / "openai_media_request_summary.json",
        {
            "status": "ready_for_owner_approval",
            "note": "These manifests are dry-run request specs only; no paid API calls were made.",
            "selected_image_model": plan.get("image_model"),
            "selected_i2v_provider": plan.get("i2v_provider"),
            "image_request_count": len(image_requests),
            "video_request_count": len(video_requests),
            "requires_before_live_generation": [
                "Confirm use of OpenAI API credits for GPT Image keyframes.",
                "Confirm use of OpenAI Video API / Sora for I2V clips.",
                "Confirm the account has access to sora-2-pro or choose sora-2 fallback.",
            ],
        },
    )
    print(f"wrote {len(image_requests)} image requests and {len(video_requests)} video requests under {requests_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
