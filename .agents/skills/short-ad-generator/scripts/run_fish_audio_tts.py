#!/usr/bin/env python3
"""Run Fish Audio TTS for a short-ad run and update voiceover_manifest.json."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
from typing import Any

import requests


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--reference-id", required=True)
    parser.add_argument("--model", default="s2-pro")
    parser.add_argument("--speed", type=float, default=1.16)
    parser.add_argument("--format", default="mp3", choices=["mp3", "wav", "opus", "pcm"])
    args = parser.parse_args()

    api_key = os.environ.get("FISH_AUDIO_API_KEY")
    if not api_key:
        raise SystemExit("FISH_AUDIO_API_KEY is not set")

    run_dir = args.run_dir
    scripts = load_json(run_dir / "scripts.json")
    manifest = load_json(run_dir / "voiceover_manifest.json") if (run_dir / "voiceover_manifest.json").exists() else {}
    stems: list[dict[str, Any]] = []
    generation_log: list[dict[str, Any]] = []

    for pattern in scripts.get("patterns", []):
        pattern_id = pattern["pattern_id"]
        text = "\n".join(
            scene.get("spoken_line", "")
            for scene in pattern.get("scenes", [])
            if scene.get("spoken_line")
        )
        output_path = run_dir / "audio" / f"pattern-{pattern_id}-fish-voiceover.{args.format}"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        body = {
            "text": text,
            "reference_id": args.reference_id,
            "temperature": 0.62,
            "top_p": 0.72,
            "prosody": {
                "speed": args.speed,
                "volume": 0,
                "normalize_loudness": True,
            },
            "chunk_length": 300,
            "normalize": True,
            "format": args.format,
            "sample_rate": 44100,
            "mp3_bitrate": 128,
            "latency": "normal",
            "max_new_tokens": 1024,
            "repetition_penalty": 1.2,
            "min_chunk_length": 50,
            "condition_on_previous_chunks": True,
            "early_stop_threshold": 1,
        }
        response = requests.post(
            "https://api.fish.audio/v1/tts",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "model": args.model,
            },
            json=body,
            timeout=300,
        )
        request_id = response.headers.get("x-request-id") or response.headers.get("x-fish-request-id") or ""
        if response.status_code >= 400:
            generation_log.append(
                {
                    "pattern_id": pattern_id,
                    "status": "failed",
                    "status_code": response.status_code,
                    "body": response.text[:2000],
                    "request_id": request_id,
                }
            )
            write_json(run_dir / "fish_audio_generation_report.json", {"status": "failed", "items": generation_log})
            raise SystemExit(f"Fish Audio TTS failed for pattern {pattern_id}: HTTP {response.status_code}")

        output_path.write_bytes(response.content)
        stem = {
            "pattern_id": pattern_id,
            "provider": "fish_audio",
            "model": args.model,
            "reference_id": args.reference_id,
            "text_source": "scripts.json scenes[].spoken_line",
            "audio_path": str(output_path.relative_to(run_dir)),
            "status": "generated",
            "request_id_or_job_id": request_id or f"fish_audio_{dt.datetime.now(dt.timezone.utc).isoformat()}",
            "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
        stems.append(stem)
        generation_log.append(
            {
                "pattern_id": pattern_id,
                "status": "generated",
                "audio_path": stem["audio_path"],
                "bytes": len(response.content),
                "request_id": stem["request_id_or_job_id"],
                "content_type": response.headers.get("content-type"),
            }
        )

    manifest.update(
        {
            "provider": "fish_audio",
            "model": args.model,
            "status": "generated",
            "reference_id": args.reference_id,
            "stems": stems,
            "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
    )
    write_json(run_dir / "voiceover_manifest.json", manifest)
    write_json(run_dir / "fish_audio_generation_report.json", {"status": "completed", "items": generation_log})
    print(json.dumps({"status": "completed", "items": generation_log}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
