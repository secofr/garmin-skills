#!/usr/bin/env python3
"""Render a Ledger-styled vertical video that accumulates Garmin run tracks."""

from __future__ import annotations

import argparse
import json
import math
import random
import subprocess
from datetime import date
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont


ROOT = Path(__file__).resolve().parents[1]
W, H, FPS, SECONDS = 1080, 1920, 30, 30
BG, SURFACE, TEXT, MUTED, BORDER, ACCENT = "#0f1210", "#171e19", "#f4f5ef", "#b4bcb3", "#3b453d", "#ffb224"
TRACK = "#718075"
FONT_SANS = ROOT / "fonts" / "IBMPlexSans-SemiBold.ttf"
FONT_MONO = ROOT / "fonts" / "IBMPlexMono-Bold.ttf"


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--finale-year")
    return parser.parse_args()


def font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


def glow_line(image: Image.Image, points: list[tuple[int, int]], color: str, width: int, blur: int, alpha: int = 210) -> None:
    if len(points) < 2:
        return
    mask = Image.new("L", image.size)
    ImageDraw.Draw(mask).line(points, fill=alpha, width=width, joint="curve")
    image.paste(ImageColor.getrgb(color), (0, 0, W, H), mask.filter(ImageFilter.GaussianBlur(blur)))


def finale_particles(routes, label):
    mask = Image.new("L", (W, H))
    ImageDraw.Draw(mask).text((540, 725), label, font=font(FONT_MONO, 350), anchor="mm", fill=255)
    destinations = [(x, y) for x in range(80, 1000, 5) for y in range(500, 950, 5)
                    if mask.getpixel((x, y))]
    sources = sorted(point for route in routes for point in route)
    rng = random.Random(2027)
    return [
        (sources[i * len(sources) // len(destinations)], target,
         rng.uniform(-205, 205), rng.uniform(-245, 110), rng.uniform(.65, 1.45),
         rng.choice((ACCENT, TEXT, "#78b6d8")))
        for i, target in enumerate(destinations)
    ]


def draw_finale(draw, particles, seconds):
    gather = min(1, max(0, seconds / 1.8))
    gather = gather * gather * (3 - 2 * gather)
    ignition = seconds - 1.8
    for (sx, sy), (tx, ty), vx, vy, lifetime, color in particles:
        x, y = sx + (tx - sx) * gather, sy + (ty - sy) * gather
        if ignition < 0:
            draw.ellipse((x-2, y-2, x+2, y+2), fill=TRACK)
        elif ignition < 1:
            radius = 3 if ignition < .18 else 2
            draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill=color)
            if ignition < .65 and lifetime > 1.35:
                draw.line((x, y, x + vx * ignition, y + vy * ignition), fill=ACCENT, width=2)
        else:
            t = ignition - 1
            if t >= lifetime:
                continue
            x += vx * t
            y += vy * t + 105 * t * t
            fade = 1 - t / lifetime
            rgb = tuple(round(a + (b-a)*fade) for a,b in zip(ImageColor.getrgb(SURFACE), ImageColor.getrgb(color)))
            draw.line((x-vx*.035, y-(vy+210*t)*.035, x, y), fill=rgb, width=2)


def normalize(route: list[dict[str, float]], box: tuple[int, int, int, int]) -> list[tuple[int, int]]:
    xs = [p["lon"] for p in route]
    ys = [p["lat"] for p in route]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    x_span = max(x1 - x0, 1e-8) * max(math.cos(math.radians(sum(ys) / len(ys))), 0.2)
    y_span = max(y1 - y0, 1e-8)
    left, top, right, bottom = box
    bw, bh = right - left, bottom - top
    scale = min(bw / x_span, bh / y_span) * 0.88
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return [
        (round((p["lon"] - cx) * max(math.cos(math.radians(cy)), 0.2) * scale + (left + right) / 2),
         round((cy - p["lat"]) * scale + (top + bottom) / 2))
        for p in route[:: max(1, len(route) // 700)]
    ]


def main() -> None:
    args = arguments()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    activities = [a for a in data["activities"] if len(a.get("route") or []) >= 2]
    if not activities:
        raise ValueError("No activities with GPS routes")
    routes = [normalize(a["route"], (80, 190, 1000, 1260)) for a in activities]
    gps_positions = [i for i, activity in enumerate(data["activities"])
                     if len(activity.get("route") or []) >= 2]
    cumulative = [0.0]
    for activity in data["activities"]:
        cumulative.append(cumulative[-1] + float(activity.get("distanceM") or 0))
    start_date = date.fromisoformat(data["startDate"])
    end_date = date.fromisoformat(data["endDate"])
    month_names = ("ЯНВ", "ФЕВ", "МАР", "АПР", "МАЙ", "ИЮН", "ИЮЛ", "АВГ", "СЕН", "ОКТ", "НОЯ", "ДЕК")
    period_label = f"{start_date.day} {month_names[start_date.month - 1]} — {end_date.day} {month_names[end_date.month - 1]}"
    year_label = str(end_date.year) if start_date.year == end_date.year else f"{start_date.year}–{end_date.year}"
    args.output.parent.mkdir(parents=True, exist_ok=True)

    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(args.output)],
        stdin=subprocess.PIPE,
    )
    assert proc.stdin is not None
    title_font = font(FONT_SANS, 34)
    label_font = font(FONT_SANS, 26)
    small_font = font(FONT_SANS, 22)
    year_font = font(FONT_MONO, 172)
    count_font = font(FONT_MONO, 78)
    stat_font = font(FONT_MONO, 42)
    reveal_frames = 24 * FPS
    particles = finale_particles(routes, args.finale_year) if args.finale_year else []
    for frame in range(FPS * SECONDS):
        image = Image.new("RGB", (W, H), BG)
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((40, 40, W - 40, H - 40), radius=6, fill=SURFACE, outline=BORDER, width=2)
        draw.text((80, 92), "RUNNING LEDGER", font=title_font, fill=ACCENT)
        progress = min(1.0, frame / max(1, reveal_frames - 1))
        shown_float = progress * len(routes)
        completed = min(len(routes), int(shown_float))
        finale_time = (frame - reveal_frames) / FPS - 0.6
        if particles and finale_time >= 0:
            draw_finale(draw, particles, finale_time)
        else:
            for idx in range(completed):
                draw.line(routes[idx], fill=TRACK, width=4, joint="curve")
        runs = len(data["activities"])
        distance = cumulative[-1]
        if frame < reveal_frames and completed < len(routes):
            fraction = shown_float - completed
            start = gps_positions[completed - 1] + 1 if completed else 0
            end = gps_positions[completed] + 1
            position = start + (end - start) * fraction
            runs = int(position)
            distance = cumulative[runs] + (position - runs) * (cumulative[runs + 1] - cumulative[runs])
            cut = min(len(routes[completed]), max(1, round(len(routes[completed]) * fraction)))
            if cut >= 2:
                glow_line(image, routes[completed][:cut], ACCENT, width=30, blur=18, alpha=175)
                glow_line(image, routes[completed][:cut], ACCENT, width=15, blur=8, alpha=225)
                draw = ImageDraw.Draw(image)
                draw.line(routes[completed][:cut], fill=ACCENT, width=9, joint="curve")
            # A bright wave runs along the route immediately after its active glow disappears.
            if completed > 0 and fraction < 0.42:
                previous = routes[completed - 1]
                head = min(len(previous), max(2, round(len(previous) * fraction / 0.42)))
                tail = max(0, head - max(10, len(previous) // 8))
                flash = previous[tail:head]
                if len(flash) >= 2:
                    glow_line(image, flash, TEXT, width=34, blur=20, alpha=215)
                    glow_line(image, flash, ACCENT, width=18, blur=8, alpha=245)
                    draw = ImageDraw.Draw(image)
                    draw.line(flash, fill=TEXT, width=8, joint="curve")
            count = min(len(routes), completed + (1 if fraction > 0 else 0))
        else:
            count = len(routes)
        draw.line((80, 1320, W - 80, 1320), fill=BORDER, width=2)
        draw.text((80, 1360), "ГОД В БЕГЕ", font=label_font, fill=ACCENT)
        draw.text((70, 1390), year_label, font=year_font, fill=TEXT)
        draw.line((650, 1400, 650, 1585), fill=BORDER, width=2)
        draw.text((690, 1392), str(count), font=count_font, fill=ACCENT)
        draw.text((690, 1480), "GPS-ТРЕКОВ", font=small_font, fill=MUTED)
        draw.text((690, 1520), period_label, font=small_font, fill=TEXT)
        draw.line((80, 1615, W - 80, 1615), fill=BORDER, width=2)
        draw.text((80, 1660), "ДИСТАНЦИЯ", font=label_font, fill=MUTED)
        draw.text((80, 1704), f"{distance / 1000:.1f} КМ", font=stat_font, fill=ACCENT)
        draw.text((570, 1660), "ВСЕГО ЗАБЕГОВ", font=label_font, fill=MUTED)
        draw.text((570, 1704), str(runs), font=stat_font, fill=TEXT)
        proc.stdin.write(image.tobytes())
        if frame % 90 == 0:
            print(f"Rendered {frame + 1}/{FPS * SECONDS}", flush=True)
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    print(args.output)


if __name__ == "__main__":
    main()
