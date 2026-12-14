#!/usr/bin/env python3
"""A pink beating heart with "MIHA" underneath, for a 32x32 iPixel LED panel.

Renders a looping animated GIF (heartbeat, soft highlight, twinkling
sparkles) and sends it to the panel with pypixelcolor.

Usage:
    python miha_heart.py                  # build + send
    python miha_heart.py --no-send        # only build /tmp/miha_heart.gif
    python miha_heart.py --slot 2         # also save to panel slot 2
    python miha_heart.py --brightness 0.6 # dimmer
"""
import argparse
import math
import os
import subprocess

from PIL import Image, ImageChops, ImageDraw, ImageFilter

# ---------------- settings ----------------
MAC = "FA:BA:C2:4F:FC:01"
PYPIXEL = "/home/pi/led-send/led_env/bin/pypixelcolor"
OUT = "/tmp/miha_heart.gif"

SIZE = 32          # panel is 32x32
SS = 8             # supersampling factor for smooth heart edges
FPS = 12           # playback speed
FRAMES = 12        # frames in one heartbeat loop
BRIGHTNESS = 1.0   # 1.0 = full, 0.5 = half

# double-thump heartbeat: rest, pump, pump ... rest
BEAT = [1.00, 1.05, 1.09, 1.03, 1.00, 1.06, 1.10, 1.04, 1.00, 1.00, 0.99, 1.00]

# heart geometry (upper part of the panel)
HEART_W = 28.0     # base width in pixels
HEART_H = 17.5     # base height in pixels
HEART_TOP = 1.5    # first row of the heart

# colours
BLACK = (0, 0, 0)
PINK_LIGHT = (255, 168, 205)
PINK_DEEP = (214, 18, 96)
RIM = (140, 0, 62)
GLOW = (255, 255, 255)
TWINKLE = (255, 232, 248)
TWINKLE_GLOW = (255, 150, 205)
TEXT_TOP = (255, 190, 222)
TEXT_BOT = (255, 36, 126)

# 3x5 pixel font
FONT = {
    "M": ["101", "111", "111", "101", "101"],
    "I": ["111", "010", "010", "010", "111"],
    "H": ["101", "101", "111", "101", "101"],
    "A": ["010", "101", "111", "101", "101"],
}
WORD = "MIHA"

# twinkles around the heart: (x, y, phase, cycles-per-loop)
TWINKLES = [
    (0, 2, 0.00, 2),
    (30, 4, 0.35, 3),
    (2, 17, 0.60, 2),
    (30, 16, 0.85, 1),
    (15, 0, 0.20, 1),
]
# ------------------------------------------


def lerp(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def heart_curve(n=360):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x, y))
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return pts, min(xs), max(xs), min(ys), max(ys)


HEART, XMIN, XMAX, YMIN, YMAX = heart_curve()

_cache = {}


def heart_layer(scale):
    """Render the heart at 32x32 with anti-aliased edges."""
    key = round(scale, 3)
    if key in _cache:
        return _cache[key]

    w, h = SIZE * SS, SIZE * SS
    cx, cy = SIZE / 2.0, HEART_TOP + HEART_H / 2.0

    def mapped(s):
        out = []
        for x, y in HEART:
            nx = (x - (XMIN + XMAX) / 2) / (XMAX - XMIN) * HEART_W * s
            ny = ((YMAX - y) / (YMAX - YMIN) - 0.5) * HEART_H * s
            out.append(((cx + nx) * SS, (cy + ny) * SS))
        return out

    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(mapped(scale), fill=255)

    inner = Image.new("L", (w, h), 0)
    ImageDraw.Draw(inner).polygon(mapped(scale * 0.90), fill=255)

    canvas = Image.new("RGB", (w, h), BLACK)
    rim = ImageChops.subtract(mask, inner)
    canvas.paste(RIM, (0, 0), rim)

    # vertical pink gradient inside the heart
    grad = Image.new("RGB", (w, h), BLACK)
    gd = ImageDraw.Draw(grad)
    top = HEART_TOP + (HEART_H * scale - HEART_H) / 2.0
    bottom = top + HEART_H * scale
    for yy in range(int(top * SS) - SS, int(bottom * SS) + SS):
        t = max(0.0, min(1.0, (yy / SS - top) / max(bottom - top, 1e-6)))
        gd.line([(0, yy), (w, yy)], fill=lerp(PINK_LIGHT, PINK_DEEP, t ** 0.85))
    canvas.paste(grad, (0, 0), inner)

    # soft specular highlight on the upper-left lobe
    hi = Image.new("L", (w, h), 0)
    hd = ImageDraw.Draw(hi)
    left = cx - HEART_W * scale / 2.0
    top_h = cy - HEART_H * scale / 2.0
    hx = left + 0.30 * HEART_W * scale
    hy = top_h + 0.32 * HEART_H * scale
    rx = 0.085 * HEART_W * scale
    ry = 0.070 * HEART_H * scale
    hd.ellipse([(hx - rx) * SS, (hy - ry) * SS, (hx + rx) * SS, (hy + ry) * SS], fill=205)
    hd.ellipse([(hx + rx * 0.8) * SS, (hy + ry * 1.1) * SS,
                (hx + rx * 1.9) * SS, (hy + ry * 2.0) * SS], fill=120)
    hi = ImageChops.multiply(hi.filter(ImageFilter.GaussianBlur(1.2 * SS)), inner)
    canvas.paste(GLOW, (0, 0), hi)

    layer = canvas.resize((SIZE, SIZE), Image.LANCZOS)
    _cache[key] = layer
    return layer


def draw_word(frame, pulse):
    d = ImageDraw.Draw(frame)
    x0, y0, scale = 1, 21, 2
    x = x0
    for ch in WORD:
        glyph = FONT[ch]
        for r, row in enumerate(glyph):
            col = lerp(TEXT_TOP, TEXT_BOT, r / 4.0)
            col = tuple(int(v * pulse) for v in col)
            for c, v in enumerate(row):
                if v == "1":
                    d.rectangle([x + c * scale, y0 + r * scale,
                                 x + c * scale + scale - 1, y0 + r * scale + scale - 1],
                                fill=col)
        x += (len(glyph[0]) + 1) * scale


def frame(f):
    scale = BEAT[f % FRAMES]
    img = Image.new("RGB", (SIZE, SIZE), BLACK)
    img.paste(heart_layer(scale), (0, 0))

    # twinkling sparkles (never over the heart)
    d = ImageDraw.Draw(img)
    for x, y, phase, cycles in TWINKLES:
        b = 0.5 + 0.5 * math.sin(2 * math.pi * (cycles * f / FRAMES + phase))
        b = b ** 2
        if b < 0.08:
            continue
        if img.getpixel((x, y)) != BLACK:
            continue
        d.point((x, y), fill=lerp(BLACK, TWINKLE, 0.35 + 0.65 * b))
        if b > 0.55:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if 0 <= nx < SIZE and 0 <= ny < SIZE and img.getpixel((nx, ny)) == BLACK:
                    d.point((nx, ny), fill=lerp(BLACK, TWINKLE_GLOW, 0.35 * b))

    # the name, pulsing with the beat
    pulse = 0.72 + 0.28 * ((scale - 0.99) / 0.11)
    draw_word(img, pulse)
    return img


def save_gif(frames, path, fps):
    montage = Image.new("RGB", (SIZE, SIZE * len(frames)))
    for i, fr in enumerate(frames):
        montage.paste(fr, (0, i * SIZE))
    pal = montage.quantize(colors=128)          # one shared palette = no flicker
    q = [fr.quantize(palette=pal, dither=0) for fr in frames]
    q[0].save(path, save_all=True, append_images=q[1:], duration=int(1000 / fps),
              loop=0, disposal=1, optimize=False)


def main():
    ap = argparse.ArgumentParser(description='Pink heart + "MIHA" for a 32x32 iPixel panel')
    ap.add_argument("--fps", type=float, default=FPS)
    ap.add_argument("--brightness", type=float, default=BRIGHTNESS)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--slot", type=int, default=0, help="save to this panel slot (1-10)")
    ap.add_argument("--no-send", action="store_true", help="only create the GIF")
    ap.add_argument("--preview", help="also write a zoomed-in PNG montage")
    a = ap.parse_args()

    frames = [frame(f) for f in range(FRAMES)]
    if a.brightness != 1.0:
        frames = [fr.point(lambda v: min(255, int(v * a.brightness))) for fr in frames]
    save_gif(frames, a.out, a.fps)
    print(f"{a.out}: {FRAMES} frames, {os.path.getsize(a.out) / 1024:.1f} KB")

    if a.preview:
        zoom = 8
        m = Image.new("RGB", (SIZE * zoom * FRAMES, SIZE * zoom), BLACK)
        for i, fr in enumerate(frames):
            m.paste(fr.resize((SIZE * zoom, SIZE * zoom), Image.NEAREST), (i * SIZE * zoom, 0))
        m.save(a.preview)
        print(f"preview: {a.preview}")

    if not a.no_send:
        cmd = [PYPIXEL, "-a", MAC, "-c", "send_image", a.out]
        if a.slot:
            cmd.append(f"save_slot={a.slot}")
        subprocess.run(cmd, check=False)


if __name__ == "__main__":
    main()
