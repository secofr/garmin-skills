#!/usr/bin/env python3
"""Render a 30-second vertical Garmin recap from a track export and its FIT archives."""

import argparse
import io
import json
import math
import subprocess
import zipfile
from bisect import bisect_right
from datetime import datetime
from pathlib import Path

import numpy as np
from fitparse import FitFile
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
W, H, FPS = 540, 960, 30
BG, PANEL, INK, SOFT, EDGE = "#0f1210", "#171e19", "#f4f5ef", "#b4bcb3", "#3b453d"
AMBER, BLUE, GREEN = "#ffb224", "#78b6d8", "#a2bd79"
PALETTE = np.array([[255, 178, 36], [162, 189, 121], [120, 182, 216]])
CENTER = np.array([270., 453.])


def font(size, mono=False):
    family = "IBMPlexMono-Bold" if mono else "IBMPlexSans-SemiBold"
    face = ImageFont.truetype(ROOT / "fonts" / f"{family}.ttf", size)
    if not mono:
        try:
            face.set_variation_by_name("SemiBold")
        except OSError:
            # The bundled workflow also supports a static SemiBold font.
            pass
    return face


def ease(x):
    x = float(np.clip(x, 0, 1))
    return x * x * (3 - 2 * x)


def decimal(x):
    return f"{x:.1f}".replace(".", ",")


def clock(seconds):
    seconds = round(seconds)
    return f"{seconds // 3600}:{seconds // 60 % 60:02}:{seconds % 60:02}"


def fit_track(archive):
    with zipfile.ZipFile(archive) as bundle:
        name = next(name for name in bundle.namelist() if name.lower().endswith(".fit"))
        fit = FitFile(io.BytesIO(bundle.read(name)))
    rows = []
    for record in fit.get_messages("record"):
        row = record.get_values()
        lat, lon, timestamp = (row.get(k) for k in ("position_lat", "position_long", "timestamp"))
        if lat is not None and lon is not None and timestamp is not None:
            rows.append((lat, lon, timestamp, row.get("enhanced_speed") or row.get("speed")))
    lat = np.array([row[0] for row in rows]) * np.pi / 2**31
    lon = np.array([row[1] for row in rows]) * np.pi / 2**31
    xy = np.stack((lon * np.cos(lat.mean()), -lat), axis=-1) * 6371000
    ts = np.array([(row[2] - rows[0][2]).total_seconds() for row in rows])
    dt = np.diff(ts, prepend=0)
    segment = np.linalg.norm(np.diff(xy, axis=0, prepend=xy[:1]), axis=1)
    inferred = np.divide(segment, dt, out=np.zeros_like(dt), where=dt > 0)
    speed = np.array([row[3] if row[3] is not None else inferred[i] for i, row in enumerate(rows)])
    speed = np.convolve(np.pad(speed, (4, 4), mode="edge"), np.ones(9) / 9, mode="valid")
    distance = np.cumsum(segment)
    keep = np.r_[True, np.diff(distance) > 0]
    axis = np.linspace(0, distance[-1], 241)
    shape = np.stack([np.interp(axis, distance[keep], a[keep]) for a in xy.T], axis=-1)
    shape -= (shape.max(0) + shape.min(0)) / 2
    shape /= max(np.ptp(shape, axis=0).max(), 1)
    pace = 1000 / np.maximum(np.interp(axis, distance[keep], speed[keep]), 0.1) / 60
    colors = np.stack([np.interp(pace, [4.67, 6, 8], channel) for channel in PALETTE.T], axis=-1)
    return shape, [tuple(color) for color in colors.astype(int).tolist()]


def label(draw, pos, value, size, fill=INK, anchor="la", mono=False):
    draw.text(pos, value, font=FONTS[size, mono], fill=fill, anchor=anchor)


def poly(draw, points, colors, width):
    pts = points.tolist()
    for i, (start, end) in enumerate(zip(pts, pts[1:])):
        draw.line((*start, *end), fill=colors[i], width=width)


def dot(draw, point, t, pulse=True, scale=1):
    x, y = point
    radius = 8 + 8 * (0.5 + 0.5 * math.sin(t * math.tau * 1.5)) if pulse else 9
    radius *= scale
    core = 4 * scale
    draw.ellipse((x-radius, y-radius, x+radius, y+radius), outline=AMBER, width=round(scale))
    draw.ellipse((x-core, y-core, x+core, y+core), fill=INK)


def fit_label(draw, name, x, y):
    for size in (32, 24, 20):
        if FONTS[size, False].getlength(name) <= 460:
            label(draw, (x, y), name, size)
            return
    while FONTS[20, False].getlength(name + "…") > 460:
        name = name[:-1]
    label(draw, (x, y), name + "…", 20)


def place(run):
    return run.get("locationName") or "Место не определено"


def project(points, plane, camera, tilt):
    """Project flat GPS geometry through a camera moving along the depth axis."""
    y = points[:, 1]
    depth = 690 + plane - camera + y * math.sin(tilt)
    perspective = 690 / np.maximum(depth, 150)
    return CENTER + np.column_stack((points[:, 0], y * math.cos(tilt))) * perspective[:, None]



def type_title(draw, t, year):
    face = FONTS[36, False]
    lines = (f"Мой {year} начался", "с одного шага")
    total = sum(map(len, lines))
    remaining = min(total, max(0, int((t-.05) * 25)))
    cursor = None
    for line, y, color in zip(lines, (563, 610), (INK, AMBER)):
        x = (W-face.getlength(line))/2
        visible = line[:remaining]
        draw.text((x, y), visible, font=face, fill=color, anchor="la")
        cursor = (x+face.getlength(visible)+5, y+20)
        if remaining < len(line):
            break
        remaining -= len(line)
    if int(t/.17) % 2 == 0:
        x, y = cursor
        draw.rectangle((x, y, x+12, y+12), fill=AMBER)


FONTS = {(size, mono): font(size, mono) for size in (12, 14, 16, 20, 24, 28, 32, 36, 44, 52, 164) for mono in (False, True)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("archives", type=Path)
    parser.add_argument("music", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    payload = json.loads(args.export.read_text())
    if payload["errors"]:
        raise ValueError("The Garmin export contains failed FIT downloads")
    rows = payload["activities"]
    runs = [r for r in rows if len(r["route"]) >= 2]
    if not runs:
        parser.error("the export has no GPS routes")
    hero = max(runs, key=lambda row: row["distanceM"] or 0)
    hero_index = runs.index(hero)
    tracks = [fit_track(args.archives / f"{run['activityId']}.zip") for run in runs]
    count = len(tracks)
    print(f"{len(rows)} runs, {count} routes", flush=True)

    intro_end = 1.6
    spacing = 255
    world = [shape * 340 for shape, _ in tracks]
    places = [place(run) for run in runs]

    # Give early routes more screen time and hold the longest route for 2.3 seconds.
    weights = np.power(np.linspace(1, .34, count), 1.8)
    weights[:2] *= 3
    weights[hero_index] *= 3.5
    durations = .092 + (20 - intro_end - 2.3 - .092 * count) * weights / weights.sum()
    ends = intro_end + np.cumsum(durations)
    ends[hero_index:] += 2.3
    starts = np.r_[intro_end, ends[:-1]]
    cols = math.ceil(math.sqrt(count * .77))
    cell = min(464 / cols, 460 / math.ceil(count / cols))
    grid_centers = np.array([(270 + (i % cols - (cols-1)/2) * cell, 284 + i // cols * cell) for i in range(count)])
    year = payload["startDate"][:4]
    mask = Image.new("L", (W, H))
    ImageDraw.Draw(mask).text((270, 460), year, font=FONTS[164, True], anchor="mm", fill=255, stroke_width=1)
    yy, xx = np.where(np.asarray(mask) > 150)
    rng = np.random.default_rng(2026)
    source = np.vstack([shape[::4] * (cell * .74) + center for (shape, _), center in zip(tracks, grid_centers)])
    target = np.column_stack((xx, yy))[rng.choice(len(xx), len(source), replace=False)].astype(float)
    target = target[np.argsort(target[:, 0])][np.argsort(np.argsort(source[:, 0]))]
    sparkle = [color for _, colors in tracks for color in colors[::4]]
    total_km = sum(r["distanceM"] or 0 for r in rows) / 1000
    hours = sum(r["durationSeconds"] or 0 for r in rows) / 3600

    audio_codec = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
        "stream=codec_name", "-of", "csv=p=0", str(args.music),
    ], text=True).strip()
    if not audio_codec:
        parser.error("music must contain an audio stream")
    audio_options = ["-c:a", "copy"] if audio_codec == "aac" else ["-c:a", "aac", "-b:a", "256k"]

    command = [
        "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}",
        "-framerate", str(FPS), "-i", "-", "-i", str(args.music), "-map", "0:v", "-map", "1:a",
        "-vf", "scale=1080:1920:flags=lanczos",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
        *audio_options, "-t", "30", "-movflags", "+faststart", str(args.output),
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
        for frame in range(30 * FPS):
            t = frame / FPS
            im = Image.new("RGB", (W, H), BG)
            d = ImageDraw.Draw(im)
            label(d, (36, 94), "ГОД ОДНОЙ ЛИНИЕЙ", 14, SOFT)
            label(d, (504, 94), year, 14, AMBER, "ra", True)
            d.line((36, 124, 504, 124), fill=EDGE)
            if t < intro_end:
                u = ease((t-1.10)/.50)
                opening = project(world[0][:1], 0, -spacing*.5, .61)[0]
                dot(d, CENTER + (opening-CENTER)*u, t, scale=3.5)
                type_title(d, t, year)
            elif t < 20:
                i = min(count-1, bisect_right(ends, t))
                _, colors = tracks[i]
                phase = (t-starts[i]) / durations[i]
                bridge = .22 if i else 0
                fraction = np.clip((phase-bridge) / (.80-bridge), 0, 1)
                k = min(239, int(fraction*240))
                point = world[i][k] + (world[i][k+1]-world[i][k]) * (fraction*240-k)
                advance = ease(phase)
                if i == hero_index:
                    advance = .5 * ease(phase/.25) + .5 * ease((phase-.84)/.16)
                camera = (i - .5 + advance) * spacing
                tilt = .61 - .35 * ease((t-17)/1.4) * (1-ease((t-19.30)/.65))
                for j in range(min(count-1, i+3), max(0, i-2)-1, -1):
                    if j == i:
                        continue
                    visibility = ease(1-abs(j*spacing-camera)/(spacing*3.35))
                    fade = .2 if j > i else .42
                    fade *= visibility
                    coords = project(world[j][::4], j*spacing, camera, tilt)
                    tint = [(int(15+(r-15)*fade), int(18+(g-18)*fade), int(16+(b-16)*fade))
                            for r, g, b in tracks[j][1][::4]]
                    poly(d, coords, tint, 2)
                if phase < bridge:
                    a = project(world[i-1][-1:], (i-1)*spacing, camera, tilt)[0]
                    b = project(world[i][:1], i*spacing, camera, tilt)[0]
                    lead = a+(b-a)*ease(phase/bridge)
                    d.line((*a, *lead), fill=SOFT, width=2)
                else:
                    coords = project(np.vstack((world[i][:k+1], point)), i*spacing, camera, tilt)
                    poly(d, coords, colors, 4)
                    lead = coords[-1]
                dot(d, lead, t, False)
                label(d, (36, 151), f"{i+1:02d} / {count:02d} GPS", 16, SOFT, mono=True)
                label(d, (504, 151), datetime.fromisoformat(runs[i]["startTimeLocal"]).strftime("%d.%m"), 16, INK, "ra", True)
                d.rounded_rectangle((36, 685, 504, 798), radius=6, fill=PANEL, outline=EDGE)
                current = runs[i]
                stamp = datetime.fromisoformat(current["startTimeLocal"]).strftime("%d.%m.%Y")
                label(d, (52, 699), "САМЫЙ ДЛИННЫЙ ЗАБЕГ" if i == hero_index else stamp, 14, AMBER if i == hero_index else SOFT)
                fit_label(d, places[i], 52, 720)
                label(d, (52, 773), f"{decimal(current['distanceM']/1000)} км   •   {clock(current['durationSeconds'])}" + (f"   •   {stamp}" if i == hero_index else ""), 16, INK, "lm", True)
                for x, color, value in [(36, AMBER, "4:40"), (200, GREEN, "6:00"), (364, BLUE, "8:00")]:
                    d.line((x, 830, x+24, 830), fill=color, width=3)
                    label(d, (x+32, 830), value + " /км", 12, SOFT, "lm", True)
            elif t < 25:
                u = ease((t-20)/.9)
                for i, ((shape, colors), center) in enumerate(zip(tracks, grid_centers)):
                    if i != count-1 and i/count > u:
                        continue
                    origin = CENTER + (center-CENTER)*u
                    scale = (cell*.74)*(0.5+0.5*u) if i != count-1 else 360*(1-u)+cell*.74*u
                    if i == hero_index and u > .98:
                        x, y = origin
                        d.rounded_rectangle((x-cell/2+2,y-cell/2+2,x+cell/2-2,y+cell/2-2), radius=6, outline=EDGE)
                    poly(d, shape[::3]*scale+origin, colors[::3], 2 if u > .94 else 3)
                for x, number, unit in [(36, len(rows), "забегов"), (200, total_km, "километров"), (364, hours, "часов")]:
                    label(d, (x, 756), str(round(u*number)) if unit=="забегов" else decimal(u*number), 36, AMBER if x==36 else INK, mono=True)
                    label(d, (x, 809), unit, 16, SOFT)
            else:
                u = ease((t-25)/1.9)
                resolved = ease((t-26.85)/.72)
                if resolved < 1:
                    for (x,y), color in zip(source+(target-source)*u, sparkle):
                        fill = tuple(round(bg+(c-bg)*(1-resolved)) for bg, c in zip((15,18,16), color))
                        d.ellipse((x-1.05,y-1.05,x+1.05,y+1.05),fill=fill)
                if t >= 26.85:
                    fill = tuple(round(bg+(c-bg)*resolved) for bg, c in zip((15,18,16), (244,245,239)))
                    label(d, (270, 460), year, 164, fill, "mm", True)
                if t >= 27:
                    dot(d, (270, 566), t)
                    label(d, (270, 625), "Продолжение следует", 28, INK, "ma")
            encoder.stdin.write(im.tobytes())
        encoder.stdin.close()
        if encoder.wait():
            raise SystemExit("FFmpeg failed")


if __name__ == "__main__":
    main()
