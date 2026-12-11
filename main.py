#!/usr/bin/env python3
"""The 3 A.M. Meeting - one fridge, one joke, stdlib only."""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for anti-aliasing


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """Tiny scanline rasterizer on an RGB bytearray (no dependencies)."""

    def __init__(self, w, h, ss=SS):
        self.w, self.h, self.ss = w * ss, h * ss, ss
        self.buf = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def gradient(self, x, y, w, h, top, bottom):
        s = self.ss
        for yy in range(int(y * s), int((y + h) * s)):
            t = (yy / s - y) / max(1, h)
            self._span(yy, x * s, (x + w) * s - 1, mix(top, bottom, t))

    def rect(self, x, y, w, h, color, r=0):
        s = self.ss
        if r <= 0:
            for yy in range(int(y * s), int((y + h) * s)):
                self._span(yy, x * s, (x + w) * s - 1, color)
            return
        for yy in range(int(y * s), int((y + h) * s)):
            cy = yy / s
            dy = max(y + r - cy, cy - (y + h - r), 0)
            inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0
            self._span(yy, (x + inset) * s, (x + w - inset) * s - 1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        s = self.ss
        for yy in range(int((cy - ry) * s), int((cy + ry) * s) + 1):
            t = ((yy / s - cy) / ry) ** 2
            if t > 1:
                continue
            dx = rx * math.sqrt(1 - t)
            self._span(yy, (cx - dx) * s, (cx + dx) * s, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def poly(self, pts, color):
        s = self.ss
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * s), int(max(ys) * s) + 1):
            cy = yy / s
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= cy < y2) or (y2 <= cy < y1):
                    xs.append(x1 + (cy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, xs[i] * s, xs[i + 1] * s, color)

    def line(self, x1, y1, x2, y2, width, color):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                   (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
        self.circle(x1, y1, width / 2, color)
        self.circle(x2, y2, width / 2, color)

    def polyline(self, pts, width, color):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      width, color)

    def arc(self, cx, cy, r, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * r / 4))
        pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
                cy + r * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, width, color)

    def downscale_png(self, path):
        s, w, h, buf = self.ss, self.w // self.ss, self.h // self.ss, self.buf
        raw = bytearray()
        for y in range(h):
            raw.append(0)
            rows = [ (y * s + k) * self.w * 3 for k in range(s) ]
            for x in range(w):
                for c in range(3):
                    total = 0
                    for base in rows:
                        i = base + x * s * 3 + c
                        total += buf[i] + buf[i + 3]
                    raw.append(total // (s * s))
        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data +
                    struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
        png = (b"\x89PNG\r\n\x1a\n" +
               chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) +
               chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
               chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)


FONT = {
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
}


def pixel_text(c, text, x, y, scale, color):
    cx = x
    for ch in text:
        glyph = FONT.get(ch)
        if glyph:
            for row, line in enumerate(glyph):
                for col, bit in enumerate(line):
                    if bit == "1":
                        c.rect(cx + col * scale, y + row * scale,
                               scale, scale, color)
        cx += 6 * scale


def eye(c, cx, cy, r, look_x=0, look_y=0, closed=False):
    if closed:
        c.arc(cx, cy - r * 0.4, r, math.radians(20), math.radians(160),
              max(3, r * 0.32), (38, 34, 48))
        return
    c.ellipse(cx, cy, r * 0.82, r, (255, 255, 255))
    c.circle(cx + look_x, cy + look_y, r * 0.42, (38, 34, 48))
    c.circle(cx + look_x - r * 0.14, cy + look_y - r * 0.16,
             r * 0.14, (255, 255, 255))

INK = (38, 34, 48)
WHITE = (255, 252, 244)


def draw_room(c):
    c.gradient(0, 0, W, H, (16, 22, 58), (5, 8, 30))
    # faint stars / window dots in the dark kitchen
    for x, y, r in [(60, 60, 3), (150, 300, 2), (70, 470, 3), (940, 90, 3),
                    (965, 330, 2), (925, 560, 3), (120, 760, 2), (950, 800, 2)]:
        c.circle(x, y, r, (120, 140, 200))
    c.rect(0, 938, W, 86, (10, 12, 34))
    c.ellipse(535, 958, 430, 34, (38, 52, 96))  # fridge light on floor
    # wall clock: exactly 3:00
    c.circle(108, 150, 70, (24, 28, 58))
    c.circle(108, 150, 62, (238, 240, 235))
    for ang in range(0, 360, 30):
        a = math.radians(ang)
        c.line(108 + 50 * math.cos(a), 150 + 50 * math.sin(a),
               108 + 57 * math.cos(a), 150 + 57 * math.sin(a), 4, INK)
    c.line(108, 150, 108, 108, 8, INK)          # minute hand up
    c.line(108, 150, 146, 150, 10, (220, 60, 70))  # hour hand on 3
    c.circle(108, 150, 7, INK)
    # crescent moon, top right
    c.circle(938, 128, 42, (245, 222, 130))
    c.circle(962, 112, 38, (13, 18, 50))


def draw_fridge(c):
    c.rect(198, 48, 674, 922, (168, 188, 205), r=38)      # outer shell
    c.rect(214, 64, 642, 890, (210, 226, 236), r=30)
    c.gradient(238, 88, 594, 842, (232, 247, 252), (150, 198, 226))
    c.ellipse(535, 116, 132, 26, (244, 248, 222))          # interior light
    c.rect(498, 94, 74, 18, (255, 238, 160), r=8)
    # side walls shading
    c.rect(238, 88, 26, 842, (196, 224, 238))
    c.rect(806, 88, 26, 842, (126, 176, 208))
    # shelves
    for y in (312, 706, 852):
        c.rect(252, y, 566, 16, (240, 250, 252), r=6)
        c.rect(252, y + 12, 566, 6, (130, 180, 205))
        for x in range(282, 800, 52):  # wire hint
            c.rect(x, y + 2, 4, 12, (180, 214, 230))
    # crisper drawer at the bottom
    c.rect(286, 872, 498, 52, (176, 216, 232), r=12)
    c.rect(470, 890, 130, 10, (120, 170, 198), r=5)


def draw_cake(c):
    """Top shelf: bitten cake slice pretending to be asleep."""
    c.ellipse(408, 306, 150, 20, (255, 255, 255))       # plate
    c.ellipse(408, 300, 150, 20, (205, 226, 238))
    # wedge body, point to the right
    c.poly([(300, 292), (310, 196), (516, 258), (516, 292)], (250, 214, 150))
    c.poly([(310, 196), (516, 258), (516, 272), (306, 226)], (255, 240, 214))
    c.poly([(300, 292), (310, 196), (348, 206), (340, 292)], (244, 130, 160))
    # pink frosting drips along the top edge
    for x, y, r in [(330, 204, 20), (378, 216, 17), (426, 230, 15),
                    (470, 243, 13), (508, 254, 11)]:
        c.circle(x, y, r, (244, 130, 160))
    c.circle(352, 182, 20, (214, 40, 70))                # cherry
    c.arc(352, 168, 22, math.radians(250), math.radians(345), 5, (90, 60, 40))
    c.circle(345, 175, 6, (255, 170, 185))
    # the bite: two scoops taken out of the point, fridge-coloured,
    # with crumbs left on the plate as evidence
    c.circle(508, 248, 24, (216, 238, 247))
    c.circle(512, 280, 20, (214, 237, 246))
    c.circle(490, 264, 14, (215, 238, 247))
    for x, y, r in [(486, 298, 5), (512, 304, 4), (462, 302, 4)]:
        c.circle(x, y, r, (238, 196, 130))
    # guilty sleeping face
    eye(c, 398, 252, 13, closed=True)
    eye(c, 448, 260, 13, closed=True)
    c.arc(424, 282, 12, math.radians(15), math.radians(150), 4, INK)
    c.ellipse(372, 272, 13, 8, (250, 170, 170))
    pixel_text(c, "Z", 540, 168, 5, (90, 130, 190))
    pixel_text(c, "Z", 586, 128, 7, (90, 130, 190))
    # jam jar neighbour, also dozing
    c.rect(656, 214, 92, 92, (196, 52, 78), r=16)
    c.rect(650, 196, 104, 26, (240, 190, 70), r=8)
    c.rect(676, 238, 52, 44, (255, 244, 220), r=8)
    eye(c, 690, 258, 8, closed=True)
    eye(c, 716, 258, 8, closed=True)
    c.ellipse(702, 274, 7, 5, (140, 40, 60))
    # sauce bottles far left of top shelf
    c.rect(268, 232, 34, 74, (226, 70, 60), r=10)
    c.rect(278, 214, 14, 22, (250, 210, 90), r=4)

def draw_cheese(c):
    c.line(300, 600, 262, 520, 16, (238, 170, 40))       # voting arm up
    c.circle(260, 514, 15, (250, 196, 64))
    c.poly([(272, 708), (286, 536), (444, 632), (444, 708)], (250, 196, 64))
    c.poly([(286, 536), (444, 632), (444, 660), (282, 578)], (252, 214, 96))
    for x, y, r in [(322, 640, 17), (392, 668, 13), (356, 600, 10)]:
        c.circle(x, y, r, (232, 164, 44))
    eye(c, 316, 592, 15, look_x=5)
    eye(c, 356, 604, 14, look_x=5)
    c.line(298, 568, 330, 576, 6, INK)                   # serious brows
    c.line(372, 582, 344, 590, 6, INK)
    c.line(322, 644, 354, 640, 6, INK)                   # flat mouth
    c.ellipse(300, 626, 12, 8, (248, 176, 120))


def draw_carrot(c):
    # front row, leaning in, horrified by the agenda
    for dx in (-16, 0, 16):                              # green tops
        c.line(398, 548, 398 + dx * 1.6, 486, 13, (64, 170, 84))
    c.poly([(360, 556), (436, 556), (402, 714)], (244, 124, 44))
    c.poly([(360, 556), (386, 556), (384, 714), (402, 714)], (250, 142, 62))
    c.line(376, 606, 414, 600, 6, (214, 96, 32))
    c.line(386, 652, 414, 648, 6, (214, 96, 32))
    eye(c, 384, 582, 12, look_x=4, look_y=-2)
    eye(c, 416, 582, 12, look_x=4, look_y=-2)
    c.line(368, 560, 394, 566, 5, INK)
    c.line(430, 560, 406, 566, 5, INK)
    c.ellipse(401, 616, 9, 12, (120, 50, 30))            # shocked O mouth
    c.ellipse(368, 606, 10, 7, (250, 180, 130))
    c.line(428, 624, 466, 668, 13, (244, 124, 44))       # arm to the table
    c.circle(470, 672, 11, (244, 124, 44))


def draw_milk(c):
    """Chairman of the meeting, spoon raised like a gavel."""
    c.line(566, 528, 642, 438, 27, (196, 212, 226))      # arm outline
    c.line(566, 528, 642, 438, 19, WHITE)                # raised arm
    for x1, y1, x2, y2 in [(668, 330, 650, 350), (758, 330, 772, 352)]:
        c.line(x1, y1, x2, y2, 6, (120, 170, 210))       # spoon motion lines
    c.line(640, 440, 700, 368, 11, (176, 186, 198))      # spoon handle
    c.ellipse(712, 348, 24, 36, (205, 216, 228))         # spoon head
    c.ellipse(712, 348, 15, 26, (232, 240, 248))
    c.circle(644, 436, 17, WHITE)                        # hand
    c.line(458, 540, 420, 648, 20, (232, 238, 244))      # other arm down
    c.circle(418, 654, 16, WHITE)
    # bottle
    c.rect(452, 442, 124, 268, WHITE, r=30)
    c.poly([(452, 486), (484, 402), (544, 402), (576, 486)], WHITE)
    c.rect(484, 392, 60, 34, WHITE)
    c.rect(474, 356, 80, 42, (220, 60, 70), r=9)         # red cap
    for x in range(486, 548, 14):
        c.rect(x, 360, 5, 34, (190, 44, 58))
    c.rect(452, 442, 20, 268, (224, 234, 242), r=10)     # shading
    # bow tie: he is running this meeting
    c.poly([(514, 452), (478, 434), (478, 470)], (220, 60, 70))
    c.poly([(514, 452), (550, 434), (550, 470)], (220, 60, 70))
    c.circle(514, 452, 9, (170, 36, 52))
    # face: stern, mid-speech
    eye(c, 488, 506, 16, look_x=-4)
    eye(c, 542, 506, 16, look_x=4)
    c.line(468, 478, 502, 488, 7, INK)
    c.line(562, 478, 528, 488, 7, INK)
    c.ellipse(515, 548, 15, 19, (120, 50, 46))           # open mouth
    c.ellipse(515, 558, 10, 8, (226, 110, 110))
    c.ellipse(466, 536, 12, 8, (250, 190, 190))
    c.ellipse(564, 536, 12, 8, (250, 190, 190))
    # label
    c.rect(468, 592, 92, 88, (64, 130, 210), r=10)
    c.rect(468, 592, 92, 16, (46, 104, 180), r=8)
    pixel_text(c, "MILK", 480, 622, 3, WHITE)


def draw_egg(c):
    c.ellipse(630, 628, 46, 84, WHITE)
    c.ellipse(630, 628, 46, 84, (250, 248, 240))
    c.circle(630, 642, 31, (250, 178, 44))               # yolk face
    eye(c, 618, 634, 10, look_x=-4, look_y=-2)
    eye(c, 644, 634, 10, look_x=-4, look_y=-2)
    c.arc(631, 650, 10, math.radians(200), math.radians(340), 4, INK)
    c.line(664, 640, 692, 604, 12, (226, 234, 240))      # tiny voting arm
    c.circle(694, 600, 11, WHITE)


def draw_pizza(c):
    c.line(786, 566, 824, 492, 16, (240, 190, 96))       # voting arm up
    c.circle(826, 486, 15, (250, 206, 110))
    c.poly([(668, 528), (806, 528), (738, 714)], (250, 206, 110))
    c.poly([(668, 528), (806, 528), (792, 566), (682, 566)], (252, 222, 140))
    # crust
    c.polyline([(664, 528), (700, 508), (738, 502), (776, 508), (810, 528)],
               34, (222, 154, 74))
    for x, y in [(706, 592), (768, 584), (738, 648)]:    # pepperoni
        c.circle(x, y, 19, (206, 62, 58))
        c.circle(x, y, 13, (222, 84, 76))
    eye(c, 714, 560, 14, look_x=-5)
    eye(c, 758, 560, 14, look_x=-5)
    c.line(696, 536, 726, 544, 6, INK)
    c.line(776, 536, 748, 544, 6, INK)
    c.ellipse(736, 612, 10, 13, (120, 50, 30))           # gasp
    # melting cheese drip
    c.ellipse(700, 660, 10, 24, (250, 206, 110))


def draw_meeting_table(c):
    # papers and mugs on the shelf in front of the committee
    for x, tilt in [(300, -8), (478, 6), (648, -5)]:
        c.poly([(x, 700), (x + 74, 700 + tilt), (x + 78, 734),
                (x + 4, 734 - tilt)], (255, 255, 255))
        for i in range(3):
            c.line(x + 12, 710 + i * 8, x + 62, 710 + tilt // 2 + i * 8,
                   3, (170, 190, 210))
    for x, col in [(420, (220, 60, 70)), (596, (64, 130, 210)),
                   (756, (64, 170, 120))]:
        c.rect(x, 692, 34, 30, col, r=6)
        c.arc(x + 40, 707, 11, math.radians(-80), math.radians(80), 5, col)
        c.arc(x + 12, 682, 9, math.radians(200), math.radians(330), 3,
              (210, 232, 244))  # steam curl


def draw_bottom(c):
    """Sleepy jars below, in dimmer light."""
    c.rect(292, 764, 70, 88, (150, 190, 214), r=12)      # carton
    c.poly([(292, 764), (327, 736), (362, 764)], (120, 168, 200))
    eye(c, 314, 806, 8, closed=True)
    eye(c, 342, 806, 8, closed=True)
    c.rect(404, 778, 58, 74, (170, 120, 190), r=12)      # grape jar
    c.rect(400, 762, 66, 20, (240, 190, 70), r=7)
    eye(c, 424, 812, 7, closed=True)
    eye(c, 446, 812, 7, closed=True)
    for x in range(540, 640, 34):                        # greens
        c.circle(x, 800, 30, (86, 168, 104))
        c.circle(x + 14, 776, 24, (104, 188, 120))
    c.rect(516, 812, 150, 40, (190, 220, 234), r=10)
    c.rect(700, 770, 52, 82, (226, 150, 70), r=12)       # juice
    c.rect(714, 748, 24, 26, (250, 210, 90), r=5)
    eye(c, 716, 806, 7, closed=True)
    eye(c, 738, 806, 7, closed=True)
    # a whisper of cold mist along the bottom shelf only
    for x, y, rx in [(360, 864, 54), (520, 870, 40), (700, 864, 50)]:
        c.ellipse(x, y, rx, 8, (228, 244, 250))

def main():
    c = Canvas(W, H)
    draw_room(c)
    draw_fridge(c)
    draw_cake(c)
    draw_cheese(c)
    draw_pizza(c)
    draw_egg(c)
    draw_milk(c)
    draw_carrot(c)
    draw_meeting_table(c)
    draw_bottom(c)
    os.makedirs("/output", exist_ok=True)
    path = "/output/entry.png"
    c.downscale_png(path)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
