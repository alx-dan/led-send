#!/usr/bin/env python3
"""Digital rain (green character rain) for a 32x32 iPixel LED panel.

Builds a seamlessly looping animated GIF (falling characters, light glow,
particles, speed + intensity variations) and sends it with pypixelcolor.
The panel plays the GIF by itself, so the Pi only has to send it once.

Usage:
    python matrix_rain.py                 # build + send
    python matrix_rain.py --no-send       # only build /tmp/matrix_rain.gif
    python matrix_rain.py --glyph mini    # smaller 3x3 characters (more rows)
"""
import argparse, math, random, subprocess
from PIL import Image, ImageChops, ImageDraw, ImageFilter

# ---------------- settings ----------------
MAC = "FA:BA:C2:4F:FC:01"
PYPIXEL = "/home/pi/led-send/led_env/bin/pypixelcolor"
OUT = "/tmp/matrix_rain.gif"

SIZE = 32
FRAMES = 60          # frames in the loop (more = smoother but bigger to send)
FPS = 12             # playback speed
GLYPH = "chars"      # "chars" = 3x5 characters, "mini" = 3x3 characters
BRIGHTNESS = 1.0     # 1.0 = full, 0.5 = half
SEED = 7             # change for a different rain pattern

SWEEP = True         # soft light band that sweeps down once per loop
FLASHES = (1, 2)     # random number of green "light flashes" per loop
DUST = 14            # ambient twinkling particles per loop
# ------------------------------------------

GLYPHS5 = [
 ["111","101","101","101","111"], ["010","110","010","010","111"],
 ["111","001","111","100","111"], ["111","001","111","001","111"],
 ["101","101","111","001","001"], ["111","100","111","001","111"],
 ["111","100","111","101","111"], ["111","001","010","010","010"],
 ["111","101","111","101","111"], ["111","101","111","001","111"],
 ["111","010","010","010","010"], ["101","101","010","010","010"],
 ["010","101","111","101","101"], ["110","101","110","101","110"],
 ["011","100","100","100","011"], ["110","101","101","101","110"],
 ["111","100","110","100","111"], ["111","100","110","100","100"],
 ["101","101","111","101","101"], ["111","010","010","010","111"],
 ["001","001","001","101","010"], ["101","110","100","110","101"],
 ["100","100","100","100","111"], ["010","101","101","101","010"],
 ["110","101","110","100","100"], ["101","101","101","101","010"],
 ["000","010","111","010","000"], ["111","000","111","000","000"],
 ["101","010","101","010","101"], ["010","111","010","111","010"],
 ["100","010","001","010","100"], ["011","110","010","011","110"],
]
GLYPHS3 = [[g[0], g[2], g[4]] for g in GLYPHS5]
PARTICLE_COLORS = {"splash": (200, 255, 200), "ember": (60, 220, 60), "dust": (90, 255, 120)}


def head_color(i):
    return (int(170 * i), int(255 * i), int(170 * i))

def trail_color(i):
    return (int(30 * i * i), int(35 + 220 * i), int(25 * i * i))


def build(frames, glyph, seed, brightness):
    N = frames
    rnd = random.Random(seed)
    tau = 2 * math.pi
    gl = GLYPHS5 if glyph == "chars" else GLYPHS3
    gh = len(gl[0])
    cell_w, cell_h = 4, gh + 1
    cols, rows = SIZE // cell_w, SIZE // cell_h
    ox = (SIZE - (cols * cell_w - 1)) // 2
    oy = (SIZE - (rows * cell_h - 1)) // 2
    periods = [p for p in range(3, N // 2 + 1) if N % p == 0] or [N]

    # ---- one or two drops per column, each with its own speed / length / intensity ----
    col_info = []
    for c in range(cols):
        p = rnd.choice(periods)                       # how often this column's characters change
        seq = [[rnd.randrange(len(gl)) for _ in range(N // p)] for _ in range(rows)]
        drops = []
        for _ in range(rnd.choice([1, 1, 2])):
            L = rnd.randint(3, rows + 2)              # trail length (cells)
            span = rows + L
            k = rnd.choice([1, 1, 2, 2, 3])           # passes per loop = speed class
            v = span * k / N
            m = rnd.choice([1, 2, 3])
            drops.append(dict(
                L=L, span=span, v=v, off=rnd.uniform(0, span), m=m,
                a=rnd.uniform(0.25, 0.7) * v * N / (tau * m),   # speed wobble
                phi=rnd.uniform(0, tau),
                b=rnd.uniform(0.55, 1.0),             # base intensity
                j=rnd.choice([1, 2, 3]), pp=rnd.uniform(0, tau)))  # intensity pulsing
        col_info.append((p, seq, drops))

    def yu(d, f):                                      # head position, always moving down
        return d["off"] + d["v"] * f + d["a"] * math.sin(tau * d["m"] * f / N + d["phi"])

    # ---- particles (all periodic: age = (frame - start) % N) ----
    events = []
    for c, (p, seq, drops) in enumerate(col_info):
        cx = ox + c * cell_w
        for d in drops:
            thr = rows - 1                             # splash when the head reaches the floor
            for f in range(N):
                if math.floor((yu(d, f) - thr) / d["span"]) > math.floor((yu(d, f - 1) - thr) / d["span"]):
                    for _ in range(rnd.randint(3, 6)):
                        events.append(dict(s=f, x=cx + 1 + rnd.uniform(-1, 1), y=oy + rows * cell_h - 2,
                                           vx=rnd.uniform(-0.9, 0.9), vy=-rnd.uniform(0.8, 2.0), g=0.22,
                                           life=rnd.randint(9, 14), kind="splash"))
            for _ in range(rnd.randint(2, 5)):         # embers shed by the head
                f = rnd.randrange(N)
                h = math.floor(yu(d, f) % d["span"])
                if 0 <= h < rows:
                    events.append(dict(s=f, x=cx + rnd.randint(0, 2), y=oy + h * cell_h + gh,
                                       vx=rnd.uniform(-0.25, 0.25), vy=rnd.uniform(0.1, 0.5), g=0.03,
                                       life=rnd.randint(6, 11), kind="ember"))
    for _ in range(DUST):                              # ambient dust
        events.append(dict(s=rnd.randrange(N), x=rnd.uniform(0, SIZE - 1), y=rnd.uniform(0, SIZE - 1),
                           vx=rnd.uniform(-0.15, 0.15), vy=rnd.uniform(0.0, 0.25), g=0.0,
                           life=rnd.randint(4, 8), kind="dust"))
    flashes = [rnd.randrange(N) for _ in range(rnd.randint(*FLASHES))]

    def render(f):
        img = Image.new("RGB", (SIZE, SIZE))
        px = img.load()
        light = Image.new("RGB", (SIZE, SIZE))
        lp = light.load()

        # characters
        for c, (p, seq, drops) in enumerate(col_info):
            cells = {}
            for d in drops:
                head = int(yu(d, f) % d["span"])
                inten = d["b"] * (0.85 + 0.15 * math.sin(tau * d["j"] * f / N + d["pp"]))
                for i in range(d["L"]):
                    r = head - i
                    if 0 <= r < rows:
                        I = inten * (1 - i / d["L"]) ** 1.6
                        if I > cells.get(r, (0, False))[0]:
                            cells[r] = (I, i == 0)
            for r, (I, is_head) in cells.items():
                if I < 0.06:
                    continue
                g = seq[r][(f // p) % len(seq[r])]
                col = head_color(I) if is_head else trail_color(I)
                x0, y0 = ox + c * cell_w, oy + r * cell_h
                for yy, row in enumerate(gl[g]):
                    for xx, ch in enumerate(row):
                        if ch == "1":
                            px[x0 + xx, y0 + yy] = col
                            k = 1.0 if is_head else 0.45
                            lp[x0 + xx, y0 + yy] = tuple(int(v * k) for v in col)

        # light: soft glow around heads and trails
        light = light.filter(ImageFilter.GaussianBlur(1.4)).point(lambda v: int(v * 0.8))
        img = ImageChops.add(img, light)

        # light: sweeping band
        if SWEEP:
            sw = Image.new("RGB", (SIZE, SIZE))
            sd = ImageDraw.Draw(sw)
            ys = f / N * (SIZE + 8) - 4
            for y in range(SIZE):
                a = int(46 * math.exp(-((y - ys) / 1.8) ** 2))
                if a > 1:
                    sd.line([(0, y), (SIZE - 1, y)], fill=(a // 5, a, a // 5))
            img = ImageChops.add(img, sw)

        # light: flashes
        w = sum(0.5 * math.exp(-((f - f0) % N) / 2.5) for f0 in flashes if (f - f0) % N < 9)
        if w > 0.02:
            img = ImageChops.add(img, Image.new("RGB", (SIZE, SIZE), (int(30 * w), int(110 * w), int(30 * w))))

        # particles
        pp_ = img.load()
        for e in events:
            age = (f - e["s"]) % N
            if age >= e["life"]:
                continue
            x = e["x"] + e["vx"] * age
            y = e["y"] + e["vy"] * age + 0.5 * e["g"] * age * age
            ix, iy = int(round(x)), int(round(y))
            if 0 <= ix < SIZE and 0 <= iy < SIZE:
                fade = (1 - age / e["life"]) ** 1.2
                col = tuple(int(v * fade) for v in PARTICLE_COLORS[e["kind"]])
                pp_[ix, iy] = tuple(max(a, b) for a, b in zip(pp_[ix, iy], col))

        # global breathing + brightness
        gb = (0.88 + 0.12 * math.sin(tau * f / N)) * brightness
        return img.point(lambda v: min(255, int(v * gb)))

    return render


def save_gif(frames, path, fps):
    montage = Image.new("RGB", (SIZE, SIZE * len(frames)))
    for i, fr in enumerate(frames):
        montage.paste(fr, (0, i * SIZE))
    pal = montage.quantize(colors=96)                  # one shared palette = smaller file
    q = [fr.quantize(palette=pal, dither=0) for fr in frames]
    q[0].save(path, save_all=True, append_images=q[1:], duration=int(1000 / fps),
              loop=0, disposal=1, optimize=False)


def main():
    ap = argparse.ArgumentParser(description="Digital rain for a 32x32 iPixel panel")
    ap.add_argument("--frames", type=int, default=FRAMES)
    ap.add_argument("--fps", type=float, default=FPS)
    ap.add_argument("--glyph", choices=["chars", "mini"], default=GLYPH)
    ap.add_argument("--brightness", type=float, default=BRIGHTNESS)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--slot", type=int, default=0, help="save to this panel slot (1-...)")
    ap.add_argument("--no-send", action="store_true", help="only create the GIF")
    a = ap.parse_args()

    render = build(a.frames, a.glyph, a.seed, a.brightness)
    save_gif([render(f) for f in range(a.frames)], a.out, a.fps)
    import os
    print(f"{a.out}: {a.frames} frames, {os.path.getsize(a.out) / 1024:.1f} KB")

    if not a.no_send:
        cmd = [PYPIXEL, "-a", MAC, "-c", "send_image", a.out]
        if a.slot:
            cmd.append(f"save_slot={a.slot}")
        subprocess.run(cmd)


if __name__ == "__main__":
    main()
