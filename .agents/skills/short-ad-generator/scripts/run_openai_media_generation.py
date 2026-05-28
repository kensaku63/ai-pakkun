#!/usr/bin/env python3
"""Run OpenAI GPT Image keyframes and Sora I2V clips for a short-ad run."""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import os
from pathlib import Path
from typing import Any

import requests
from openai import OpenAI
from PIL import Image, ImageOps


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def resolve(run_dir: Path, rel: str) -> Path:
    path = Path(rel)
    return path if path.is_absolute() else run_dir / path


def parse_size(value: str) -> tuple[int, int]:
    w, h = value.lower().split("x", 1)
    return int(w), int(h)


def fit_image(path: Path, size: tuple[int, int]) -> None:
    with Image.open(path) as img:
        fitted = ImageOps.fit(img.convert("RGB"), size, method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    fitted.save(path, format="PNG")


def update_asset_manifest(run_dir: Path, asset_path: str, status: str, extra: dict[str, Any] | None = None) -> None:
    manifest_path = run_dir / "generated_assets_manifest.json"
    if not manifest_path.exists():
        return
    manifest = load_json(manifest_path)
    for asset in manifest.get("assets", []):
        if asset.get("path") == asset_path:
            asset["status"] = status
            if extra:
                asset.update(extra)
    write_json(manifest_path, manifest)


def generate_image(
    api_key: str,
    prompt: str,
    output_path: Path,
    model: str,
    size: str,
    fallback_model: str,
) -> dict[str, Any]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    target_size = parse_size(size)
    prompt = (
        prompt
        + "\n\nHard constraints: no readable text, no subtitles, no buttons with text, no platform UI, "
        "no human faces or real-person likenesses. Use abstract UI objects, devices, dashboards, cards, "
        "signal chips, and clean motion-ready composition."
    )
    attempts = [
        {"model": model, "size": size, "quality": "medium"},
        {"model": fallback_model, "size": "1024x1536", "quality": "medium"},
    ]
    last_error = ""
    for attempt in attempts:
        response = requests.post(
            "https://api.openai.com/v1/images/generations",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": attempt["model"],
                "prompt": prompt,
                "size": attempt["size"],
                "quality": attempt["quality"],
                "output_format": "png",
                "n": 1,
            },
            timeout=300,
        )
        request_id = response.headers.get("x-request-id") or ""
        if response.status_code >= 400:
            last_error = f"HTTP {response.status_code}: {response.text[:1200]}"
            continue
        data = response.json()
        item = data["data"][0]
        if item.get("b64_json"):
            output_path.write_bytes(base64.b64decode(item["b64_json"]))
        elif item.get("url"):
            media = requests.get(item["url"], timeout=120)
            media.raise_for_status()
            output_path.write_bytes(media.content)
        else:
            last_error = "image response missing b64_json/url"
            continue
        fit_image(output_path, target_size)
        return {
            "status": "generated",
            "model": attempt["model"],
            "request_id": request_id,
            "path": str(output_path),
            "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
    raise RuntimeError(f"OpenAI image generation failed: {last_error}")


def sora_seconds(value: float) -> str:
    if value <= 4:
        return "4"
    if value <= 8:
        return "8"
    return "12"


def generate_video(client: OpenAI, prompt: str, reference_path: Path, output_path: Path, model: str, size: str, duration_sec: float) -> dict[str, Any]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    seconds = sora_seconds(duration_sec)
    with reference_path.open("rb") as ref:
        video = client.videos.create_and_poll(
            model=model,
            prompt=prompt,
            size=size,
            seconds=seconds,
            input_reference=(reference_path.name, ref, "image/png"),
            poll_interval_ms=15000,
            timeout=1800,
        )
    if video.status != "completed":
        message = getattr(getattr(video, "error", None), "message", "")
        raise RuntimeError(f"Sora video failed: status={video.status} message={message}")
    content = client.videos.download_content(video.id, variant="video", timeout=600)
    content.write_to_file(str(output_path))
    return {
        "status": "generated",
        "model": model,
        "job_id": video.id,
        "path": str(output_path),
        "requested_seconds": seconds,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--image-model", default="gpt-image-2")
    parser.add_argument("--fallback-image-model", default="gpt-image-1.5")
    parser.add_argument("--video-model", default="sora-2-pro")
    parser.add_argument("--image-size", default="720x1280")
    parser.add_argument("--video-size", default="720x1280")
    parser.add_argument("--skip-existing", action="store_true", default=True)
    args = parser.parse_args()

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise SystemExit("OPENAI_API_KEY is not set")

    run_dir = args.run_dir
    plan = load_json(run_dir / "keyframe_i2v_plan.json")
    client = OpenAI(api_key=api_key)
    report: dict[str, Any] = {"status": "running", "items": [], "started_at": dt.datetime.now(dt.timezone.utc).isoformat()}

    for pattern in plan.get("patterns", []):
        for scene in pattern.get("scenes", []):
            for role in ("start_keyframe", "end_keyframe"):
                keyframe = scene[role]
                path = resolve(run_dir, keyframe["path"])
                if args.skip_existing and path.exists() and keyframe.get("status") == "generated":
                    continue
                item = generate_image(
                    api_key,
                    keyframe["prompt"],
                    path,
                    args.image_model,
                    args.image_size,
                    args.fallback_image_model,
                )
                keyframe.update(
                    {
                        "status": "generated",
                        "model": item["model"],
                        "request_id": item["request_id"],
                        "created_at": item["created_at"],
                    }
                )
                update_asset_manifest(run_dir, keyframe["path"], "generated", {"model_or_provider": item["model"], "request_id": item["request_id"]})
                report["items"].append({"type": role, "scene_id": scene["scene_id"], **item})
                write_json(run_dir / "keyframe_i2v_plan.json", plan)
                write_json(run_dir / "openai_media_generation_report.json", report)
                print(json.dumps({"generated": role, "scene_id": scene["scene_id"], "path": keyframe["path"], "model": item["model"]}, ensure_ascii=False))

            clip = scene["i2v_clip"]
            clip_path = resolve(run_dir, clip["path"])
            if args.skip_existing and clip_path.exists() and clip.get("status") == "generated":
                continue
            ref_path = resolve(run_dir, scene["start_keyframe"]["path"])
            video_prompt = (
                clip["prompt"]
                + " Do not add human faces, readable text, captions, numbers, logos, or UI labels. "
                "Keep the center clean for later Japanese text overlays."
            )
            item = generate_video(
                client,
                video_prompt,
                ref_path,
                clip_path,
                args.video_model,
                args.video_size,
                float(clip.get("duration_sec") or 4),
            )
            clip.update(
                {
                    "status": "generated",
                    "provider": "openai_sora_2_pro" if args.video_model == "sora-2-pro" else "openai_sora_2",
                    "job_id": item["job_id"],
                    "created_at": item["created_at"],
                    "generated_seconds": item["requested_seconds"],
                }
            )
            update_asset_manifest(run_dir, clip["path"], "generated", {"model_or_provider": args.video_model, "job_id": item["job_id"]})
            report["items"].append({"type": "i2v_clip", "scene_id": scene["scene_id"], **item})
            write_json(run_dir / "keyframe_i2v_plan.json", plan)
            write_json(run_dir / "openai_media_generation_report.json", report)
            print(json.dumps({"generated": "i2v_clip", "scene_id": scene["scene_id"], "path": clip["path"], "job_id": item["job_id"]}, ensure_ascii=False))

    report["status"] = "completed"
    report["completed_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    write_json(run_dir / "keyframe_i2v_plan.json", plan)
    write_json(run_dir / "openai_media_generation_report.json", report)
    print(json.dumps({"status": "completed", "item_count": len(report["items"])}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
