#!/usr/bin/env python3
"""Caught Red-Pawed: a guilty dog beside the wrecked Christmas dinner.

Pure-stdlib cartoon renderer: shapes are rasterised on a supersampled
canvas, box-downsampled for anti-aliasing, and encoded as a PNG with
zlib/struct. No network, no external dependencies.
"""
import math
import os
import struct
import zlib

W = H = 1024
S = 2  # supersampling factor


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# Palette
INK = C("3a2417")
WALL_TOP, WALL_BOT = C("123c36"), C("1d5a4c")
FLOOR_TOP, FLOOR_BOT = C("8a5a33"), C("5f3a1f")
CREAM = C("fff3d9")
RED, RED_D = C("c62f2f"), C("8e1f24")
GREEN, GREEN_D, GREEN_L = C("1e7a46"), C("14532f"), C("2fa35c")
GOLD, GOLD_L = C("e8a91c"), C("ffd75e")
DOG, DOG_D, DOG_L = C("d99a4e"), C("a96a2c"), C("f2c078")
EAR = C("7c4a21")
BROWN = C("8a4b1f")
WHITE = C("ffffff")
SILVER, SILVER_D = C("d9dee6"), C("9aa5b5")
GRAVY = C("6e3410")
PEA = C("57a639")
NIGHT = C("16264d")


class Canvas:
    def __init__(self, w, h, scale):
        self.w, self.h, self.s = w * scale, h * scale, scale
        self.px = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, col):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def rect(self, x, y, w, h, col):
        s = self.s
        for yy in range(int(y * s), int((y + h) * s)):
            self._span(yy, x * s, (x + w) * s - 1, col)

    def gradient(self, x, y, w, h, top, bot):
        steps = max(1, int(h))
        for i in range(steps):
            t = i / max(1, steps - 1)
            col = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
            self.rect(x, y + i * h / steps, w, h / steps + 1, col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        s = self.s
        cx, cy, rx, ry = cx * s, cy * s, rx * s, ry * s
        if rot == 0.0:
            for yy in range(int(cy - ry), int(cy + ry) + 1):
                t = (yy - cy) / ry
                if abs(t) > 1:
                    continue
                dx = rx * math.sqrt(1 - t * t)
                self._span(yy, cx - dx, cx + dx, col)
            return
        a = math.radians(rot)
        ca, sa = math.cos(a), math.sin(a)
        ext = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
        exty = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
        for yy in range(int(cy - exty), int(cy + exty) + 1):
            if yy < 0 or yy >= self.h:
                continue
            for xx in range(int(cx - ext), int(cx + ext) + 1):
                if xx < 0 or xx >= self.w:
                    continue
                dx, dy = xx - cx, yy - cy
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                if u * u + v * v <= 1.0:
                    i = (yy * self.w + xx) * 3
                    self.px[i:i + 3] = bytes(col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def polygon(self, pts, col):
        s = self.s
        pts = [(x * s, y * s) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(yy, nodes[i], nodes[i + 1], col)

    def line(self, x1, y1, x2, y2, width, col):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col)
        self.circle(x1, y1, width / 2, col)
        self.circle(x2, y2, width / 2, col)

    def curve(self, p0, p1, p2, width, col):
        prev = p0
        for i in range(1, 25):
            t = i / 24
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            self.line(prev[0], prev[1], x, y, width, col)
            prev = (x, y)

    def outline_ellipse(self, cx, cy, rx, ry, col, width=7, rot=0.0):
        self.ellipse(cx, cy, rx, ry, INK, rot)
        self.ellipse(cx, cy, rx - width, ry - width, col, rot)

    def outline_polygon(self, pts, col, width=7):
        self.polygon(pts, col)
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            self.line(x1, y1, x2, y2, width, INK)

    def star(self, cx, cy, r, col):
        pts = []
        for i in range(10):
            rad = r if i % 2 == 0 else r * 0.45
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.polygon(pts, col)


FONT = {
    "I": ["111", "010", "010", "010", "010", "010", "111"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    ".": ["0", "0", "0", "0", "0", "0", "1"],
    " ": ["000"] * 7,
}


def draw_text(cv, text, cx, cy, cell, col):
    widths = [len(FONT[ch][0]) * cell for ch in text]
    total = sum(widths) + cell * (len(text) - 1)
    x = cx - total / 2
    for ch, w in zip(text, widths):
        for r, row in enumerate(FONT[ch]):
            for cidx, bit in enumerate(row):
                if bit == "1":
                    cv.rect(x + cidx * cell, cy - 3.5 * cell + r * cell,
                            cell * 0.92, cell * 0.92, col)
        x += w + cell


def paw_print(cv, cx, cy, scale, col, rot=0):
    cv.ellipse(cx, cy, 16 * scale, 12 * scale, col, rot)
    for dx, dy in ((-20, -14), (-7, -20), (7, -20), (20, -14)):
        cv.ellipse(cx + dx * scale, cy + dy * scale,
                   6.5 * scale, 8.5 * scale, col, rot)


def splat(cv, cx, cy, r, col):
    cv.ellipse(cx, cy, r, r * 0.42, col)
    for dx, dy, rr in ((-0.9, 0.25, 0.35), (0.85, 0.3, 0.3),
                       (0.3, -0.35, 0.28), (-0.4, -0.3, 0.22)):
        cv.ellipse(cx + dx * r, cy + dy * r, rr * r, rr * r * 0.45, col)


def draw():
    cv = Canvas(W, H, S)

    # ---- room ----
    cv.gradient(0, 0, W, 712, WALL_TOP, WALL_BOT)
    cv.gradient(0, 712, W, H - 712, FLOOR_TOP, FLOOR_BOT)
    cv.rect(0, 700, W, 14, C("0d2f2a"))
    for i in range(9):  # floor planks
        y = 742 + i * 34
        cv.line(0, y, W, y, 3, C("4c2c15"))
    for x in range(60, W, 170):
        cv.line(x, 714, x - 46, H, 3, C("4c2c15"))
    # rug
    cv.ellipse(512, 918, 470, 104, RED_D)
    cv.ellipse(512, 918, 438, 88, RED)
    cv.ellipse(512, 918, 392, 68, C("a3262b"))

    # ---- window (top right) ----
    cv.rect(768, 64, 216, 268, C("5b3a1e"))
    cv.rect(782, 78, 188, 240, NIGHT)
    cv.circle(918, 132, 30, C("f7ead0"))
    cv.circle(904, 122, 26, NIGHT)
    for sx, sy in ((810, 110), (850, 170), (820, 240), (940, 220),
                   (895, 285), (835, 300), (955, 300), (800, 180)):
        cv.circle(sx, sy, 5, WHITE)
    cv.rect(782, 78, 188, 26, WHITE)  # snow on top pane
    cv.rect(868, 78, 12, 240, C("5b3a1e"))
    cv.rect(782, 190, 188, 12, C("5b3a1e"))
    cv.polygon([(768, 64), (812, 64), (800, 332), (768, 332)], RED)
    cv.polygon([(984, 64), (940, 64), (952, 332), (984, 332)], RED)

    # ---- string lights ----
    for sag in range(3):
        x0 = sag * 360 - 20
        cv.curve((x0, 26), (x0 + 180, 96), (x0 + 360, 26), 4, INK)
        for i in range(1, 8):
            t = i / 8
            x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * (x0 + 180) + t * t * (x0 + 360)
            y = (1 - t) ** 2 * 26 + 2 * (1 - t) * t * 96 + t * t * 26
            col = [RED, GOLD_L, GREEN_L, C("4db8e8")][(i + sag) % 4]
            cv.circle(x, y + 13, 11, col)
            cv.circle(x - 3, y + 9, 4, WHITE)

    # ---- Christmas tree (left) ----
    cv.rect(128, 688, 44, 64, BROWN)
    for (cx, top, halfw, bot) in ((150, 96, 92, 330), (150, 220, 128, 500),
                                   (150, 370, 162, 700)):
        cv.polygon([(cx, top), (cx + halfw, bot), (cx - halfw, bot)], GREEN_D)
        cv.polygon([(cx, top + 26), (cx + halfw - 26, bot - 8),
                    (cx - halfw + 26, bot - 8)], GREEN)
    cv.star(150, 84, 42, GOLD_L)
    cv.star(150, 84, 30, GOLD)
    for (gx, gy) in ((96, 300), (204, 300), (70, 470), (232, 470), (40, 630),
                     (262, 630)):
        cv.curve((gx - 40, gy - 34), (gx, gy + 16), (gx + 40, gy - 34), 6, GOLD)
    ornaments = [(150, 190, RED), (112, 268, GOLD_L), (196, 262, C("4db8e8")),
                 (88, 402, GOLD_L), (214, 396, RED), (150, 452, C("e87ac0")),
                 (60, 566, C("4db8e8")), (150, 590, RED), (244, 560, GOLD_L),
                 (104, 648, RED), (206, 650, C("e87ac0"))]
    for ox, oy, oc in ornaments:
        cv.circle(ox, oy, 15, oc)
        cv.circle(ox - 5, oy - 5, 5, WHITE)
    # gifts under tree
    cv.rect(28, 742, 92, 66, RED)
    cv.rect(66, 742, 16, 66, GOLD_L)
    cv.rect(28, 766, 92, 14, GOLD_L)
    cv.rect(132, 758, 76, 52, C("2b6cb0"))
    cv.rect(162, 758, 14, 52, WHITE)

    # ---- dinner table (right), already wrecked ----
    cv.rect(452, 700, 26, 120, BROWN)
    cv.rect(940, 700, 26, 120, BROWN)
    # tablecloth front, corner dragged down toward the dog
    cv.outline_polygon([(392, 566), (1002, 566), (1002, 782), (700, 782),
                        (430, 800), (352, 690)], CREAM, 6)
    for fx in (520, 640, 760, 880):  # cloth folds
        cv.line(fx, 586, fx - 8, 768, 5, C("e3d3ae"))
    # tabletop
    cv.outline_polygon([(372, 566), (420, 512), (972, 512), (1010, 566)],
                       WHITE, 6)
    cv.polygon([(560, 512), (820, 512), (856, 566), (530, 566)], RED)
    # empty platter with one sad bone + gravy smear
    cv.outline_ellipse(788, 542, 100, 25, SILVER, 5)
    splat(cv, 788, 542, 58, GRAVY)
    cv.line(756, 534, 812, 526, 13, CREAM)
    cv.circle(752, 532, 12, CREAM)
    cv.circle(754, 546, 12, CREAM)
    cv.circle(816, 522, 12, CREAM)
    cv.circle(818, 536, 12, CREAM)
    # overturned gravy boat + spill
    splat(cv, 922, 552, 62, GRAVY)
    cv.outline_ellipse(930, 530, 44, 23, SILVER, 5, -28)
    cv.ellipse(930, 530, 30, 14, SILVER_D, -28)
    # fallen candle, flame out, smoke curl
    cv.line(692, 512, 762, 500, 20, C("f6e7c8"))
    cv.line(762, 500, 772, 498, 5, INK)
    cv.curve((778, 494), (802, 464), (784, 436), 6, C("cfd6dd"))
    cv.curve((784, 436), (802, 412), (790, 390), 5, C("aeb8c2"))
    # tipped cranberry bowl
    splat(cv, 962, 516, 38, C("9e1b32"))
    cv.outline_ellipse(950, 500, 36, 16, C("7a1428"), 5, 24)
    for bx, by in ((918, 528), (946, 538), (972, 526), (934, 516)):
        cv.circle(bx, by, 8, C("c62f4a"))
    # cracked plate + scattered peas on table
    cv.outline_ellipse(500, 524, 44, 15, WHITE, 4)
    cv.line(472, 518, 500, 528, 4, SILVER_D)
    cv.line(500, 528, 528, 518, 4, SILVER_D)
    for px, py in ((610, 552), (640, 534), (806, 556), (838, 532),
                   (452, 552), (590, 522)):
        cv.circle(px, py, 8, PEA)

    # ---- the turkey, upside down on the floor ----
    splat(cv, 822, 918, 196, GRAVY)
    cv.outline_ellipse(822, 900, 198, 52, SILVER, 6, -4)
    cv.ellipse(822, 896, 168, 40, SILVER_D, -4)
    # body
    cv.outline_ellipse(822, 838, 158, 102, C("b96a2c"), 7, -8)
    cv.ellipse(780, 800, 96, 52, C("d18a3f"), -14)
    cv.ellipse(742, 872, 58, 34, C("9c521f"), 24)   # wing
    cv.ellipse(906, 862, 52, 30, C("9c521f"), -24)  # wing
    for gx, gy in ((760, 792), (822, 772), (880, 800), (800, 830)):
        cv.ellipse(gx, gy, 26, 12, C("e0a458"), -12)
    # drumsticks sticking up, unmistakably a roast turkey
    for bx, by, mx, my in ((748, 676, 786, 800), (900, 664, 858, 800)):
        cv.line(mx, my, bx, by, 26, INK)
        cv.line(mx, my, bx, by, 16, CREAM)
        cv.circle(bx - 14, by - 10, 19, INK)
        cv.circle(bx + 14, by - 12, 19, INK)
        cv.circle(bx - 14, by - 10, 13, CREAM)
        cv.circle(bx + 14, by - 12, 13, CREAM)
        cv.outline_ellipse((bx + mx) / 2, (by + my) / 2 + 30, 50, 68,
                           C("a85a24"), 6, 16 if bx < 822 else -16)
        cv.ellipse((bx + mx) / 2 - 14, (by + my) / 2 + 8, 20, 34,
                   C("c97c36"), 16 if bx < 822 else -16)
    # broken plate shards + pie splat + peas on floor
    for pts in ([(612, 902), (668, 884), (660, 922)],
                [(640, 946), (696, 934), (682, 966)],
                [(980, 952), (1012, 926), (1016, 964)]):
        cv.outline_polygon(pts, WHITE, 5)
    splat(cv, 764, 958, 46, C("d97b2f"))
    cv.ellipse(764, 952, 34, 15, C("b85c1e"))
    for px, py in ((596, 828), (700, 812), (726, 950), (958, 806),
                   (990, 852), (668, 972), (580, 880)):
        cv.circle(px, py, 9, PEA)
    for px, py in ((618, 806), (712, 880), (966, 900)):
        cv.rect(px, py, 16, 16, C("e8762b"))

    # gravy paw-print trail: table -> turkey -> dog
    paw_print(cv, 640, 742, 0.9, GRAVY, 20)
    paw_print(cv, 586, 806, 0.95, GRAVY, -14)
    paw_print(cv, 700, 700, 0.8, C("9e1b32"), 30)

    # ---- THE DOG ----
    # tail tucked around the side, tip thumping guiltily
    cv.curve((612, 872), (712, 900), (724, 812), 46, DOG_D)
    cv.circle(724, 806, 30, DOG_L)
    # hidden bone peeking from behind his back
    cv.line(624, 640, 684, 596, 15, CREAM)
    cv.circle(688, 588, 15, CREAM)
    cv.circle(692, 606, 15, CREAM)
    # haunches + body
    cv.outline_ellipse(292, 852, 104, 92, DOG, 7, 18)
    cv.outline_ellipse(598, 852, 104, 92, DOG, 7, -18)
    cv.outline_ellipse(445, 736, 196, 216, DOG, 7)
    cv.ellipse(445, 776, 118, 152, C("f7e3bd"))
    # hind paws
    cv.outline_ellipse(282, 928, 72, 34, DOG_L, 6)
    cv.outline_ellipse(608, 928, 72, 34, DOG_L, 6)
    for tx in (252, 282, 312, 578, 608, 638):
        cv.line(tx, 910, tx, 934, 5, DOG_D)
    # front leg planted in the gravy
    cv.line(536, 724, 552, 896, 62, DOG)
    cv.line(536, 724, 552, 896, 62, DOG)
    cv.outline_ellipse(556, 916, 56, 32, DOG_L, 6)
    splat(cv, 556, 930, 58, GRAVY)
    for tx in (530, 556, 582):
        cv.line(tx, 900, tx, 924, 5, DOG_D)

    # droopy ears, pinned back
    cv.outline_ellipse(272, 478, 72, 176, EAR, 7, 16)
    cv.ellipse(280, 492, 42, 128, C("96602e"), 16)
    cv.outline_ellipse(618, 478, 72, 176, EAR, 7, -16)
    cv.ellipse(610, 492, 42, 128, C("96602e"), -16)

    # head, tilted
    cv.outline_ellipse(445, 438, 192, 172, DOG, 7)
    cv.ellipse(445, 382, 150, 96, DOG_L)
    # forehead worry wrinkles
    cv.curve((372, 330), (445, 312), (518, 330), 6, DOG_D)
    cv.curve((388, 356), (445, 342), (502, 356), 5, DOG_D)
    # raised, uneven eyebrows
    cv.curve((316, 352), (372, 322), (428, 348), 13, EAR)
    cv.curve((468, 338), (522, 312), (574, 340), 13, EAR)

    # huge side-glance eyes (pupils fleeing toward the turkey)
    for ex in (378, 514):
        cv.outline_ellipse(ex, 424, 56, 66, WHITE, 6)
        cv.circle(ex + 26, 414, 27, C("5b3413"))
        cv.circle(ex + 30, 416, 15, INK)
        cv.circle(ex + 38, 404, 7, WHITE)
        cv.circle(ex + 18, 430, 4, WHITE)
    # muzzle
    cv.outline_ellipse(445, 532, 116, 80, C("f7e3bd"), 6)
    cv.outline_ellipse(445, 494, 46, 32, C("40251d"), 5)
    cv.ellipse(430, 482, 16, 9, C("8a6a5e"), -18)
    cv.line(445, 524, 445, 544, 6, INK)
    # tight, wobbly "innocent" mouth
    pts = [(372 + i * 13, 562 + (9 if i % 2 else -7)) for i in range(12)]
    for i in range(len(pts) - 1):
        cv.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 7, INK)
    # tiny tongue sneaking out the corner
    cv.ellipse(526, 578, 17, 26, C("e88aa0"), -20)
    # crumbs + gravy all over the evidence (his face)
    for cx_, cy_, r in ((372, 512, 9), (404, 576, 8), (492, 512, 10),
                        (524, 540, 8), (352, 552, 7), (468, 592, 8),
                        (414, 500, 6), (506, 576, 7)):
        cv.circle(cx_, cy_, r, C("c98d45"))
    cv.ellipse(398, 556, 13, 22, GRAVY, 12)   # gravy drip
    cv.ellipse(500, 522, 10, 16, C("9e1b32"), -10)  # cranberry smear
    # blush of shame
    cv.ellipse(322, 510, 30, 17, C("e8a37c"), -12)
    cv.ellipse(568, 510, 30, 17, C("e8a37c"), 12)

    # crooked Santa hat
    cv.polygon([(322, 300), (392, 148), (478, 128), (520, 292),
                (430, 322), (352, 330)], RED)
    cv.polygon([(392, 148), (300, 190), (268, 268), (322, 300)], RED_D)
    cv.circle(266, 282, 34, WHITE)
    cv.outline_ellipse(424, 308, 128, 36, WHITE, 6, -7)

    # collar + bell
    cv.curve((330, 596), (445, 652), (560, 596), 30, RED)
    cv.circle(445, 646, 26, GOLD)
    cv.circle(445, 646, 26, GOLD)
    cv.line(424, 652, 466, 652, 6, C("9c6d0e"))
    cv.circle(445, 662, 6, C("9c6d0e"))
    cv.circle(436, 634, 7, GOLD_L)

    # bone he was hiding behind his back, now peeking out
    cv.line(618, 700, 684, 652, 24, INK)
    cv.line(618, 700, 684, 652, 15, CREAM)
    cv.circle(692, 644, 17, INK)
    cv.circle(696, 664, 17, INK)
    cv.circle(692, 644, 11, CREAM)
    cv.circle(696, 664, 11, CREAM)
    # raised "who, me?" paw, waving beside his ear
    cv.curve((348, 730), (252, 706), (222, 606), 58, DOG)
    cv.outline_ellipse(218, 578, 54, 62, DOG_L, 6, -14)
    cv.ellipse(218, 594, 25, 19, C("c97b7b"))
    for dx, dy in ((-34, -28), (-12, -42), (13, -42), (35, -26)):
        cv.ellipse(218 + dx, 578 + dy, 11, 14, C("c97b7b"))

    # ---- caption ribbon ----
    cv.rect(292, 946, 440, 62, RED_D)
    cv.circle(292, 977, 31, RED_D)
    cv.circle(732, 977, 31, RED_D)
    cv.rect(292, 946, 440, 6, GOLD)
    cv.rect(292, 1002, 440, 6, GOLD)
    draw_text(cv, "I WAS FRAMED.", 512, 978, 6, CREAM)

    return cv


def downsample(cv):
    """Box-downsample the supersampled canvas to W x H RGB bytes."""
    s, w = cv.s, cv.w
    out = bytearray(W * H * 3)
    px = cv.px
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(s):
                base = ((y * s + dy) * w + x * s) * 3
                for dx in range(s):
                    i = base + dx * 3
                    r += px[i]
                    g += px[i + 1]
                    b += px[i + 2]
            n = s * s
            o = (y * W + x) * 3
            out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * W * 3:(y + 1) * W * 3] for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    rgb = downsample(draw())
    write_png(os.path.join(out_dir, "entry.png"), rgb)


if __name__ == "__main__":
    main()
