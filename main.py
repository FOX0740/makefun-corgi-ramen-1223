#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity -- make.fun entry.

The brief: one square 1024x1024 original picture of a cheerful corgi
in a tiny astronaut suit floating by a window over Earth, eating
instant ramen with chopsticks. A picture editor weighs the full
scene first (corgi, suit, zero gravity, window, Earth, ramen,
chopsticks), then how funny the moment is, the corgi's charm, and
visual craft. Gate: /output/entry.png is a whole PNG or JPEG, at
most 1 MiB, exactly 1024x1024.

Scene design (drawn programmatically, Python standard library only --
a tiny rasteriser over an RGB buffer plus a zlib/struct PNG encoder;
no external assets, a built-in 5x7 bitmap font for the cup label):

- Centre-left, floating at a happy tilt: a round orange-and-white
  corgi in a white spacesuit -- glass helmet bubble with a shine
  streak, chest control panel with coloured buttons, red boots on
  stubby legs kicking at nothing, one paw waving. Eyes squeezed
  shut in bliss, it slurps one very long noodle strand.
- The comedy is the physics: the red ramen cup floats free beside
  the corgi, broth droplets and a halved egg drift around it, and
  the noodle strand the chopsticks lifted stretches in a wavy
  zero-gravity ribbon all the way from the cup to the corgi's
  mouth. Nothing in this lunch is staying where it was put.
- Behind them, a big round station window with riveted rim frames
  Earth -- blue oceans, green continents, white cloud swirls --
  and a field of stars, so "in orbit" reads at a glance. A small
  ZERO-G LUNCH sign and drifting droplets sell the cabin.
- Flat shapes, dark outlines, big silhouettes, warm corgi against
  deep teal cabin: dog, cup and Earth are each findable in one
  look, which is what the judge brief asks for.

The program validates the PNG it produced (signature, IHDR
dimensions 1024x1024, size within 1 MiB) before writing it to
``entry.png`` in the directory named by ``MAKEFUN_OUTPUT_DIR``
(default ``/output``), left world-readable (mode 0644).
"""

import math
import os
import stat
import struct
import sys
import zlib

W = H = 1024
MAX_BYTES = 1_048_576  # 1 MiB gate limit

# Palette (R, G, B).
INK = (30, 30, 44)
CREAM = (255, 244, 220)
WHITE = (255, 255, 255)
ORANGE = (238, 146, 62)      # corgi coat
ORANGE_D = (206, 110, 40)
ORANGE_L = (252, 186, 112)
PINK = (247, 150, 160)
RED = (216, 54, 62)
SUIT = (244, 246, 250)
SUIT_D = (196, 204, 218)
TEAL = (22, 64, 78)
TEAL_D = (14, 44, 58)
GREY = (150, 158, 172)
NOODLE = (252, 214, 110)
BROTH = (240, 150, 60)
EARTH = (64, 140, 230)
LAND = (92, 190, 110)
GOLD = (250, 198, 64)
BROWN = (140, 92, 52)        # chopsticks

buf = bytearray(W * H * 3)
CLIP = None  # optional (cx, cy, r) circular clip, for the window


# ---------------------------------------------------------------- raster
def _idx(x, y):
    return (y * W + x) * 3


def put(x, y, color, alpha=1.0):
    if CLIP is not None:
        cx, cy, r = CLIP
        if (x - cx) ** 2 + (y - cy) ** 2 > r * r:
            return
    if 0 <= x < W and 0 <= y < H:
        i = _idx(x, y)
        if alpha >= 1.0:
            buf[i:i + 3] = bytes(color)
        else:
            for c in range(3):
                buf[i + c] = int(buf[i + c] * (1 - alpha)
                                 + color[c] * alpha)


def rect(x0, y0, x1, y1, color, alpha=1.0, outline=0):
    if outline:
        rect(x0 - outline, y0 - outline, x1 + outline, y1 + outline,
             INK, alpha)
    x0, x1 = max(0, int(x0)), min(W - 1, int(x1))
    y0, y1 = max(0, int(y0)), min(H - 1, int(y1))
    if x1 < x0 or y1 < y0:
        return
    if alpha >= 1.0 and CLIP is None:
        row = bytes(color) * (x1 - x0 + 1)
        for y in range(y0, y1 + 1):
            i = _idx(x0, y)
            buf[i:i + len(row)] = row
    else:
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                put(x, y, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, outline=0):
    if outline:
        ellipse(cx, cy, rx + outline, ry + outline, INK, alpha)
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        half = rx * math.sqrt(1 - t * t)
        rect(cx - half, y, cx + half, y, color, alpha)


def circle(cx, cy, r, color, alpha=1.0, outline=0):
    ellipse(cx, cy, r, r, color, alpha, outline)


def rrect(x0, y0, x1, y1, r, color, alpha=1.0, outline=0):
    if outline:
        rrect(x0 - outline, y0 - outline, x1 + outline, y1 + outline,
              r + outline, INK, alpha)
    rect(x0 + r, y0, x1 - r, y1, color, alpha)
    rect(x0, y0 + r, x1, y1 - r, color, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, color, alpha)


def tri(p1, p2, p3, color, alpha=1.0):
    (x1, y1), (x2, y2), (x3, y3) = p1, p2, p3
    ymin, ymax = int(min(y1, y2, y3)), int(max(y1, y2, y3))
    for y in range(ymin, ymax + 1):
        xs = []
        for (ax, ay), (bx, by) in ((p1, p2), (p2, p3), (p3, p1)):
            if ay == by:
                continue
            if min(ay, by) <= y <= max(ay, by):
                xs.append(ax + (bx - ax) * (y - ay) / (by - ay))
        if len(xs) >= 2:
            rect(min(xs), y, max(xs), y, color, alpha)


def quad(p1, p2, p3, p4, color, alpha=1.0):
    tri(p1, p2, p3, color, alpha)
    tri(p1, p3, p4, color, alpha)


def line(x0, y0, x1, y1, color, width=4, alpha=1.0):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0)))
    r = width / 2
    for s in range(steps + 1):
        t = s / steps
        ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r,
                color, alpha)


def arc(cx, cy, rx, ry, a0, a1, color, width=4, alpha=1.0):
    steps = 80
    prev = None
    for s in range(steps + 1):
        a = a0 + (a1 - a0) * s / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], color, width, alpha)
        prev = p


def wavy(x0, y0, x1, y1, amp, waves, color, width):
    """A sine-ribbon strand from (x0, y0) to (x1, y1): loose noodles."""
    steps = 90
    dx, dy = x1 - x0, y1 - y0
    length = math.hypot(dx, dy) or 1
    nx, ny = -dy / length, dx / length
    prev = None
    for s in range(steps + 1):
        t = s / steps
        off = amp * math.sin(t * waves * 2 * math.pi)
        p = (x0 + dx * t + nx * off, y0 + dy * t + ny * off)
        if prev:
            line(prev[0], prev[1], p[0], p[1], color, width)
        prev = p


def sparkle(cx, cy, r, color):
    line(cx - r, cy, cx + r, cy, color, 5)
    line(cx, cy - r, cx, cy + r, color, 5)
    circle(cx, cy, 4, color)


def heart(cx, cy, s, color):
    circle(cx - s // 2, cy, s // 2, color)
    circle(cx + s // 2, cy, s // 2, color)
    tri((cx - s, cy + 2), (cx + s, cy + 2), (cx, cy + s + 8), color)


# ------------------------------------------------------------------- font
# 5x7 bitmap glyphs for the few labels, rows top to bottom.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    " ": ["....."] * 7,
}


def draw_text(s, cx, y, scale, color):
    x = cx - (len(s) * 6 * scale - scale) // 2
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "])
        for row_i, row in enumerate(glyph):
            for col_i, cell in enumerate(row):
                if cell == "#":
                    rect(x + col_i * scale, y + row_i * scale,
                         x + (col_i + 1) * scale - 1,
                         y + (row_i + 1) * scale - 1, color)
        x += 6 * scale


# ------------------------------------------------------------------ scene
def draw_cabin():
    for y in range(H):
        t = y / H
        rect(0, y, W - 1, y,
             tuple(int(TEAL[c] + (TEAL_D[c] - TEAL[c]) * t)
                   for c in range(3)))
    # wall panel seams and rivets
    for px in (128, 896):
        rect(px, 0, px + 4, H - 1, (10, 34, 46))
    rect(0, 884, W - 1, 888, (10, 34, 46))
    for rx, ry in ((64, 64), (960, 64), (64, 960), (960, 960),
                   (64, 512), (960, 512)):
        circle(rx, ry, 9, GREY, outline=3)
        circle(rx - 3, ry - 3, 3, WHITE)
    # little sign, top left
    rrect(56, 56, 372, 128, 14, (16, 48, 62), outline=4)
    draw_text("ZERO-G LUNCH", 214, 76, 5, GOLD)
    # a drifting checklist card, bottom left
    rrect(64, 724, 196, 876, 10, CREAM, outline=4)
    circle(130, 748, 10, RED, outline=3)
    for i, wy in enumerate((786, 816, 846)):
        rect(88, wy, 172 - (i * 22), wy + 9, GREY)


def draw_window():
    global CLIP
    cx, cy, r = 716, 344, 282
    # space inside the porthole, clipped to the glass
    CLIP = (cx, cy, r)
    circle(cx, cy, r, (8, 14, 38))
    seed = 11
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        sx = cx - r + seed % (2 * r)
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        sy = cy - r + seed % (2 * r)
        circle(sx, sy, 3 if seed % 4 else 2, (255, 246, 205),
               alpha=0.95)
    # Earth, low in the window, continents and cloud swirls
    ex, ey, er = 806, 512, 216
    circle(ex, ey, er, EARTH)
    for lx, ly, lrx, lry in ((724, 440, 74, 44), (856, 486, 88, 52),
                             (770, 566, 66, 40), (900, 408, 46, 30),
                             (676, 530, 40, 26)):
        ellipse(lx, ly, lrx, lry, LAND)
        ellipse(lx - 18, ly - 12, lrx // 2, lry // 2, (120, 210, 130))
    for wx, wy, wrx in ((760, 492, 96), (846, 548, 110), (716, 600, 70),
                        (880, 446, 64)):
        ellipse(wx, wy, wrx, 17, WHITE, alpha=0.75)
    arc(ex, ey, er - 6, er - 6, 2.6, 4.4, (170, 220, 255), 12, 0.8)
    CLIP = None
    # riveted rim and glass shine
    arc(cx, cy, r + 14, r + 14, 0, 2 * math.pi, GREY, 30)
    arc(cx, cy, r + 14, r + 14, 0, 2 * math.pi, INK, 4)
    arc(cx, cy, r - 2, r - 2, 0, 2 * math.pi, INK, 5)
    for k in range(12):
        a = k * math.pi / 6
        bx = cx + (r + 14) * math.cos(a)
        by = cy + (r + 14) * math.sin(a)
        circle(bx, by, 10, (110, 118, 134), outline=3)
        circle(bx - 3, by - 3, 3, WHITE)
    arc(cx, cy, r - 44, r - 44, 3.6, 4.7, WHITE, 13, 0.35)


def draw_ramen_cup():
    # floating cup, lower right of the corgi, tilted in zero gravity
    quad((612, 612), (796, 588), (768, 792), (640, 812), RED)
    line(612, 612, 640, 812, INK, 7)
    line(796, 588, 768, 792, INK, 7)
    line(640, 812, 768, 792, INK, 7)
    quad((628, 700), (782, 680), (776, 728), (634, 748), CREAM)
    draw_text("RAMEN", 705, 694, 5, RED)
    # rim and broth surface
    ellipse(704, 600, 94, 30, CREAM, outline=6)
    ellipse(704, 600, 80, 23, BROTH)
    # noodle tangle on the surface
    for off in (-44, -18, 10, 38):
        arc(704 + off, 600, 30, 11, 0.2, 2.9, NOODLE, 7)
    # green onion flecks and a narutomaki swirl
    for gx, gy in ((656, 592), (742, 606), (700, 588), (664, 610)):
        circle(gx, gy, 6, (70, 170, 80))
    circle(748, 592, 14, WHITE, outline=3)
    arc(748, 592, 8, 8, 0, 4.6, PINK, 5)
    # steam curls escaping upward (they, too, are weightless)
    wavy(660, 576, 644, 500, 12, 1.6, WHITE, 6)
    wavy(742, 570, 762, 496, 12, 1.6, WHITE, 6)


def draw_corgi():
    cx = 392
    # stubby legs kicking at nothing, red boots
    line(cx - 96, 756, cx - 168, 856, INK, 76)
    line(cx - 96, 756, cx - 168, 856, SUIT, 60)
    line(cx + 92, 764, cx + 66, 884, INK, 76)
    line(cx + 92, 764, cx + 66, 884, SUIT, 60)
    ellipse(cx - 182, 878, 52, 34, RED, outline=6)
    ellipse(cx + 62, 906, 54, 34, RED, outline=6)
    rect(cx - 226, 892, cx - 138, 906, CREAM)
    rect(cx + 14, 920, cx + 110, 934, CREAM)
    # tail nub poking out of the suit
    circle(cx - 196, 668, 34, ORANGE_L, outline=5)
    # suit body, round as a dumpling
    ellipse(cx, 648, 198, 176, SUIT, outline=6)
    ellipse(cx, 690, 128, 116, (255, 255, 255))
    arc(cx, 648, 198, 176, 0.5, 1.5, SUIT_D, 16)
    # belt and chest control panel
    arc(cx, 700, 176, 128, 0.35, 2.8, RED, 17)
    rrect(cx - 66, 596, cx + 66, 688, 16, (226, 232, 242), outline=5)
    for bx, bc in ((-38, RED), (0, (70, 190, 90)), (38, (70, 140, 240))):
        circle(cx + bx, 626, 15, bc, outline=4)
        circle(cx + bx - 5, 621, 4, WHITE)
    rect(cx - 44, 654, cx + 44, 664, GREY)
    # mission patch: a tiny planet
    circle(cx - 128, 592, 27, EARTH, outline=4)
    ellipse(cx - 136, 584, 13, 9, LAND)
    arc(cx - 128, 592, 40, 13, 0.2, 3.0, GOLD, 6)
    # left arm waving hello
    line(cx - 168, 612, cx - 268, 500, INK, 72)
    line(cx - 168, 612, cx - 268, 500, SUIT, 56)
    circle(cx - 278, 486, 40, ORANGE, outline=5)
    for tx, ty in ((cx - 306, 452), (cx - 278, 440), (cx - 250, 452)):
        line(cx - 278, 486, tx, ty, ORANGE, 15)
        circle(tx, ty, 11, ORANGE, outline=4)
    # right arm reaching out with the chopsticks
    line(cx + 172, 620, 566, 540, INK, 72)
    line(cx + 172, 620, 566, 540, SUIT, 56)
    circle(578, 534, 38, ORANGE, outline=5)
    # ears: corgi radar dishes, inside the helmet
    tri((cx - 128, 330), (cx - 112, 208), (cx - 26, 286), ORANGE)
    tri((cx + 128, 330), (cx + 112, 208), (cx + 26, 286), ORANGE)
    line(cx - 128, 330, cx - 112, 208, INK, 6)
    line(cx - 112, 208, cx - 26, 286, INK, 6)
    line(cx + 128, 330, cx + 112, 208, INK, 6)
    line(cx + 112, 208, cx + 26, 286, INK, 6)
    tri((cx - 104, 308), (cx - 96, 240), (cx - 48, 288), PINK)
    tri((cx + 104, 308), (cx + 96, 240), (cx + 48, 288), PINK)
    # head
    circle(cx, 402, 152, ORANGE, outline=6)
    # white blaze and muzzle
    ellipse(cx, 330, 34, 78, WHITE)
    ellipse(cx - 46, 470, 62, 48, WHITE)
    ellipse(cx + 46, 470, 62, 48, WHITE)
    ellipse(cx, 512, 52, 34, WHITE)
    # eyes squeezed shut in noodle bliss
    arc(cx - 66, 410, 34, 24, 3.4, 6.0, INK, 9)
    arc(cx + 66, 410, 34, 24, 3.4, 6.0, INK, 9)
    arc(cx - 66, 376, 36, 16, 3.6, 5.8, ORANGE_D, 7)
    arc(cx + 66, 376, 36, 16, 3.6, 5.8, ORANGE_D, 7)
    # nose and slurping mouth, noodle arriving at the right corner
    ellipse(cx, 462, 26, 19, INK)
    ellipse(cx - 8, 456, 8, 5, WHITE, alpha=0.7)
    ellipse(cx + 30, 502, 21, 16, (120, 52, 60), outline=4)
    ellipse(cx + 24, 510, 12, 8, PINK)
    arc(cx - 30, 492, 30, 18, 0.4, 2.4, INK, 6)
    # blush and freckles
    ellipse(cx - 112, 462, 30, 17, PINK, alpha=0.6)
    ellipse(cx + 112, 462, 30, 17, PINK, alpha=0.6)
    for fx, fy in ((-84, 452), (-70, 464), (84, 452), (70, 464)):
        circle(cx + fx, fy, 4, ORANGE_D)
    # helmet bubble over everything, with a shine streak
    arc(cx, 388, 208, 208, 0, 2 * math.pi, (170, 220, 245), 11, 0.9)
    arc(cx, 388, 193, 193, 3.7, 4.9, WHITE, 15, 0.55)
    arc(cx, 388, 208, 208, 0.9, 1.7, WHITE, 8, 0.4)
    # helmet collar ring where bubble meets suit
    arc(cx, 560, 150, 42, 0.15, 3.0, GREY, 20)
    arc(cx, 560, 150, 42, 0.15, 3.0, INK, 4)


def draw_noodles_and_drift():
    # chopsticks from the paw, tips pinching the strand
    line(566, 512, 664, 612, BROWN, 11)
    line(590, 548, 690, 624, BROWN, 11)
    line(566, 512, 664, 612, (176, 124, 76), 5)
    # the great zero-gravity noodle ribbon: cup to chopsticks to mouth
    wavy(676, 606, 640, 560, 16, 1.4, NOODLE, 9)
    wavy(640, 560, 424, 500, 22, 2.6, NOODLE, 9)
    wavy(652, 618, 648, 574, 13, 1.2, (240, 196, 84), 8)
    wavy(648, 574, 430, 514, 18, 2.4, (240, 196, 84), 8)
    # a loose strand escaping toward the window, unconcerned
    wavy(760, 560, 872, 470, 20, 2.0, NOODLE, 8)
    # broth droplets and a halved egg, drifting
    for dx, dy, r in ((596, 452, 13), (700, 430, 10), (812, 700, 14),
                      (856, 612, 10), (540, 668, 11), (300, 220, 10),
                      (168, 330, 12), (880, 830, 12)):
        circle(dx, dy, r, BROTH, outline=3)
        circle(dx - r // 3, dy - r // 3, max(3, r // 3), WHITE,
               alpha=0.85)
    ellipse(838, 756, 40, 30, WHITE, outline=5)
    circle(838, 756, 17, GOLD, outline=3)
    # hearts of pure lunch joy
    heart(176, 196, 26, PINK)
    heart(240, 150, 19, (244, 110, 140))
    sparkle(118, 452, 17, GOLD)
    sparkle(902, 902, 16, GOLD)
    sparkle(806, 150, 14, (255, 246, 205))


def draw_scene():
    draw_cabin()
    draw_window()
    draw_ramen_cup()
    draw_corgi()
    draw_noodles_and_drift()


# -------------------------------------------------------------------- PNG
def encode_png():
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += buf[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def validate(png: bytes) -> None:
    """Mirror the gate: whole PNG, 1024x1024, at most 1 MiB."""
    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("not a PNG")
    width, height = struct.unpack(">II", png[16:24])
    if (width, height) != (W, H):
        raise ValueError(f"dimensions {width}x{height}, gate is 1024x1024")
    if len(png) > MAX_BYTES:
        raise ValueError(f"{len(png)} bytes exceeds the 1 MiB gate")


def main() -> int:
    draw_scene()
    png = encode_png()
    validate(png)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")
    with open(out_path, "wb") as fh:
        fh.write(png)
    os.chmod(out_path, stat.S_IRUSR | stat.S_IWUSR |
             stat.S_IRGRP | stat.S_IROTH)
    with open(out_path, "rb") as fh:
        written = fh.read()
    assert written == png, "read-back mismatch"
    validate(written)
    print(f"wrote {W}x{H} PNG, {len(png)} bytes, to {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
