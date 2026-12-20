#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat.

Draws one flat-cartoon scene with nothing but the Python standard
library: a dramatically guilty orange cat frozen beside a freshly
knocked-over coffee mug, insisting it was already like that.
Writes a 1024x1024 PNG to /output/entry.png (falls back to
./entry.png when /output is not writable, for local runs).
Deterministic: same bytes on every run.
"""

import math
import os
import struct
import zlib

W = 1024          # final image size (gate cap is 1024x1024)
SS = 2            # supersampling factor for smooth edges
CW = W * SS       # canvas width/height in device pixels


class Canvas:
    def __init__(self):
        self.px = bytearray(CW * CW * 3)

    def _span(self, y, x0, x1, rgb):
        if y < 0 or y >= CW:
            return
        x0 = max(0, int(x0))
        x1 = min(CW - 1, int(x1))
        if x1 < x0:
            return
        row = (y * CW + x0) * 3
        n = x1 - x0 + 1
        self.px[row:row + n * 3] = bytes(rgb) * n

    def fill(self, rgb):
        self.px[:] = bytes(rgb) * (CW * CW)

    def rect(self, x, y, w, h, rgb):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, x * SS, (x + w) * SS - 1, rgb)

    def ellipse(self, cx, cy, rx, ry, rgb):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, cx - dx, cx + dx, rgb)

    def ellipse_outline(self, cx, cy, rx, ry, width, rgb):
        self.ellipse(cx, cy, rx, ry, rgb)
        return (cx, cy, rx - width, ry - width)

    def poly(self, pts, rgb):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, nodes[i], nodes[i + 1], rgb)

    def line(self, x0, y0, x1, y1, width, rgb):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS))
        r = width / 2
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, rgb)

    def arc(self, cx, cy, rx, ry, a0, a1, width, rgb):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) * SS / 4))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, rgb)
            prev = p

    def blob(self, cx, cy, rx, ry, wobble, seed, rgb):
        pts = []
        for i in range(48):
            a = 2 * math.pi * i / 48
            k = 1 + wobble * math.sin(seed + 3 * a) + wobble * 0.6 * math.sin(seed * 2 + 5 * a)
            pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
        self.poly(pts, rgb)


# 5x7 bitmap font, only the glyphs the caption needs.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    " ": ["....."] * 7,
}


def draw_text(cv, text, cx, cy, scale, rgb):
    cw = 6 * scale
    x = cx - cw * len(text) / 2
    for ch in text:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "#":
                    cv.rect(x + gx * scale, cy + gy * scale, scale, scale, rgb)
        x += cw


# Palette
INK = (38, 30, 34)
WALL = (250, 231, 199)
WALL_LOW = (243, 214, 172)
GLOW = (255, 244, 214)
TABLE = (64, 128, 128)
TABLE_DARK = (46, 99, 102)
FUR = (245, 146, 52)
FUR_DARK = (214, 106, 32)
CREAM = (255, 240, 219)
PINK = (244, 140, 152)
EYE_WHITE = (255, 255, 255)
COFFEE = (92, 52, 30)
COFFEE_LIGHT = (128, 79, 46)
MUG = (214, 48, 49)
MUG_DARK = (168, 32, 38)
WHITE = (255, 252, 246)


def outlined_ellipse(cv, cx, cy, rx, ry, fill, width=7):
    cv.ellipse(cx, cy, rx + width, ry + width, INK)
    cv.ellipse(cx, cy, rx, ry, fill)


def draw_scene(cv):
    # Room: warm wall, teal table, a pool of light behind the suspect.
    cv.fill(WALL)
    cv.rect(0, 560, W, 160, WALL_LOW)
    cv.ellipse(440, 470, 400, 380, GLOW)
    cv.rect(0, 716, W, W - 716, TABLE)
    cv.rect(0, 716, W, 14, TABLE_DARK)
    for x in range(60, W, 170):  # table plank seams
        cv.line(x, 742, x - 26, W, 4, TABLE_DARK)

    # Framed picture on the wall, knocked crooked by the incident.
    cv.poly([(96, 120), (300, 96), (316, 262), (112, 288)], INK)
    cv.poly([(112, 132), (288, 112), (300, 248), (126, 270)], (196, 226, 232))
    cv.ellipse(206, 188, 44, 34, (250, 205, 92))          # little sun
    cv.poly([(126, 270), (196, 196), (248, 244), (300, 248), (300, 252)], (110, 168, 120))

    # ---- coffee spill first, so paws and mug sit in it ----
    cv.blob(742, 858, 252, 66, 0.10, 1.7, COFFEE)
    cv.blob(700, 846, 190, 46, 0.12, 4.1, COFFEE_LIGHT)
    cv.blob(560, 892, 120, 30, 0.14, 2.3, COFFEE)
    for (x, y, r) in [(486, 838, 13), (452, 872, 9), (930, 812, 11),
                      (966, 862, 8), (640, 788, 8), (880, 764, 7)]:
        cv.ellipse(x, y, r, r * 0.7, COFFEE)
    # paw prints walking away from the scene of the crime
    for (x, y) in [(596, 862), (528, 908), (452, 946), (372, 972)]:
        cv.ellipse(x, y, 17, 13, COFFEE)
        for dx, dy in [(-16, -14), (0, -19), (16, -14)]:
            cv.ellipse(x + dx, y + dy, 6, 8, COFFEE)

    # ---- tail: puffed up behind the body, betraying everything ----
    spine = [(268, 792), (196, 744), (158, 664), (150, 572), (172, 488), (214, 428)]
    for (x0, y0), (x1, y1) in zip(spine, spine[1:]):
        cv.line(x0, y0, x1, y1, 92, INK)
    for (x0, y0), (x1, y1) in zip(spine, spine[1:]):
        cv.line(x0, y0, x1, y1, 76, FUR)
    for (x, y) in [(158, 620), (162, 528), (192, 452)]:
        cv.line(x - 34, y + 10, x + 34, y - 12, 16, FUR_DARK)
    cv.ellipse(222, 416, 40, 40, INK)
    cv.ellipse(222, 416, 32, 32, CREAM)

    # ---- body: sitting upright, very casual, nothing to see ----
    outlined_ellipse(cv, 430, 668, 196, 196, FUR, 8)
    outlined_ellipse(cv, 300, 800, 96, 74, FUR, 7)        # left haunch
    outlined_ellipse(cv, 566, 806, 88, 66, FUR, 7)        # right haunch, seated
    outlined_ellipse(cv, 592, 856, 56, 28, CREAM, 6)      # hind paw flat on table
    for dx in (-28, 0, 28):
        cv.line(592 + dx, 842, 592 + dx, 864, 5, INK)
    cv.ellipse(430, 700, 108, 148, CREAM)                 # chest
    for i, y in enumerate([560, 606, 652]):               # back stripes
        cv.arc(430, y, 178 - i * 14, 60, math.pi * 1.12, math.pi * 1.42, 14, FUR_DARK)
        cv.arc(430, y, 178 - i * 14, 60, math.pi * 1.58, math.pi * 1.88, 14, FUR_DARK)

    # planted front leg + paw, standing in the evidence
    cv.poly([(352, 690), (404, 690), (400, 838), (348, 838)], INK)
    cv.poly([(360, 690), (396, 690), (392, 830), (356, 830)], FUR)
    outlined_ellipse(cv, 374, 848, 52, 30, CREAM, 6)
    for dx in (-26, 0, 26):
        cv.line(374 + dx, 832, 374 + dx, 856, 5, INK)
    cv.ellipse(352, 866, 30, 12, COFFEE)                  # coffee on the paw

    # raised front paw, frozen mid-air over the mug, still dripping
    cv.line(548, 640, 648, 560, 74, INK)
    cv.line(548, 640, 648, 560, 58, FUR)
    outlined_ellipse(cv, 676, 540, 56, 50, CREAM, 7)
    for (dx, dy) in [(-38, -34), (-12, -46), (16, -44), (40, -28)]:
        outlined_ellipse(cv, 676 + dx, 540 + dy, 17, 17, CREAM, 5)
    cv.ellipse(676, 548, 22, 17, PINK)                    # paw pad
    for (dx, dy) in [(-34, -30), (0, -40), (34, -26)]:
        cv.ellipse(676 + dx, 540 + dy, 8, 8, PINK)
    cv.ellipse(700, 622, 9, 15, COFFEE)                   # drip falling
    cv.ellipse(700, 668, 6, 10, COFFEE)
    for a in (-0.9, -0.45, 0.0):                         # startle lines
        cv.line(676 + 92 * math.cos(a - 1.2), 540 + 92 * math.sin(a - 1.2),
                676 + 128 * math.cos(a - 1.2), 540 + 128 * math.sin(a - 1.2), 8, INK)

    # ---- ears: flattened sideways, aeroplane mode ----
    cv.poly([(300, 250), (128, 356), (288, 410)], INK)
    cv.poly([(298, 276), (176, 352), (292, 388)], FUR)
    cv.poly([(288, 306), (218, 348), (288, 368)], PINK)
    cv.poly([(560, 250), (732, 356), (572, 410)], INK)
    cv.poly([(562, 276), (684, 352), (568, 388)], FUR)
    cv.poly([(572, 306), (642, 348), (572, 368)], PINK)

    # ---- head ----
    outlined_ellipse(cv, 430, 412, 216, 196, FUR, 9)
    cv.ellipse(430, 512, 128, 92, CREAM)                  # muzzle
    for dx in (-64, 0, 64):                               # forehead stripes
        cv.line(430 + dx, 232, 430 + dx, 282, 15, FUR_DARK)
    for (x, y) in [(252, 452), (608, 452)]:               # cheek stripes
        cv.line(x, y, x + (44 if x < 430 else -44), y + 10, 12, FUR_DARK)

    # ---- eyes: huge, pupils slid sideways toward the mug ----
    for cx in (348, 512):
        outlined_ellipse(cv, cx, 404, 62, 72, EYE_WHITE, 7)
        cv.ellipse(cx + 30, 428, 27, 34, INK)             # pupil, looking right-down
        cv.ellipse(cx + 38, 414, 9, 11, WHITE)
        cv.arc(cx, 388, 66, 70, math.pi * 1.08, math.pi * 1.92, 13, FUR_DARK)  # droopy lid
    # worried brows, inner ends raised
    cv.line(296, 300, 392, 272, 13, INK)
    cv.line(564, 300, 468, 272, 13, INK)

    # nose + tiny wavy guilty mouth
    cv.poly([(408, 492), (452, 492), (430, 518)], PINK)
    cv.poly([(408, 492), (452, 492), (430, 518)], INK)
    cv.poly([(414, 496), (446, 496), (430, 514)], PINK)
    pts = [(430 + 14 * i, 540 + (10 if i % 2 else -4)) for i in range(-3, 4)]
    for p, q in zip(pts, pts[1:]):
        cv.line(p[0], p[1], q[0], q[1], 7, INK)
    # drooping whiskers
    for (x0, y0, x1, y1) in [(318, 500, 196, 528), (322, 532, 210, 580),
                             (542, 500, 664, 528), (538, 532, 650, 580)]:
        cv.line(x0, y0, x1, y1, 5, INK)
    # sweat drop of pure innocence
    cv.poly([(646, 300), (622, 352), (670, 352)], (110, 190, 230))
    cv.ellipse(646, 352, 24, 22, (110, 190, 230))

    # ---- the mug: on its side, mouth toward the cat, still steaming ----
    cv.ellipse(806, 852, 150, 34, TABLE_DARK)             # shadow
    # handle, sticking up
    cv.arc(884, 748, 52, 58, -math.pi * 0.55, math.pi * 0.75, 26, INK)
    cv.arc(884, 748, 52, 58, -math.pi * 0.55, math.pi * 0.75, 15, MUG)
    # body lying sideways (slightly tilted)
    cv.poly([(700, 716), (884, 692), (902, 838), (716, 866)], INK)
    cv.poly([(712, 728), (876, 706), (892, 828), (726, 852)], MUG)
    cv.poly([(712, 728), (876, 706), (880, 744), (716, 766)], MUG_DARK)
    # open mouth of the mug, coffee still inside the rim
    outlined_ellipse(cv, 714, 790, 34, 72, COFFEE, 7)
    cv.ellipse(706, 768, 16, 34, COFFEE_LIGHT)
    # coffee pouring out onto the table
    cv.poly([(692, 822), (716, 856), (640, 884), (600, 862)], COFFEE)
    cv.poly([(744, 740), (870, 722), (874, 752), (748, 772)], WHITE)  # mug stripe
    # steam curls: it was fresh, and everyone knows it
    for x in (724, 786):
        pts = [(x + 16 * math.sin(t * 2.4), 664 - t * 74) for t in
               [i / 12 for i in range(13)]]
        for p, q in zip(pts, pts[1:]):
            cv.line(p[0], p[1], q[0], q[1], 7, (190, 178, 168))
    # splash droplets mid-air
    for (x, y, r) in [(648, 724, 10), (612, 764, 8), (676, 680, 7), (584, 716, 6)]:
        cv.ellipse(x, y, r, r * 1.35, COFFEE)

    # ---- speech bubble: the official statement ----
    cv.poly([(560, 210), (700, 96), (726, 150)], WHITE)   # tail
    cv.line(560, 210, 700, 96, 7, INK)
    cv.line(726, 150, 700, 96, 7, INK)
    bx, by, bw, bh, br = 470, 36, 524, 118, 44
    cv.rect(bx + br, by - 7, bw - 2 * br, bh + 14, INK)
    cv.rect(bx - 7, by + br, bw + 14, bh - 2 * br, INK)
    for (cx, cy) in [(bx + br, by + br), (bx + bw - br, by + br),
                     (bx + br, by + bh - br), (bx + bw - br, by + bh - br)]:
        cv.ellipse(cx, cy, br + 7, br + 7, INK)
    cv.rect(bx + br, by, bw - 2 * br, bh, WHITE)
    cv.rect(bx, by + br, bw, bh - 2 * br, WHITE)
    for (cx, cy) in [(bx + br, by + br), (bx + bw - br, by + br),
                     (bx + br, by + bh - br), (bx + bw - br, by + bh - br)]:
        cv.ellipse(cx, cy, br, br, WHITE)
    draw_text(cv, "IT WAS ALREADY", bx + bw / 2, by + 16, 6, INK)
    draw_text(cv, "LIKE THAT.", bx + bw / 2, by + 64, 6, INK)


def downsample(cv):
    """Box-downsample the supersampled canvas to W x W RGB bytes."""
    src = cv.px
    out = bytearray(W * W * 3)
    for y in range(W):
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
            o += 3
    return bytes(out)


def png_bytes(rgb):
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(
            ">I", zlib.crc32(body) & 0xFFFFFFFF)

    raw = bytearray()
    stride = W * 3
    for y in range(W):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    cv = Canvas()
    draw_scene(cv)
    data = png_bytes(downsample(cv))
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        path = "entry.png"
        with open(path, "wb") as fh:
            fh.write(data)
    print(f"wrote {path}: {len(data)} bytes, {W}x{W}")


if __name__ == "__main__":
    main()
