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
PARTICLE_COLORS = {"ember": (60, 220, 60), "dust": (90, 255, 120)}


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
            L = rnd.randint(5, rows + 4)              # trail length (cells)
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
                    if 0 <= r
