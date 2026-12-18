"""Generate an original looping liquid-chrome humanoid background video."""
from __future__ import annotations

import math
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

W, H = 960, 540
FPS, FRAMES = 24, 120


def silhouette(frame: int) -> Image.Image:
    phase = 2 * math.pi * frame / FRAMES
    # The right-hand placement intentionally leaves a clean black text field.
    cx = 690 + math.sin(phase) * 4
    turn = math.sin(phase) * 0.12
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)
    head_rx = 83 + 10 * math.cos(phase)
    head_cy = 178 + math.sin(phase) * 2
    d.ellipse((cx - head_rx, head_cy - 108, cx + head_rx, head_cy + 108), fill=255)
    # Narrow neck widening into a broad, sculptural upper torso.
    d.polygon([
        (cx - 47, 247), (cx + 48, 247), (cx + 65, 306),
        (cx + 210 + turn * 40, 357), (cx + 265, 540),
        (cx - 255, 540), (cx - 210 + turn * 35, 357), (cx - 64, 306),
    ], fill=255)
    shoulder = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(shoulder)
    sd.ellipse((cx - 286, 310, cx + 286, 655), fill=255)
    mask = ImageChops.lighter(mask, shoulder)
    return mask


def frame(number: int) -> Image.Image:
    phase = 2 * math.pi * number / FRAMES
    mask = silhouette(number)
    cx = 690 + math.sin(phase) * 4
    out = Image.new("RGB", (W, H), (0, 0, 0))
    lines = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lines)
    pixels = mask.load()
    # Fine horizontal ribbons, bent by a slow liquid wave and a moving studio light.
    for y in range(62, H, 2):
        xs = [x for x in range(W) if pixels[x, y] > 0]
        if not xs:
            continue
        left, right = min(xs), max(xs)
        points = []
        for x in range(left, right + 1, 3):
            wave = 7 * math.sin(y * 0.055 + phase * 2.0 + x * 0.010)
            wave += 3 * math.sin(x * 0.032 - phase)
            yy = y + wave
            if 0 <= int(yy) < H and pixels[x, int(yy)] > 0:
                points.append((x, yy))
        if len(points) < 2:
            continue
        # Narrow bright ridges separated by deep liquid-metal shadow lines.
        light = (math.sin((y * 0.018) + phase * 1.4) + math.sin(x * 0.009 - phase)) * .5
        base = int(72 + max(0, light) * 120)
        blue = int(10 + max(0, math.sin(x * .012 + phase)) * 35)
        alpha = 220 if y % 4 == 0 else 165
        ld.line(points, fill=(min(255, base + 42), min(255, base + 45), min(255, base + blue), alpha), width=1)

    # Soft travelling reflection and a cool rim, clipped to the sculpture.
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    beam_x = 610 + math.sin(phase) * 130
    gd.ellipse((beam_x - 120, 55, beam_x + 80, 520), fill=(235, 241, 255, 65))
    gd.ellipse((cx - 240, 300, cx + 240, 510), fill=(95, 137, 255, 28))
    glow = glow.filter(ImageFilter.GaussianBlur(24))
    clipped = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    clipped.paste(glow, mask=mask)
    lines = Image.alpha_composite(clipped, lines)
    out = Image.composite(lines.convert("RGB"), out, mask)
    return out


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    target = root / "static" / "metal-human-background.mp4"
    target.parent.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg") or r"C:\Program Files\BlueStacks_nxt\ffmpeg.exe"
    command = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
        "-r", str(FPS), "-i", "-", "-vf", "scale=1920:1080:flags=lanczos,format=yuv420p",
        "-c:v", "libopenh264", "-b:v", "4M", "-movflags", "+faststart", str(target),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    try:
        for i in range(FRAMES):
            process.stdin.write(frame(i).tobytes())
    finally:
        process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg could not encode the generated frames")
    print(f"Generated {target} ({target.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
