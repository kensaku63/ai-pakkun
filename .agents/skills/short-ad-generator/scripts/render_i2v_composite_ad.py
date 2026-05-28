#!/usr/bin/env python3
"""Composite generated I2V clips, Japanese overlays, and Fish Audio voiceover."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


Color = tuple[int, int, int]

FONT_CANDIDATES = [
    "/System/Library/Fonts/ヒラギノ角ゴシック W8.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W7.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
]

ACCENTS: dict[str, Color] = {
    "hook": (255, 102, 82),
    "pain_context": (255, 184, 77),
    "belief_shift": (57, 213, 152),
    "proof": (110, 203, 255),
    "cta": (255, 231, 122),
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def choose_font(explicit: str | None = None) -> str:
    for candidate in ([explicit] if explicit else []) + FONT_CANDIDATES:
        if candidate and Path(candidate).exists():
            return candidate
    raise FileNotFoundError("No Japanese-capable font found")


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size=size)


def ffprobe_duration(path: Path) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(result.stdout.strip())


def atempo_chain(ratio: float) -> str:
    ratio = max(0.5, min(4.0, ratio))
    parts: list[str] = []
    while ratio > 2.0:
        parts.append("atempo=2.0")
        ratio /= 2.0
    parts.append(f"atempo={ratio:.5f}")
    return ",".join(parts)


def wrap_japanese(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, max_width: int, max_lines: int) -> list[str]:
    text = "".join(text.split())
    lines: list[str] = []
    current = ""
    for ch in text:
        trial = current + ch
        if draw.textbbox((0, 0), trial, font=fnt)[2] <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = ch
            if len(lines) >= max_lines - 1:
                break
    if current and len(lines) < max_lines:
        consumed = sum(len(line) for line in lines)
        if len(lines) == max_lines - 1 and consumed + len(current) < len(text):
            current = current.rstrip("、。") + "..."
        lines.append(current)
    return lines


def draw_center(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    fnt: ImageFont.FreeTypeFont,
    width: int,
    fill: Color = (255, 255, 255),
    stroke_width: int = 3,
    spacing: int = 16,
) -> tuple[int, int, int, int]:
    box = draw.multiline_textbbox((0, 0), text, font=fnt, spacing=spacing, stroke_width=stroke_width)
    x = int((width - (box[2] - box[0])) / 2)
    draw.multiline_text(
        (x, y),
        text,
        font=fnt,
        fill=fill,
        align="center",
        spacing=spacing,
        stroke_width=stroke_width,
        stroke_fill=(0, 0, 0),
    )
    return tuple(int(v) for v in draw.multiline_textbbox((x, y), text, font=fnt, spacing=spacing, stroke_width=stroke_width))


def draw_header(draw: ImageDraw.ImageDraw, font_path: str, accent: Color) -> None:
    x, y = 96, 250
    draw.rounded_rectangle((x, y, x + 330, y + 68), radius=32, fill=(0, 0, 0, 118), outline=accent, width=3)
    draw.text((x + 28, y + 14), "AIデモエージェント", font=font(font_path, 30), fill=(255, 255, 255))


def draw_progress(draw: ImageDraw.ImageDraw, width: int, t: float, total: float, accent: Color) -> None:
    progress = max(0.0, min(1.0, t / max(0.001, total)))
    draw.rounded_rectangle((120, 1490, width - 120, 1506), radius=8, fill=(255, 255, 255, 55))
    draw.rounded_rectangle((120, 1490, 120 + int((width - 240) * progress), 1506), radius=8, fill=accent)


def overlay_scene(img: Image.Image, scene: dict[str, Any], t: float, total_duration: float, font_path: str) -> Image.Image:
    width, height = img.size
    rgba = img.convert("RGBA")
    overlay = Image.new("RGBA", rgba.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    scene_id = scene["scene_id"]
    accent = ACCENTS.get(scene_id, (255, 255, 255))

    # Readability wash kept translucent so generated footage remains visible.
    draw.rectangle((0, 0, width, 620), fill=(0, 0, 0, 72))
    draw.rectangle((0, 1240, width, height), fill=(0, 0, 0, 82))

    remotion = scene["remotion_overlay"]
    if scene_id != "cta":
        draw_header(draw, font_path, accent)
        main_font = font(font_path, 78 if scene_id == "hook" else 66)
        draw_center(draw, str(remotion.get("on_screen_text", "")), 410, main_font, width, spacing=18)
        caption_font = font(font_path, 34)
        caption = "\n".join(wrap_japanese(draw, str(remotion.get("spoken_line", "")), caption_font, 840, 3))
        draw_center(draw, caption, 1320, caption_font, width, stroke_width=2, spacing=12)
    else:
        draw_center(draw, "AIデモエージェント", 520, font(font_path, 72), width)
        draw_center(draw, "営業リスト作成ゼロで、\n今動く企業へ", 710, font(font_path, 60), width, spacing=18)
        pill = (140, 1040, width - 140, 1166)
        draw.rounded_rectangle(pill, radius=42, fill=(*accent, 225))
        draw_center(draw, "2日間無料トライアル", 1067, font(font_path, 52), width, fill=(28, 31, 28), stroke_width=0)
        draw_center(draw, "example_agent.ai", 1240, font(font_path, 40), width, stroke_width=2)

    draw_progress(draw, width, t, total_duration, accent)
    return Image.alpha_composite(rgba, overlay).convert("RGB")


def render_video_frames(
    clip_paths: list[Path],
    scenes: list[dict[str, Any]],
    out_path: Path,
    width: int,
    height: int,
    fps: int,
    font_path: str,
    sample_frames_dir: Path | None,
) -> dict[str, Any]:
    frame_size = width * height * 3
    duration = float(scenes[-1]["time_range"][1])
    frame_count = int(round(duration * fps))
    out_path.parent.mkdir(parents=True, exist_ok=True)

    encoder_cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{width}x{height}",
        "-r",
        str(fps),
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        str(out_path),
    ]
    encoder = subprocess.Popen(encoder_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert encoder.stdin is not None

    samples: list[str] = []
    total_written = 0
    for scene_index, scene in enumerate(scenes):
        start, end = [float(v) for v in scene["time_range"]]
        scene_frames = int(round((end - start) * fps))
        decoder_cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-stream_loop",
            "-1",
            "-i",
            str(clip_paths[scene_index]),
            "-vf",
            f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ]
        decoder = subprocess.Popen(decoder_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert decoder.stdout is not None
        midpoint = scene_frames // 2
        for frame_in_scene in range(scene_frames):
            raw = decoder.stdout.read(frame_size)
            if len(raw) != frame_size:
                raise RuntimeError(f"Decoder ended early for {clip_paths[scene_index]}")
            t = (total_written + frame_in_scene) / fps
            img = Image.frombytes("RGB", (width, height), raw)
            img = overlay_scene(img, scene, t, duration, font_path)
            if sample_frames_dir and frame_in_scene == midpoint:
                sample_frames_dir.mkdir(parents=True, exist_ok=True)
                sample_path = sample_frames_dir / f"pattern-1-{scene['scene_id']}-{total_written + frame_in_scene:04d}.png"
                img.save(sample_path)
                samples.append(str(sample_path))
            encoder.stdin.write(img.tobytes())
        total_written += scene_frames
        decoder.kill()
        decoder.wait()

    encoder.stdin.close()
    stderr = encoder.stderr.read().decode("utf-8", errors="replace") if encoder.stderr else ""
    return_code = encoder.wait()
    return {
        "video_temp_path": str(out_path),
        "frame_count": frame_count,
        "frames_written": total_written,
        "ffmpeg_return_code": return_code,
        "ffmpeg_stderr_tail": stderr[-3000:],
        "sample_frames": samples,
    }


def mux_audio(video_path: Path, audio_path: Path, final_path: Path, duration: float, audio_duration: float) -> dict[str, Any]:
    target_audio = max(1.0, duration - 0.25)
    tempo = audio_duration / target_audio if audio_duration > target_audio else 1.0
    audio_filter = f"[1:a]asetpts=PTS-STARTPTS,{atempo_chain(tempo)},apad,atrim=0:{duration:.3f}[aout]"
    cmd = [
        "ffmpeg",
        "-y",
        "-i",
        str(video_path),
        "-i",
        str(audio_path),
        "-filter_complex",
        audio_filter,
        "-map",
        "0:v",
        "-map",
        "[aout]",
        "-t",
        f"{duration:.3f}",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
        str(final_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    return {
        "audio_input_duration_sec": audio_duration,
        "audio_tempo": tempo,
        "ffmpeg_return_code": result.returncode,
        "ffmpeg_stderr_tail": result.stderr[-3000:],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--pattern-id", type=int, default=1)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--font")
    parser.add_argument("--sample-frames", action="store_true")
    args = parser.parse_args()

    run_dir = args.run_dir
    plan = load_json(run_dir / "keyframe_i2v_plan.json")
    props = load_json(run_dir / "remotion_props.json")
    voice = load_json(run_dir / "voiceover_manifest.json")
    font_path = choose_font(args.font)
    width = int(props.get("width", 1080))
    height = int(props.get("height", 1920))
    fps = int(props.get("fps", 30))
    pattern = next((p for p in plan["patterns"] if int(p["pattern_id"]) == args.pattern_id), plan["patterns"][0])
    scenes = pattern["scenes"]
    duration = float(scenes[-1]["time_range"][1])
    final_path = args.out or run_dir / "videos" / f"pattern-{args.pattern_id}-production-i2v-fish-master.mp4"
    temp_video = run_dir / "videos" / f"pattern-{args.pattern_id}-production-i2v-text-temp.mp4"

    clip_paths = [run_dir / scene["i2v_clip"]["path"] for scene in scenes]
    missing = [str(path) for path in clip_paths if not path.exists()]
    if missing:
        raise SystemExit(f"missing I2V clips: {missing}")
    stem = next((s for s in voice.get("stems", []) if int(s.get("pattern_id", 0)) == args.pattern_id), None)
    if not stem:
        raise SystemExit("missing Fish Audio stem in voiceover_manifest.json")
    audio_path = run_dir / stem["audio_path"]
    if not audio_path.exists():
        raise SystemExit(f"missing audio: {audio_path}")

    samples_dir = run_dir / "frames_production" if args.sample_frames else None
    frame_report = render_video_frames(clip_paths, scenes, temp_video, width, height, fps, font_path, samples_dir)
    if frame_report["ffmpeg_return_code"] != 0:
        write_json(run_dir / "production_render_report.json", frame_report)
        return int(frame_report["ffmpeg_return_code"])
    audio_duration = ffprobe_duration(audio_path)
    mux_report = mux_audio(temp_video, audio_path, final_path, duration, audio_duration)

    report = {
        "renderer": "render_i2v_composite_ad.py",
        "output_video": str(final_path),
        "pattern_id": args.pattern_id,
        "width": width,
        "height": height,
        "fps": fps,
        "duration_sec": duration,
        "clip_inputs": [str(p) for p in clip_paths],
        "audio_input": str(audio_path),
        "font_path": font_path,
        "frame_render": frame_report,
        "audio_mux": mux_report,
        "sample_frames_dir": str(samples_dir) if samples_dir else "",
    }
    write_json(run_dir / "production_render_report.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(mux_report["ffmpeg_return_code"])


if __name__ == "__main__":
    raise SystemExit(main())
