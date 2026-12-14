#!/usr/bin/env python3
"""Funny waving Santa for a 32x32 iPixel LED panel.

Builds a looping animated GIF (waving arm, jiggling belly, hop, swinging
pompom, blinking, "HO HO HO" pop-ups, falling snow) and sends it with
pypixelcolor. The panel plays the GIF by itself.

Usage:
    python santa.py                  # build + send
    python santa.py --no-send        # only build /tmp/santa.gif
    python santa.py --brightness 0.5 # dimmer
"""
import argparse, os, random, subprocess
from PIL import Image

# ---------------- settings ----------------
MAC = "FA:BA:C2:4F:FC:01"
PYPIXEL = "/home/pi/led-send/led_env/bin/pypixelcolor"
OUT = "/tmp/santa.gif"

FPS = 10             # playback speed
BRIGHTNESS = 1.0     # 1.0 = full, 0.5 = half
SNOWFLAKES = 14      # number of falling snowflakes
SEED = 3             # changes the snow pattern
# ------------------------------------------

SIZE, N = 32, 32     # N = frames in the loop (keep 32 so the snow loops cleanly)

RED = (225, 15, 15); WHITE = (255, 255, 255); SKIN = (255, 200, 160)
BROWN = (150, 85, 30); GOLD = (255, 210, 0); BELT = (70, 70, 70)
PINK = (255, 110, 110); SNOW = (215, 230, 255); YEL = (255, 225, 0)
BLACK = (0, 0, 0)

FONT = {"H": ["101", "101", "111", "101", "101"],
        "O": ["111", "101", "101", "101", "111"]}


def make_flakes(count, seed):
    rnd = random.Random(seed)
    return [(rnd.randrange(SIZE), rnd.randrange(SIZE), rnd.choice([1, 1, 2]),
             rnd.choice([SNOW, (120, 140, 190)])) for _ in range(count)]


def frame(f, flakes):
    img = Image.new("RGB", (SIZE, SIZE), BLACK)
    px = img.load()

    def p(x, y, c):
        if 0 <= x < SIZE and 0 <= y < SIZE:
            px[x, y] = c

    def r(x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                p(x, y, c)

    # snow + ground
    for x, y0, s, c in flakes:
        p(x, (y0 + s * f) % SIZE, c)
    r(0, 30, 31, 31, SNOW)

    # timing
    dy = -1 if f % 8 in (2, 3) else 0                 # little hop
    jig = 1 if (f // 2) % 2 == 0 else 0               # belly jiggle
    sway = [-1, 0, 1, 0][(f // 4) % 4]                # pompom swing
    wave = (f // 2) % 2                               # arm pose
    ho = ("L" if 2 <= f < 6 or 18 <= f < 22 else "R" if 10 <= f < 14 else None)
    blink = f in (26, 27)

    def q(x, y, c):
        p(x, y + dy, c)

    def R(x0, y0, x1, y1, c):
        r(x0, y0 + dy, x1, y1 + dy, c)

    # boots + legs
    R(12, 27, 14, 27, RED); R(18, 27, 20, 27, RED)
    R(11, 28, 14, 29, BROWN); R(18, 28, 21, 29, BROWN)
    # coat
    R(10, 17, 22, 17, RED); R(8, 18, 24, 25, RED); R(10, 26, 22, 26, RED)
    if jig:
        R(7, 21, 7, 24, RED); R(25, 21, 25, 24, RED)
    R(9, 26, 23, 26, WHITE)                           # hem
    R(8 - jig, 22, 24 + jig, 23, BELT)                # belt
    R(15, 22, 17, 23, GOLD)                           # buckle
    R(16, 22, 16, 23, BELT)
    R(16, 18, 16, 21, WHITE); R(16, 24, 16, 25, WHITE)  # front trim
    # right arm (down)
    R(25, 18, 26, 22, RED); R(25, 23, 26, 24, WHITE)
    # waving arm
    if wave == 0:
        for (x, yy) in [(9, 18), (8, 18), (8, 17), (7, 17), (7, 16), (6, 16), (6, 15), (5, 15), (5, 14)]:
            q(x, yy, RED); q(x + 1, yy, RED); q(x, yy + 1, RED)
        R(4, 11, 6, 13, WHITE)
    else:
        for (x, yy) in [(9, 18), (8, 18), (8, 17), (7, 17), (6, 17), (5, 17), (5, 16), (4, 16)]:
            q(x, yy, RED); q(x, yy + 1, RED); q(x + 1, yy, RED)
        R(2, 14, 4, 16, WHITE)
    # head
    R(12, 10, 20, 12, SKIN)
    R(11, 13, 21, 15, WHITE); R(12, 16, 20, 16, WHITE); R(13, 17, 19, 17, WHITE)
    R(14, 18, 18, 18, WHITE); R(15, 19, 17, 19, WHITE)   # beard
    if not blink:
        q(14, 11, BLACK); q(18, 11, BLACK)            # eyes
    q(16, 12, PINK); q(13, 12, (255, 130, 120)); q(19, 12, (255, 130, 120))
    if ho:
        R(15, 15, 17, 16, (120, 0, 0))                # open mouth
    else:
        R(15, 15, 17, 15, (220, 50, 50))
    # hat
    R(15 + sway, 2, 17 + sway, 2, RED); R(14, 3, 18, 3, RED); R(13, 4, 19, 4, RED)
    R(12, 5, 20, 6, RED); R(11, 7, 21, 7, RED)
    R(11, 8, 21, 9, WHITE)                            # brim
    R(14 + sway * 2, 0, 15 + sway * 2, 1, WHITE)      # pompom
    # HO!
    if ho:
        x0 = 1 if ho == "L" else 24
        for i, ch in enumerate("HO"):
            for yy, row in enumerate(FONT[ch]):
                for xx, v in enumerate(row):
                    if v == "1":
                        p(x0 + i * 4 + xx, 4 + yy, YEL)
    return img


def save_gif(frames, path, fps):
    montage = Image.new("RGB", (SIZE, SIZE * len(frames)))
    for i, fr in enumerate(frames):
        montage.paste(fr, (0, i * SIZE))
    pal = montage.quantize(colors=64)                 # one shared palette = smaller file
    q = [fr.quantize(palette=pal, dither=0) for fr in frames]
    q[0].save(path, save_all=True, append_images=q[1:], duration=int(1000 / fps),
              loop=0, disposal=1, optimize=False)


def main():
    ap = argparse.ArgumentParser(description="Funny waving Santa for a 32x32 iPixel panel")
    ap.add_argument("--fps", type=float, default=FPS)
    ap.add_argument("--brightness", type=float, default=BRIGHTNESS)
    ap.add_argument("--snow", type=int, default=SNOWFLAKES)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--slot", type=int, default=0, help="save to this panel slot (1-...)")
    ap.add_argument("--no-send", action="store_true", help="only create the GIF")
    a = ap.parse_args()

    flakes = make_flakes(a.snow, a.seed)
    frames = [frame(f, flakes).point(lambda v: min(255, int(v * a.brightness))) for f in range(N)]
    save_gif(frames, a.out, a.fps)
    print(f"{a.out}: {N} frames, {os.path.getsize(a.out) / 1024:.1f} KB")

    if not a.no_send:
        cmd = [PYPIXEL, "-a", MAC, "-c", "send_image", a.out]
        if a.slot:
            cmd.append(f"save_slot={a.slot}")
        subprocess.run(cmd)


if __name__ == "__main__":
    main()
