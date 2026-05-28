#!/usr/bin/env python3
"""Build Fish Audio TTS request manifests from a short-ad run.

This script is dry-run only: it writes reviewable JSON request specs and a
voiceover manifest without calling Fish Audio or storing API keys.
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


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--reference-id", required=True)
    parser.add_argument("--model", default="s2-pro")
    parser.add_argument("--format", default="mp3", choices=["mp3", "wav", "opus", "pcm"])
    parser.add_argument("--sample-rate", type=int, default=44100)
    parser.add_argument("--speed", type=float, default=1.05)
    parser.add_argument("--volume", type=float, default=0.0)
    args = parser.parse_args(argv)

    run_dir = args.run_dir
    scripts = load_json(run_dir / "scripts.json")

    requests: list[dict[str, Any]] = []
    stems: list[dict[str, Any]] = []
    for pattern in scripts.get("patterns", []):
        pattern_id = pattern["pattern_id"]
        text = "\n".join(scene.get("spoken_line", "") for scene in pattern.get("scenes", []) if scene.get("spoken_line"))
        output_path = f"audio/pattern-{pattern_id}-fish-voiceover.{args.format}"
        request = {
            "request_id": f"pattern-{pattern_id}-fish-audio-voiceover",
            "api": "fish_audio.tts",
            "endpoint": "https://api.fish.audio/v1/tts",
            "headers": {
                "Authorization": "Bearer ${FISH_AUDIO_API_KEY}",
                "Content-Type": "application/json",
                "model": args.model,
            },
            "body": {
                "text": text,
                "reference_id": args.reference_id,
                "temperature": 0.7,
                "top_p": 0.7,
                "prosody": {
                    "speed": args.speed,
                    "volume": args.volume,
                    "normalize_loudness": True,
                },
                "chunk_length": 300,
                "normalize": True,
                "format": args.format,
                "sample_rate": args.sample_rate,
                "mp3_bitrate": 128,
                "latency": "normal",
                "max_new_tokens": 1024,
                "repetition_penalty": 1.2,
                "min_chunk_length": 50,
                "condition_on_previous_chunks": True,
                "early_stop_threshold": 1,
            },
            "output_path": output_path,
            "policy": "Voiceover must be generated before final video master. Keep music/BGM separate.",
        }
        requests.append(request)
        stems.append(
            {
                "pattern_id": pattern_id,
                "provider": "fish_audio",
                "model": args.model,
                "reference_id": args.reference_id,
                "text_source": "scripts.json scenes[].spoken_line",
                "audio_path": output_path,
                "status": "planned",
                "request_id_or_job_id": "",
            }
        )

    requests_dir = run_dir / "api_requests"
    write_jsonl(requests_dir / "fish_audio_tts_requests.jsonl", requests)
    write_json(
        run_dir / "voiceover_manifest.json",
        {
            "provider": "fish_audio",
            "model": args.model,
            "status": "planned_needs_generation",
            "reference_id": args.reference_id,
            "stems": stems,
            "requires_before_live_generation": [
                "Set FISH_AUDIO_API_KEY in ignored local .env or .env.local.",
                "Confirm the reference_id is owner-approved for this ad.",
                "Confirm paid API usage before live generation.",
            ],
        },
    )
    print(f"wrote {len(requests)} Fish Audio request(s) under {requests_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
