#!/usr/bin/env python3
"""Self-contained animated Santa for a 32x32 iPixel LED panel.

Contains all 8 pixel-art frames directly in code (no external PNG required),
adds soft LED glow, snow particles, and light sweeps, and sends the looping
GIF via pypixelcolor.

Usage:
    python santa_led.py              # build + send
    python santa_led.py --no-send    # only build /tmp/santa_led.gif
"""
import argparse, math, random, subprocess
from PIL import Image, ImageChops, ImageDraw, ImageFilter

# ---------------- settings ----------------
MAC = "40:3B:A2:27:73:78"
PYPIXEL = "/home/pi/led-send/led_env/bin/pypixelcolor"
OUT = "/tmp/santa_led.gif"

SIZE = 32
FRAMES = 48          # multiple of 8 so the 8-frame sprite cycle loops cleanly
FPS = 8              # playback speed
BRIGHTNESS = 0.5     # 1.0 = full, 0.5 = half
SEED = 7             # change for different snow/twinkle patterns

SWEEP = True         # soft warm light band sweeping down once per loop
FLASHES = (1, 2)     # random subtle festive light flashes per loop
EXTRA_SNOW = 14      # extra ambient falling snow particles

SAVE_SLOT = 1
# ------------------------------------------

PALETTE = {
    ".": (0, 0, 0),         # off / black background
    "R": (220, 20, 20),     # Santa red (hat & suit)
    "W": (255, 255, 255),   # white (trim, beard, snow floor)
    "S": (245, 185, 145),   # face skin tone
    "P": (240, 125, 125),   # rosy cheeks
    "E": (35, 15, 15),      # eyes / mouth dark
    "G": (65, 65, 65),      # dark gray belt
    "Y": (245, 215, 20),    # yellow ("HO" & belt buckle)
    "B": (150, 80, 30),     # brown boots
    "C": (140, 175, 235),   # ice-blue snowflake
}

# Shared static parts across all 8 frames (rows 0..31, 32 chars wide)
HAT_AND_FACE = [
    "................................", # 0
    "................................", # 1
    "................................", # 2
    "..............RRRRRR............", # 3: curved hat top
    ".............RRRRRRRR...........", # 4: hat body + droop start
    "............RRRRRRRRRWW.........", # 5: hat droop + pom-pom top
    "...........RRRRRRRRRWWWW........", # 6: hat + round pom-pom middle
    "...........RRRRRRRRRRWW.........", # 7: hat + pom-pom bottom
    "..........RRRRRRRRRRRR..........", # 8: hat base
    "..........WWWWWWWWWWWW..........", # 9: hat white trim
    "..........WWWWWWWWWWWW..........", # 10: hat white trim
    "...........SSSSSSSSSS...........", # 11: forehead
    "...........SSESSSSESS...........", # 12: symmetrical 1x2 eyes (top)
    "..........PSSESSSSESSP..........", # 13: symmetrical 1x2 eyes (bottom) + cheeks
    "..........WWWWWWWWWWWW..........", # 14: mustache
    ".........WWWWWWWWWWWWWW.........", # 15: beard
]

TORSO_AND_FLOOR = [
    "..........RRRRRRRRRRRR..........", # 21
    ".........RRRRRRRRRRRRRR.........", # 22
    ".........GGGGGGYYGGGGGG.........", # 23
    ".........GGGGGGYYGGGGGG.........", # 24
    ".........RRRRRRRRRRRRRR.........", # 25
    "..........WWWWWWWWWWWW..........", # 26
    "...........BBB....BBB...........", # 27
    "..........BBBB....BBBB..........", # 28
    "................................", # 29
    "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW", # 30
    ".WWWWWWWWWWWWWWWWWWWWWWWWWWWWWW.", # 31
]

# Dynamic middle rows (rows 16..20) for the 4 waving arm & beard/mouth poses
POSES = {
    # Pose A: Hand high (rows 15-17), right arm down
    "up": [
        "....WWW..WWWWWWWWWWWWWW.........", # 16
        "....WWW...WWWWWWWWWWWW..........", # 17
        ".....RRR...RRRRRRRRRR...........", # 18
        "......RRRRRRRRRRRRRRRR..........", # 19
        ".......RRRRRRRRRRRRRRRR.........", # 20
    ],
    # Pose B: Hand mid (rows 17-19), right arm out
    "mid": [
        ".........WWWWWWWWWWWWWW.........", # 16
        "..WWW.....WWWWWWWWWWWW..........", # 17
        "..WWW......RRRRRRRRRR...........", # 18
        "...RRR....RRRRRRRRRRRR..........", # 19
        "....RRRRRRRRRRRRRRRRRRR.........", # 20
    ],
    # Pose C: Hand slightly lower (rows 18-20)
    "low": [
        ".........WWWWWWWWWWWWWW.........", # 16
        "..........WWWWWWWWWWWW..........", # 17
        "..WWW......RRRRRRRRRR...........", # 18
        "..WWW.....RRRRRRRRRRRR..........", # 19
        "...RRRRRRRRRRRRRRRRRRRR.........", # 20
    ],
}

# Frame specifications: (pose_key, mouth_open, hand_high_tip, ho_x_offset, baked_snow)
FRAME_SPECS = [
    ("up",  False, True,  None, [(1, 21), (2, 8), (6, 26), (25, 25), (27, 15)]),
    ("mid", True,  False, 2,    [(3, 27), (10, 6), (22, 27), (27, 23)]),
    ("mid", True,  False, 2,    [(2, 7), (7, 27), (25, 5), (28, 21)]),
    ("up",  True,  True,  2,    [(1, 23), (8, 7), (24, 26), (28, 13)]),
    ("mid", False, False, 24,   [(5, 6), (8, 28), (22, 5), (26, 26)]),
    ("up",  True,  True,  24,   [(2, 22), (11, 28), (20, 4), (25, 25)]),
    ("mid", True,  False, 2,    [(4, 27), (13, 6), (23, 27), (26, 16)]),
    ("mid", False, False, None, [(3, 24), (11, 7), (12, 28), (26, 26)]),
]

HO_BITMAP = [
    "Y.Y.YYY",
    "Y.Y.Y.Y",
    "YYY.Y.Y",
    "Y.Y.Y.Y",
    "Y.Y.YYY",
]


def generate_base_sprites():
    """Builds the 8 base 32x32 RGB frames procedurally from the pixel map."""
    sprites = []
    for pose_key, mouth_open, high_tip, ho_x, snow_pts in FRAME_SPECS:
        grid = [list(row) for row in (HAT_AND_FACE + POSES[pose_key] + TORSO_AND_FLOOR)]

        # Top tip of raised hand in row 15
        if high_tip:
            grid[15][4:7] = ["W", "W", "W"]

        # Subtle mouth animation in the beard (row 16)
        if mouth_open:
            grid[16][15:17] = ["E", "E"]

        # Place yellow "HO" text in rows 4..8 when active
        if ho_x is not None:
            for dy, line in enumerate(HO_BITMAP):
                for dx, ch in enumerate(line):
                    if ch == "Y" and 0 <= ho_x + dx < SIZE:
                        grid[4 + dy][ho_x + dx] = "Y"

        # Place baked-in background snow speckles on empty pixels
        for sy, sx in snow_pts:
            if 0 <= sy < SIZE and 0 <= sx < SIZE and grid[sy][sx] == ".":
                grid[sy][sx] = "C"

        img = Image.new("RGB", (SIZE, SIZE))
        px = img.load()
        for y in range(SIZE):
            for x in range(SIZE):
                px[x, y] = PALETTE[grid[y][x]]
        sprites.append(img)
    return sprites


def build(frames, seed, brightness):
    base_sprites = generate_base_sprites()
    num_sprites = len(base_sprites)
    N = frames
    rnd = random.Random(seed)
    tau = 2 * math.pi

    # ---- periodic extra snow particles ----
    events = []
    for _ in range(EXTRA_SNOW):
        events.append(dict(
	            s=rnd.randrange(N),
            x=rnd.uniform(0, SIZE - 1),
            y=rnd.uniform(0, SIZE - 4),
            vx=rnd.uniform(-0.15, 0.15),
            vy=rnd.uniform(0.15, 0.40),
            life=rnd.randint(8, 16),
            color=rnd.choice([(180, 210, 255), (255, 255, 255), (140, 180, 240)])
        ))

    flashes = [rnd.randrange(N) for _ in range(rnd.randint(*FLASHES))]

    def render(f):
        sprite_idx = (f * num_sprites // N) % num_sprites
        img = base_sprites[sprite_idx].copy()

        # Soft LED bloom/glow around lit pixels
        glow = img.filter(ImageFilter.GaussianBlur(1.2)).point(lambda v: int(v * 0.45))
        img = ImageChops.add(img, glow)

        # Gentle festive light sweep
        if SWEEP:
            sw = Image.new("RGB", (SIZE, SIZE))
            sd = ImageDraw.Draw(sw)
            ys = f / N * (SIZE + 8) - 4
            for y in range(SIZE):
                a = int(26 * math.exp(-((y - ys) / 2.0) ** 2))
                if a > 1:
                    sd.line([(0, y), (SIZE - 1, y)], fill=(a, int(a * 0.9), int(a * 0.7)))
            img = ImageChops.add(img, sw)

        # Subtle warm flashes
        w = sum(0.35 * math.exp(-((f - f0) % N) / 2.5) for f0 in flashes if (f - f0) % N < 9)
        if w > 0.02:
            img = ImageChops.add(img, Image.new("RGB", (SIZE, SIZE), (int(45 * w), int(35 * w), int(15 * w))))

        # Falling/twinkling snow particles on empty background pixels
        pp = img.load()
        for e in events:
            age = (f - e["s"]) % N
            if age >= e["life"]:
                continue
            x = e["x"] + e["vx"] * age + 0.35 * math.sin(tau * age / 8.0)
            y = e["y"] + e["vy"] * age
            ix, iy = int(round(x)), int(round(y))
            if 0 <= ix < SIZE and 0 <= iy < SIZE - 2:
                if max(pp[ix, iy]) < 40:
                    fade = math.sin(math.pi * (age / e["life"]))
                    pp[ix, iy] = tuple(int(v * fade) for v in e["color"])

        if brightness < 1.0:
            img = img.point(lambda v: int(v * brightness))

        return img

    return [render(f) for f in range(N)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT, help="Output GIF path")
    ap.add_argument("--frames", type=int, default=FRAMES)
    ap.add_argument("--fps", type=int, default=FPS)
    ap.add_argument("--brightness", type=float, default=BRIGHTNESS)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--no-send", action="store_true", help="Build GIF without sending to panel")
    args = ap.parse_args()

    imgs = build(args.frames, args.seed, args.brightness)
    duration_ms = int(1000 / args.fps)

    imgs[0].save(
        args.out,
        save_all=True,
        append_images=imgs[1:],
        duration=duration_ms,
        loop=0,
        disposal=2,
    )
    print(f"Saved {len(imgs)}-frame GIF to {args.out}")

    if not args.no_send:
        cmd = [
            PYPIXEL,
            "-a", MAC,
            "-c", "send_image",
            args.out,
            f"save_slot={SAVE_SLOT}"
        ]

        print(f"Sending Santa to memory slot {SAVE_SLOT}:")
        print(" ".join(cmd))
        subprocess.run(cmd, check=True)
        print(f"Santa uploaded to slot {SAVE_SLOT}.")
    else:
        print("No-send mode: GIF generated, panel unchanged.")

if __name__ == "__main__":
    main()


