#!/usr/bin/env python3
import json, subprocess, urllib.request
from PIL import Image, ImageDraw
from datetime import datetime

h = datetime.now().hour
CITY = "" # "Manila"
MAC = "FA:BA:C2:4F:FC:01"
PYPIXEL = "/home/pi/led-send/led_env/bin/pypixelcolor"
OUT = "/tmp/weather.png"
#BRIGHTNESS = 0.3   # 1.0 = full, 0.5 = half, 0.2 = very dim
BRIGHTNESS = 0.35 if (h >= 17 or h < 7) else 0.7

SIZE = 32
TOP_H = 20        # top block: rows 0-19
TEMP_SY = 4       # temperature height multiplier (5 * 4 = 20 rows)
FEELS_SY = 3      # smaller feels-like (5 * 3 = 15 rows)
BOT_SY = 2        # bottom row height multiplier (5 * 2 = 10 rows)
BOT_Y = SIZE - 5 * BOT_SY   # bottom row: rows 22-31

FONT = {
 "0": ["111","101","101","101","111"], "1": ["010","110","010","010","111"],
 "2": ["111","001","111","100","111"], "3": ["111","001","111","001","111"],
 "4": ["101","101","111","001","001"], "5": ["111","100","111","001","111"],
 "6": ["111","100","111","101","111"], "7": ["111","001","010","010","010"],
 "8": ["111","101","111","101","111"], "9": ["111","101","111","001","111"],
 "-": ["00","00","11","00","00"], ".": ["0","0","0","0","1"],
 "(": ["01","10","10","10","01"], ")": ["10","01","01","01","10"],
 "k": ["101","101","110","101","101"],
 "m": ["10001","11011","10101","10001","10001"],
 "/": ["001","001","010","100","100"],
 "h": ["100","100","111","101","101"],
 " ": ["0","0","0","0","0"],
}
# wind arrows, order: up, up-right, right, down-right, down, down-left, left, up-left
ARROWS = [
 ["00100","01110","10101","00100","00100"],
 ["00111","00011","00101","01000","10000"],
 ["00100","00010","11111","00010","00100"],
 ["10000","01000","00101","00011","00111"],
 ["00100","00100","10101","01110","00100"],
 ["00001","00010","10100","11000","11100"],
 ["00100","01000","11111","01000","00100"],
 ["11100","11000","10100","00010","00001"],
]
WHITE, YELLOW, BLUE, GRAY = (255,255,255), (255,200,0), (0,150,255), (170,170,170)
GREEN, ORANGE, RED = (80,255,0), (255,140,0), (255,50,50)

def text_width(s, scale):
    w = sum((len(FONT[ch][0]) + 1) * scale for ch in s if ch in FONT)
    return max(w - scale, 0)

def text(d, x, y, s, color, scale, scale_y=None):
    sy = scale_y if scale_y else scale
    for ch in s:
        g = FONT.get(ch)
        if not g:
            continue
        for r, row in enumerate(g):
            for c, v in enumerate(row):
                if v == "1":
                    d.rectangle([x+c*scale, y+r*sy,
                                 x+c*scale+scale-1, y+r*sy+sy-1], fill=color)
        x += (len(g[0]) + 1) * scale

def fit_row(d, y, groups, scale_y, total_w=SIZE):
    """groups = [(list_of_glyphs, color), ...]; drawn edge to edge, extra space
    is spread between the groups. The last group (unit) is dropped if too wide."""
    def gw(g):
        return sum(len(x[0]) for x in g) + (len(g) - 1)
    def base(gs):
        return sum(gw(g) for g, _ in gs) + (len(gs) - 1)
    if base(groups) > total_w and len(groups) > 2:
        groups = groups[:-1]
    b = len(groups) - 1
    extra = max(total_w - base(groups), 0)
    x = 0
    for i, (glyphs, color) in enumerate(groups):
        for j, g in enumerate(glyphs):
            for r, row in enumerate(g):
                for c, v in enumerate(row):
                    if v == "1":
                        d.rectangle([x+c, y+r*scale_y, x+c, y+r*scale_y+scale_y-1], fill=color)
            x += len(g[0]) + (1 if j < len(glyphs) - 1 else 0)
        if i < b:
            x += 1 + extra // b + (1 if i < extra % b else 0)

def cloud(d, ox, oy):
    d.ellipse([ox, oy+2, ox+4, oy+6], fill=GRAY)
    d.ellipse([ox+3, oy, ox+9, oy+5], fill=GRAY)
    d.rectangle([ox+2, oy+3, ox+7, oy+6], fill=GRAY)

def icon(d, code, ox, oy):
    if code == 113:                       # sunny
        d.ellipse([ox+1, oy+1, ox+8, oy+8], fill=YELLOW)
        for p in [(4,0),(5,0),(4,9),(5,9),(0,4),(0,5),(9,4),(9,5)]:
            d.point((ox+p[0], oy+p[1]), fill=YELLOW)
    elif code == 116:                     # partly cloudy
        d.ellipse([ox, oy, ox+4, oy+4], fill=YELLOW)
        cloud(d, ox+1, oy+3)
    elif code in (143, 248, 260):         # fog
        for i in (2, 5, 8):
            d.line([ox, oy+i, ox+9, oy+i], fill=GRAY)
    elif code in (200, 386, 389, 392, 395):   # thunder
        cloud(d, ox, oy)
        d.line([ox+5, oy+7, ox+3, oy+9], fill=YELLOW)
    elif code in (176,263,266,293,296,299,302,305,308,353,356,359):  # rain
        cloud(d, ox, oy)
        for p in [(2,8),(5,9),(7,8)]:
            d.point((ox+p[0], oy+p[1]), fill=BLUE)
    elif code in (179,227,230,323,326,329,332,335,338,368,371,
                  182,185,281,284,311,314,317,320,350,362,365,374,377):  # snow/sleet
        cloud(d, ox, oy)
        for p in [(2,8),(5,9),(7,8)]:
            d.point((ox+p[0], oy+p[1]), fill=WHITE)
    else:                                 # cloudy / unknown
        cloud(d, ox, oy+2)

req = urllib.request.Request(f"https://wttr.in/{CITY}?format=j1",
                             headers={"User-Agent": "curl/8"})
cur = json.load(urllib.request.urlopen(req, timeout=20))["current_condition"][0]
temp, feels = cur["temp_C"], cur["FeelsLikeC"]
code = int(cur["weatherCode"])
wind = cur["windspeedKmph"]
wdir = int(cur["winddirDegree"])

img = Image.new("RGB", (SIZE, SIZE), (0, 0, 0))
d = ImageDraw.Draw(img)

# ---- top block (rows 0-19): icon | temperature | feels-like ----
# try: feels in white brackets, same size -> else smaller + yellow -> else smaller temp too
attempts = [
    (2, "(" + feels + ")", WHITE, 2),
    (2, feels, YELLOW, 1),
    (1, feels, YELLOW, 1),
]
for temp_sx, fstr, fcol, fsx in attempts:
    temp_w, feels_w = text_width(temp, temp_sx), text_width(fstr, fsx)
    icon_w = SIZE - temp_w - feels_w - 2
    if icon_w >= 8:
        break
icon_w = max(min(icon_w, 13), 4)
gap_total = max(SIZE - icon_w - temp_w - feels_w, 0)
g1 = gap_total // 2

ic = Image.new("RGB", (10, 10), (0, 0, 0))          # draw icon small, stretch to fill
icon(ImageDraw.Draw(ic), code, 0, 0)
img.paste(ic.resize((icon_w, TOP_H), Image.NEAREST), (0, 0))

text(d, icon_w + g1, 0, temp, WHITE, temp_sx, TEMP_SY)    # temperature, rows 0-19
if fsx == 2:
    text(d, SIZE - feels_w, 0, fstr, fcol, 2, TEMP_SY)
else:
    text(d, SIZE - feels_w, TOP_H - 5 * FEELS_SY, fstr, fcol, 1, FEELS_SY)

# ---- bottom row (rows 22-31): wind arrow | speed | km/h, edge to edge ----
speed = int(wind)
scol = GREEN if speed < 20 else YELLOW if speed < 40 else ORANGE if speed < 60 else RED
arrow = ARROWS[round(((wdir + 180) % 360) / 45) % 8]     # arrow shows where the wind blows TO
fit_row(d, BOT_Y, [([arrow], WHITE),
                   ([FONT[c] for c in wind], scol),
                   ([FONT[c] for c in "km/h"], GRAY)], BOT_SY)

img = img.point(lambda v: int(v * BRIGHTNESS))
img.save(OUT)
subprocess.run([PYPIXEL, "-a", MAC, "-c", "send_image", OUT])

