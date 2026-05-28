#!/usr/bin/env python3
"""Render a deterministic 9:16 short-ad draft from scripts.json.

This is a no-API draft renderer for fast internal review. It deliberately keeps
important copy as local overlays and emits a silent master so audio licensing
does not block first-pass creative review.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

from PIL import Image, ImageDraw, ImageFont


Color = tuple[int, int, int]
BBox = tuple[int, int, int, int]


FONT_CANDIDATES = [
    "/System/Library/Fonts/ヒラギノ角ゴシック W8.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W7.ttc",
    "/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc",
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    "/Library/Fonts/Arial Unicode.ttf",
]

PALETTES: dict[str, tuple[Color, Color, Color, Color]] = {
    "hook": ((18, 31, 44), (34, 77, 97), (255, 102, 82), (246, 248, 241)),
    "pain_context": ((30, 34, 39), (78, 55, 62), (255, 184, 77), (248, 248, 240)),
    "belief_shift": ((16, 45, 48), (22, 92, 83), (57, 213, 152), (246, 250, 243)),
    "proof": ((20, 33, 58), (64, 80, 112), (110, 203, 255), (247, 248, 242)),
    "cta": ((28, 34, 30), (34, 91, 64), (255, 231, 122), (250, 250, 242)),
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def choose_font(explicit: Optional[str] = None) -> str:
    candidates = [explicit] if explicit else []
    candidates += FONT_CANDIDATES
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise FileNotFoundError("No Japanese-capable font found. Pass --font.")


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size=size)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def ease(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) * (1 - t)


def mix(c1: Color, c2: Color, t: float) -> Color:
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def background(width: int, height: int, top: Color, bottom: Color) -> Image.Image:
    small = Image.new("RGB", (1, height))
    pix = small.load()
    for y in range(height):
        pix[0, y] = mix(top, bottom, y / max(1, height - 1))
    return small.resize((width, height))


def text_bbox(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, fnt: ImageFont.FreeTypeFont, **kwargs: Any) -> BBox:
    return tuple(int(v) for v in draw.multiline_textbbox(xy, text, font=fnt, spacing=kwargs.get("spacing", 10)))


def draw_center_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    y: int,
    fnt: ImageFont.FreeTypeFont,
    fill: Color,
    width: int,
    stroke_fill: Optional[Color] = None,
    stroke_width: int = 0,
    spacing: int = 16,
) -> BBox:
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
        stroke_fill=stroke_fill,
    )
    return text_bbox(draw, (x, y), text, fnt, spacing=spacing)


def draw_pill(draw: ImageDraw.ImageDraw, box: BBox, fill: Color, outline: Color | None = None, radius: int = 28) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=3 if outline else 1)


def draw_header(draw: ImageDraw.ImageDraw, width: int, fnt: ImageFont.FreeTypeFont, accent: Color, light: Color) -> BBox:
    x, y = 96, 250
    draw_pill(draw, (x, y, x + 318, y + 62), fill=(255, 255, 255, 34), outline=accent, radius=31)
    draw.text((x + 28, y + 13), "AIデモエージェント", font=fnt, fill=light)
    return text_bbox(draw, (x + 28, y + 13), "AIデモエージェント", fnt)


def draw_caption(draw: ImageDraw.ImageDraw, text: str, width: int, y: int, fnt: ImageFont.FreeTypeFont, light: Color) -> BBox:
    lines = wrap_japanese(draw, text, fnt, max_width=760, max_lines=3)
    body = "\n".join(lines)
    return draw_center_text(draw, body, y, fnt, light, width, stroke_fill=(0, 0, 0), stroke_width=2, spacing=12)


def wrap_japanese(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont, max_width: int, max_lines: int) -> list[str]:
    text = " ".join(text.split())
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
        remaining = text[sum(len(line) for line in lines) :]
        if len(lines) == max_lines - 1 and len(remaining) > len(current):
            current = current.rstrip("、。") + "…"
        lines.append(current)
    return lines


def safe_box(props: dict[str, Any], platform: str, width: int, height: int) -> BBox:
    zones = props.get("safeZonesByPlatform", {}).get(platform, {})
    left = int(zones.get("left_px", 90))
    top = int(zones.get("top_px", 220))
    right = width - int(zones.get("right_px", 190))
    bottom = height - int(zones.get("bottom_px", 420))
    return left, top, right, bottom


def inside(inner: BBox, outer: BBox) -> bool:
    return inner[0] >= outer[0] and inner[1] >= outer[1] and inner[2] <= outer[2] and inner[3] <= outer[3]


def active_scene(scenes: list[dict[str, Any]], t: float) -> tuple[dict[str, Any], float]:
    for scene in scenes:
        start, end = [float(v) for v in scene["time_range"]]
        if start <= t < end:
            return scene, (t - start) / max(0.001, end - start)
    scene = scenes[-1]
    start, end = [float(v) for v in scene["time_range"]]
    return scene, 1.0 if t >= end else 0.0


def draw_metric_cards(draw: ImageDraw.ImageDraw, p: float, accent: Color, light: Color) -> None:
    labels = [("外注費", "+", 130), ("送信数", "+", 258), ("CPA", "?", 386)]
    for i, (label, value, y) in enumerate(labels):
        x = 130 + int(math.sin(p * math.pi + i) * 10)
        draw_pill(draw, (x, 780 + y, x + 820, 870 + y), fill=(255, 255, 255, 30), outline=(255, 255, 255, 88), radius=18)
        draw.text((x + 34, 803 + y), label, font=draw_metric_cards.label_font, fill=light)
        draw.text((x + 660, 795 + y), value, font=draw_metric_cards.value_font, fill=accent)
        bar_w = int((360 + i * 96) * ease(p))
        draw.rounded_rectangle((x + 220, 825 + y, x + 220 + bar_w, 846 + y), radius=10, fill=accent)


def draw_static_list(draw: ImageDraw.ImageDraw, p: float, accent: Color, light: Color) -> None:
    x, y = 116, 790
    draw_pill(draw, (x, y, x + 850, y + 430), fill=(255, 255, 255, 28), outline=(255, 255, 255, 86), radius=24)
    headers = ["会社", "状態", "優先度"]
    for i, h in enumerate(headers):
        draw.text((x + 42 + i * 265, y + 34), h, font=draw_static_list.small_font, fill=(205, 214, 210))
    for row in range(5):
        yy = y + 96 + row * 58
        draw.line((x + 36, yy - 16, x + 814, yy - 16), fill=(255, 255, 255, 42), width=2)
        stale = row in {1, 3}
        fill = (255, 210, 204) if stale else light
        draw.text((x + 42, yy), f"企業{row + 1}", font=draw_static_list.small_font, fill=fill)
        draw.text((x + 306, yy), "不明" if stale else "確認中", font=draw_static_list.small_font, fill=fill)
        draw.text((x + 572, yy), "低" if stale else "?", font=draw_static_list.small_font, fill=fill)
    warn_x = int(640 + math.sin(p * math.pi * 2) * 16)
    draw_pill(draw, (warn_x, y + 355, warn_x + 240, y + 410), fill=accent, radius=20)
    draw.text((warn_x + 28, y + 369), "タイミング不明", font=draw_static_list.small_font, fill=(30, 30, 30))


def draw_signals(draw: ImageDraw.ImageDraw, p: float, accent: Color, light: Color, width: int) -> None:
    cx, cy = width // 2, 1000
    for r in [120, 230, 340]:
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 255, 255, 48), width=3)
    chips = [("広告出稿", -1.1), ("求人急増", 0.25), ("資金調達", 1.45), ("Web行動", 2.6)]
    for label, angle in chips:
        rr = 300 - 85 * ease(p)
        x = int(cx + math.cos(angle + p * 0.7) * rr)
        y = int(cy + math.sin(angle + p * 0.7) * rr)
        draw_pill(draw, (x - 112, y - 34, x + 112, y + 34), fill=(255, 255, 255, 40), outline=accent, radius=28)
        tw = draw.textbbox((0, 0), label, font=draw_signals.small_font)[2]
        draw.text((x - tw // 2, y - 18), label, font=draw_signals.small_font, fill=light)
    draw.ellipse((cx - 82, cy - 82, cx + 82, cy + 82), fill=accent)
    draw.text((cx - 48, cy - 34), "NOW", font=draw_signals.now_font, fill=(20, 34, 31))


def draw_workflow(draw: ImageDraw.ImageDraw, p: float, accent: Color, light: Color) -> None:
    steps = [("リスト", "信号で抽出"), ("文面", "AI生成"), ("送信", "フォーム/メール"), ("ガード", "NG・重複")]
    for i, (title, sub) in enumerate(steps):
        y = 760 + i * 150
        x = 132 + int((1 - ease(min(1, p * 1.3 + i * 0.08))) * 90)
        draw_pill(draw, (x, y, x + 816, y + 110), fill=(255, 255, 255, 34), outline=(255, 255, 255, 92), radius=22)
        draw.ellipse((x + 34, y + 28, x + 88, y + 82), fill=accent)
        draw.text((x + 43, y + 41), "OK", font=draw_workflow.check_font, fill=(22, 35, 39))
        draw.text((x + 118, y + 22), title, font=draw_workflow.title_font, fill=light)
        draw.text((x + 368, y + 30), sub, font=draw_workflow.small_font, fill=(220, 226, 222))


def draw_end_card(draw: ImageDraw.ImageDraw, accent: Color, light: Color, width: int) -> list[BBox]:
    boxes: list[BBox] = []
    boxes.append(draw_center_text(draw, "AIデモエージェント", 520, draw_end_card.brand_font, light, width))
    boxes.append(draw_center_text(draw, "営業リスト作成ゼロで、\n“今動く企業”へ", 700, draw_end_card.head_font, light, width, stroke_fill=(0, 0, 0), stroke_width=2))
    pill = (140, 1040, width - 140, 1160)
    draw_pill(draw, pill, fill=accent, radius=38)
    label = "2日間無料トライアル"
    tw = draw.textbbox((0, 0), label, font=draw_end_card.cta_font)[2]
    draw.text(((width - tw) // 2, 1062), label, font=draw_end_card.cta_font, fill=(28, 31, 28))
    boxes.append(text_bbox(draw, ((width - tw) // 2, 1062), label, draw_end_card.cta_font))
    boxes.append(draw_center_text(draw, "example_agent.ai", 1240, draw_end_card.url_font, light, width))
    return boxes


def render_frame(
    width: int,
    height: int,
    scenes: list[dict[str, Any]],
    props: dict[str, Any],
    t: float,
    font_path: str,
) -> tuple[Image.Image, list[BBox], dict[str, Any]]:
    scene, p = active_scene(scenes, t)
    scene_id = scene["scene_id"]
    top, bottom, accent, light = PALETTES.get(scene_id, PALETTES["hook"])
    safe = safe_box(props, scenes[0].get("target_platform", "youtube_shorts"), width, height)
    critical_width = safe[0] + safe[2]
    img = background(width, height, top, bottom).convert("RGBA")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Moving ambient lines, kept behind text.
    for i in range(8):
        y = int(330 + i * 155 + math.sin(t * 0.9 + i) * 16)
        draw.line((90, y, width - 90, y - 80), fill=(*accent, 24), width=4)

    critical_boxes: list[BBox] = []
    if scene_id != "cta":
        critical_boxes.append(draw_header(draw, width, font(font_path, 29), accent, light))
        critical_boxes.append(
            draw_center_text(
                draw,
                scene["on_screen_text"],
                410,
                font(font_path, 78 if scene_id == "hook" else 66),
                light,
                critical_width,
                stroke_fill=(0, 0, 0),
                stroke_width=3,
                spacing=18,
            )
        )
        critical_boxes.append(draw_caption(draw, scene["spoken_line"], critical_width, 1320, font(font_path, 34), light))

    if scene_id == "hook":
        draw_metric_cards(draw, p, accent, light)
    elif scene_id == "pain_context":
        draw_static_list(draw, p, accent, light)
    elif scene_id == "belief_shift":
        draw_signals(draw, p, accent, light, width)
    elif scene_id == "proof":
        draw_workflow(draw, p, accent, light)
    elif scene_id == "cta":
        critical_boxes += draw_end_card(draw, accent, light, critical_width)

    progress = min(1.0, t / max(0.001, scenes[-1]["time_range"][1]))
    draw.rounded_rectangle((120, 1490, width - 120, 1506), radius=8, fill=(255, 255, 255, 38))
    draw.rounded_rectangle((120, 1490, 120 + int((width - 240) * progress), 1506), radius=8, fill=accent)

    debug = {
        "scene_id": scene_id,
        "time_sec": round(t, 3),
        "safe_box": safe,
        "critical_text_bboxes": critical_boxes,
        "critical_text_inside_safe_zone": all(inside(box, safe) for box in critical_boxes),
    }
    return Image.alpha_composite(img, overlay).convert("RGB"), critical_boxes, debug


def attach_fonts(font_path: str) -> None:
    draw_metric_cards.label_font = font(font_path, 36)
    draw_metric_cards.value_font = font(font_path, 52)
    draw_static_list.small_font = font(font_path, 30)
    draw_signals.small_font = font(font_path, 30)
    draw_signals.now_font = font(font_path, 42)
    draw_workflow.check_font = font(font_path, 22)
    draw_workflow.title_font = font(font_path, 42)
    draw_workflow.small_font = font(font_path, 32)
    draw_end_card.brand_font = font(font_path, 70)
    draw_end_card.head_font = font(font_path, 64)
    draw_end_card.cta_font = font(font_path, 50)
    draw_end_card.url_font = font(font_path, 38)


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--pattern-id", type=int, default=1)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--font")
    parser.add_argument("--sample-frames", action="store_true")
    args = parser.parse_args(argv)

    run_dir = args.run_dir
    scripts = load_json(run_dir / "scripts.json")
    props = load_json(run_dir / "remotion_props.json")
    font_path = choose_font(args.font)
    attach_fonts(font_path)

    width = int(props.get("width", 1080))
    height = int(props.get("height", 1920))
    fps = int(props.get("fps", 30))
    pattern = next((p for p in scripts["patterns"] if int(p["pattern_id"]) == args.pattern_id), scripts["patterns"][0])
    scenes = pattern["scenes"]
    for scene in scenes:
        scene["target_platform"] = pattern.get("target_platform", "youtube_shorts")
    duration = float(scenes[-1]["time_range"][1])
    frame_count = int(round(duration * fps))

    out_path = args.out or run_dir / "videos" / f"pattern-{pattern['pattern_id']}-local-motion-draft.mp4"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    frame_dir = run_dir / "frames"
    frame_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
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
        "-f",
        "lavfi",
        "-t",
        f"{duration:.3f}",
        "-i",
        "anullsrc=channel_layout=stereo:sample_rate=48000",
        "-shortest",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "aac",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    assert proc.stdin is not None

    diagnostics: list[dict[str, Any]] = []
    sample_times = [(float(s["time_range"][0]) + float(s["time_range"][1])) / 2 for s in scenes]
    sample_indexes = {int(round(t * fps)): t for t in sample_times}

    for frame_index in range(frame_count):
        t = frame_index / fps
        img, _boxes, debug = render_frame(width, height, scenes, props, t, font_path)
        diagnostics.append(debug)
        if args.sample_frames and frame_index in sample_indexes:
            img.save(frame_dir / f"pattern-{pattern['pattern_id']}-{debug['scene_id']}-{frame_index:04d}.png")
        proc.stdin.write(img.tobytes())
    proc.stdin.close()
    stderr = proc.stderr.read().decode("utf-8", errors="replace") if proc.stderr else ""
    return_code = proc.wait()

    safe_failures = [d for d in diagnostics if not d["critical_text_inside_safe_zone"]]
    report = {
        "renderer": "render_local_motion_ad.py",
        "output_video": str(out_path),
        "pattern_id": pattern["pattern_id"],
        "width": width,
        "height": height,
        "fps": fps,
        "duration_sec": duration,
        "frame_count": frame_count,
        "font_path": font_path,
        "audio": "silent AAC track generated with ffmpeg anullsrc",
        "critical_text_safe_zone_gate": {
            "status": "pass" if not safe_failures else "block",
            "failure_count": len(safe_failures),
            "sample_failures": safe_failures[:5],
        },
        "sample_frames_dir": str(frame_dir),
        "ffmpeg_return_code": return_code,
        "ffmpeg_stderr_tail": stderr[-4000:],
    }
    write_json(run_dir / "local_render_report.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if return_code != 0 or safe_failures:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
