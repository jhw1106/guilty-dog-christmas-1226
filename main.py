"""Caught Red-Pawed: The Guilty Dog Christmas Picture Contest.

Draws one original cartoon picture with the standard library only:
a dog caught beside the ruined Christmas dinner, gravy on its muzzle,
one paw raised in a hopeless "not me" gesture. Writes a 1024x1024 PNG
to /output/entry.png.
"""

import math
import os
import struct
import zlib
from pathlib import Path

SIZE = 1024
SS = 2  # supersampling factor for smooth edges
W = SIZE * SS


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * W * 3)

    def _row(self, y, x0, x1, color):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        start = (y * W + x0) * 3
        self.px[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def gradient(self, top, bottom, y0=0, y1=SIZE):
        for yy in range(int(y0 * SS), int(y1 * SS)):
            t = (yy / SS - y0) / max(1, (y1 - y0))
            self._row(yy, 0, W - 1, mix(top, bottom, t))

    def rect(self, x, y, w, h, color):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._row(yy, int(x * SS), int((x + w) * SS) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            dy = (yy / SS - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self._row(yy, int((cx - dx) * SS), int((cx + dx) * SS), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def poly(self, points, color):
        ys = [p[1] for p in points]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = yy / SS
            nodes = []
            for i in range(len(points)):
                x1, y1 = points[i]
                x2, y2 = points[(i + 1) % len(points)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._row(yy, int(nodes[i] * SS), int(nodes[i + 1] * SS), color)

    def line(self, x1, y1, x2, y2, width, color):
        steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color)

    def curve(self, points, width, color):
        for i in range(len(points) - 1):
            self.line(*points[i], *points[i + 1], width, color)

    def ring(self, cx, cy, rx, ry, width, color, a0=0, a1=360):
        pts = []
        steps = 90
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.curve(pts, width, color)

    def rounded(self, x, y, w, h, r, color):
        self.rect(x + r, y, w - 2 * r, h, color)
        self.rect(x, y + r, w, h - 2 * r, color)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color)

    def text(self, x, y, s, scale, color):
        glyphs = {
            "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
            "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
            "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
            "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
            "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
            " ": ["....."] * 7,
        }
        cx = x
        for ch in s:
            rows = glyphs.get(ch, glyphs[" "])
            for r, row in enumerate(rows):
                for c, cell in enumerate(row):
                    if cell == "#":
                        self.rect(cx + c * scale, y + r * scale, scale, scale, color)
            cx += 6 * scale

    def png_bytes(self):
        raw = bytearray()
        for y in range(SIZE):
            raw.append(0)
            for x in range(SIZE):
                acc = [0, 0, 0]
                for dy in range(SS):
                    base = ((y * SS + dy) * W + x * SS) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        acc[0] += self.px[i]
                        acc[1] += self.px[i + 1]
                        acc[2] += self.px[i + 2]
                raw += bytes(v // (SS * SS) for v in acc)

        def chunk(tag, data):
            body = tag + data
            return struct.pack(">I", len(data)) + body + struct.pack(
                ">I", zlib.crc32(body) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# Palette
CREAM = (252, 240, 214)
WALL_TOP = (250, 226, 190)
WALL_BOT = (243, 199, 150)
FLOOR = (146, 96, 58)
FLOOR_D = (122, 78, 45)
RED = (190, 44, 48)
RED_D = (150, 30, 38)
GREEN = (46, 112, 66)
GREEN_D = (32, 84, 50)
GOLD = (240, 183, 64)
BROWN = (122, 74, 40)
DOG = (216, 164, 102)
DOG_D = (176, 122, 70)
DOG_L = (246, 226, 190)
GRAVY = (110, 66, 34)
WHITE = (255, 252, 246)
INK = (52, 36, 28)
NIGHT = (38, 54, 96)


def draw(c):
    c.gradient(WALL_TOP, WALL_BOT, 0, 760)
    c.rect(0, 760, SIZE, 264, FLOOR)
    for i in range(7):
        c.line(0, 800 + i * 34, SIZE, 786 + i * 34, 3, FLOOR_D)
    # Window with snowy night, top left
    c.rounded(56, 60, 250, 330, 18, WHITE)
    c.rounded(74, 78, 214, 294, 12, NIGHT)
    c.circle(232, 140, 34, (250, 238, 190))
    c.circle(218, 130, 30, NIGHT)
    for sx, sy in ((110, 120), (150, 200), (120, 300), (250, 260),
                   (200, 330), (95, 240), (265, 180), (170, 95)):
        c.circle(sx, sy, 5, WHITE)
    c.line(181, 78, 181, 372, 10, WHITE)
    c.line(74, 225, 288, 225, 10, WHITE)
    # Garland across the top
    for i in range(13):
        x = 350 + i * 54
        y = 66 + 26 * math.sin(i / 12 * math.pi)
        c.circle(x, y, 20, GREEN)
        c.circle(x + 14, y + 10, 7, RED if i % 2 else GOLD)
    # Christmas tree, right background, slightly battered
    c.rect(902, 640, 34, 90, BROWN)
    for i, (ty, tw) in enumerate(((150, 120), (280, 175), (420, 225))):
        c.poly([(919, ty), (919 - tw, ty + 260), (919 + tw, ty + 260)],
               GREEN if i % 2 == 0 else GREEN_D)
    for bx, by, col in ((900, 300, RED), (955, 360, GOLD), (860, 470, GOLD),
                        (965, 520, RED), (905, 590, (90, 140, 220)),
                        (820, 600, RED), (990, 640, GOLD)):
        c.circle(bx, by, 15, col)
        c.circle(bx - 5, by - 5, 5, WHITE)
    c.poly([(919, 92), (934, 132), (976, 134), (942, 158), (954, 200),
            (919, 174), (884, 200), (896, 158), (862, 134), (904, 132)], GOLD)
    c.circle(790, 880, 17, RED)       # fallen baubles
    c.circle(845, 915, 14, GOLD)
    c.curve([(800, 700), (850, 760), (820, 830)], 5, GOLD)  # dropped tinsel

    # The ruined dinner table, left and centre
    c.ellipse(360, 905, 330, 42, (110, 70, 40))            # shadow
    c.rect(120, 620, 26, 260, BROWN)
    c.rect(580, 620, 26, 260, BROWN)
    c.poly([(70, 540), (660, 540), (625, 660), (105, 660)], WHITE)
    c.poly([(70, 540), (660, 540), (652, 585), (78, 585)], RED)
    for i in range(9):                                       # cloth checks
        c.line(110 + i * 62, 592, 118 + i * 62, 652, 5, (238, 205, 190))
    c.ellipse(365, 545, 265, 46, (232, 226, 214))            # tabletop sheen
    # Turkey carcass on a platter: mostly bones now
    c.ellipse(330, 545, 175, 40, (200, 205, 215))
    c.ellipse(330, 538, 155, 34, (225, 230, 240))
    c.ellipse(330, 505, 105, 52, (196, 128, 70))
    c.ellipse(300, 492, 70, 36, (216, 150, 88))
    for bx, by, ang in ((238, 478, -1), (425, 475, 1)):
        c.line(bx, by, bx + 52 * ang, by - 52, 15, WHITE)   # drumstick bones
        c.circle(bx + 58 * ang, by - 58, 15, WHITE)
        c.circle(bx + 42 * ang, by - 66, 13, WHITE)
    c.ellipse(300, 515, 30, 13, GRAVY)                       # gravy slick
    for rib_x in (300, 335, 370):                            # picked-clean ribs
        c.curve([(rib_x, 470), (rib_x + 16, 492), (rib_x + 8, 518)], 8, WHITE)
    c.circle(262, 478, 20, (243, 199, 150))                  # bite taken out
    c.circle(405, 486, 17, (243, 199, 150))
    # Overturned gravy boat and a long drip off the table edge
    c.ellipse(545, 532, 52, 24, (240, 240, 245))
    c.ellipse(578, 522, 26, 15, GRAVY)
    c.poly([(560, 545), (640, 560), (648, 720), (620, 720), (600, 575)], GRAVY)
    c.circle(634, 742, 17, GRAVY)
    c.ellipse(640, 880, 66, 16, GRAVY)
    # Scattered sprouts, carrots, cranberry splat, broken plate
    for sx, sy in ((150, 560), (205, 585), (470, 585), (520, 565), (120, 610)):
        c.circle(sx, sy, 15, (104, 168, 84))
        c.circle(sx - 4, sy - 4, 6, (140, 196, 110))
    for cx0, cy0 in ((180, 620), (455, 612)):
        c.poly([(cx0, cy0), (cx0 + 74, cy0 + 12), (cx0 + 6, cy0 + 20)],
               (238, 128, 52))
    c.ellipse(140, 520, 42, 15, (168, 34, 52))
    c.circle(105, 505, 9, (168, 34, 52))
    c.poly([(470, 640), (545, 628), (520, 668)], (225, 230, 240))
    c.poly([(250, 655), (315, 645), (295, 678)], (225, 230, 240))
    # Tipped wine glass
    c.line(600, 505, 648, 468, 6, (190, 215, 230))
    c.ellipse(655, 460, 24, 15, (150, 40, 60))

    # Gravy paw prints trailing from table to dog: the evidence
    for px, py, s in ((430, 945, 1.0), (505, 905, 0.92), (470, 862, 0.85),
                      (545, 828, 0.8)):
        c.ellipse(px, py, 17 * s, 13 * s, GRAVY)
        for ox in (-16, 0, 16):
            c.circle(px + ox * s, py - 17 * s, 7 * s, GRAVY)

    # The dog: sitting centre-right, caught mid-innocence
    c.ellipse(760, 945, 185, 34, (110, 70, 40))              # shadow
    c.curve([(880, 900), (955, 880), (965, 800)], 34, DOG_D)  # tucked tail
    c.ellipse(765, 790, 150, 165, DOG)                       # body
    c.ellipse(745, 820, 92, 120, DOG_L)                      # belly
    c.ellipse(640, 930, 72, 34, DOG)                         # haunch feet
    c.ellipse(875, 930, 72, 34, DOG)
    for fx in (612, 640, 668, 847, 875, 903):
        c.line(fx, 918, fx, 940, 5, DOG_D)
    # Raised front paw: "wasn't me"
    c.line(680, 760, 600, 660, 52, DOG)
    c.ellipse(592, 648, 40, 46, DOG_L)
    for ox in (-24, 0, 24):
        c.circle(592 + ox, 612, 13, DOG_L)
        c.circle(592 + ox, 612, 6, (214, 150, 150))
    c.ellipse(592, 662, 20, 16, (214, 150, 150))             # paw pad
    # Other front leg planted in the gravy
    c.line(845, 770, 860, 905, 54, DOG)
    c.ellipse(862, 918, 46, 26, DOG_L)
    c.ellipse(862, 930, 40, 13, GRAVY)
    # Head, big and expressive
    c.ellipse(628, 470, 52, 118, DOG_D)                      # floppy ears
    c.ellipse(888, 470, 52, 118, DOG_D)
    c.ellipse(758, 455, 148, 138, DOG)
    c.ellipse(758, 535, 92, 66, DOG_L)                       # muzzle
    c.ellipse(716, 548, 40, 24, GRAVY)                       # gravy on muzzle
    c.circle(688, 572, 12, GRAVY)
    c.ellipse(758, 505, 34, 24, INK)                         # nose
    c.circle(746, 497, 9, (120, 100, 92))
    c.curve([(726, 562), (744, 550), (758, 562), (774, 550), (792, 562)],
            7, INK)                                          # wobbly guilty mouth
    # Wide eyes glancing sideways at the turkey
    for ex in (700, 818):
        c.ellipse(ex, 440, 34, 40, WHITE)
        c.circle(ex - 13, 448, 15, INK)
        c.circle(ex - 18, 442, 5, WHITE)
    c.curve([(662, 388), (700, 372), (736, 386)], 10, DOG_D)  # raised brows
    c.curve([(782, 386), (818, 372), (854, 388)], 10, DOG_D)
    c.circle(648, 512, 24, (240, 170, 150))                   # blush
    c.circle(870, 512, 24, (240, 170, 150))
    # Santa hat askew
    c.poly([(668, 372), (800, 300), (918, 318), (845, 392)], RED)
    c.curve([(668, 372), (760, 398), (845, 392)], 34, WHITE)
    c.circle(920, 322, 30, WHITE)
    # Collar, bell, and the sign that protests too much
    c.curve([(668, 600), (758, 632), (850, 600)], 26, RED_D)
    c.circle(758, 638, 20, GOLD)
    c.line(744, 646, 772, 646, 5, BROWN)
    c.line(700, 622, 690, 672, 5, BROWN)
    c.line(818, 622, 828, 672, 5, BROWN)
    c.rounded(648, 668, 222, 76, 12, (250, 240, 214))
    c.rounded(656, 676, 206, 60, 9, WHITE)
    c.text(688, 688, "NOT ME", 5, RED_D)
    # One last giveaway: a sprout balanced on the hat, unnoticed
    c.circle(790, 322, 17, (104, 168, 84))
    c.circle(784, 316, 7, (140, 196, 110))


def main():
    canvas = Canvas()
    draw(canvas)
    override = os.environ.get("OUTPUT_DIR")
    path = Path(override) / "entry.png" if override else Path("/output/entry.png")
    path.parent.mkdir(parents=True, exist_ok=True)
    data = canvas.png_bytes()
    path.write_bytes(data)
    print(f"wrote {path} ({len(data)} bytes, {SIZE}x{SIZE})")


if __name__ == "__main__":
    main()
