"""Original icons for the PopTracker pack, drawn from code (no game art).

build_poptracker.py calls draw_all(). To look at them all at once:
    <AP venv python> tools/tracker_icons.py poptracker/skill_icon_preview.png
Coordinates are in a 64 x 64 square. Each icon = a coloured tile + a drawing with
an automatic dark outline. The bottom right corner stays simple: PopTracker puts
the level number there. They're shown at about 40 pixels, so shapes are bold.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

S = 6  # drawn at 6x, then shrunk
DARK = (22, 20, 32)
STEEL, SHINE, WOOD, GOLD = (196, 206, 222), (240, 246, 255), (150, 94, 48), (245, 196, 66)
RED, ORANGE, YELLOW = (214, 52, 40), (247, 136, 38), (255, 222, 92)
ICE, BLUE, GREEN, PURPLE = (150, 222, 255), (70, 130, 230), (98, 196, 84), (160, 92, 214)
WHITE, GREY, SKIN = (250, 250, 250), (120, 124, 138), (250, 208, 166)


class Pen:
    """Drawing calls in 64-unit coordinates on a transparent layer."""

    def __init__(self):
        self.im = Image.new("RGBA", (64 * S, 64 * S))
        self.d = ImageDraw.Draw(self.im)

    def poly(self, pts, col):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=col)

    def blob(self, pts, col, steps=10):
        """Closed smooth curve through the points."""
        out, n = [], len(pts)
        for i in range(n):
            p0, p1, p2, p3 = (pts[(i + k) % n] for k in (-1, 0, 1, 2))
            for s in range(steps):
                t = s / steps
                out.append(tuple(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                                        + (3 * b - a - 3 * c + d) * t ** 3)
                                 for a, b, c, d in zip(p0, p1, p2, p3)))
        self.poly(out, col)

    def line(self, pts, col, w=4):
        self.d.line([(x * S, y * S) for x, y in pts], fill=col, width=int(w * S), joint="curve")
        for x, y in (pts[0], pts[-1]):
            self.dot(x, y, w / 2, col)

    def dot(self, x, y, r, col):
        self.oval(x, y, r, r, col)

    def oval(self, x, y, rx, ry, col):
        self.d.ellipse(((x - rx) * S, (y - ry) * S, (x + rx) * S, (y + ry) * S), fill=col)

    def arc(self, x, y, r, a0, a1, col, w=4):
        """Angles in degrees, clockwise from the right."""
        n = 40
        self.line([(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                    y + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)], col, w)

    def stamp(self, shape, angle=0, dx=0, dy=0, scale=1.0, fade=1.0):
        """Another drawing, turned clockwise around the middle, scaled and moved."""
        p = Pen()
        shape(p)
        im = outlined(p.im)
        size = int(64 * S * scale)
        im = im.resize((size, size), Image.LANCZOS).rotate(-angle, Image.BICUBIC, expand=False)
        if fade < 1:
            im.putalpha(im.getchannel("A").point(lambda a: int(a * fade)))
        full = Image.new("RGBA", self.im.size)
        full.paste(im, (int((64 * S - size) / 2 + dx * S), int((64 * S - size) / 2 + dy * S)))
        self.im.alpha_composite(full)
        self.d = ImageDraw.Draw(self.im)


def outlined(im, width=2.0):
    alpha = im.getchannel("A")
    for _ in range(int(width * S / 4)):
        alpha = alpha.filter(ImageFilter.MaxFilter(9))
    back = Image.new("RGBA", im.size, DARK + (0,))
    back.putalpha(alpha.filter(ImageFilter.GaussianBlur(S / 4)))
    back.alpha_composite(im)
    return back


def tile(shape, bg):
    n = 64 * S
    top, low = [min(255, int(c * 1.25)) for c in bg], [int(c * 0.62) for c in bg]
    fade = Image.linear_gradient("L").resize((n, n))
    ground = Image.composite(Image.new("RGB", (n, n), tuple(low)), Image.new("RGB", (n, n), tuple(top)), fade)
    mask = Image.new("L", (n, n))
    ImageDraw.Draw(mask).rounded_rectangle((2 * S, 2 * S, 62 * S, 62 * S), radius=11 * S, fill=255)
    im = Image.new("RGBA", (n, n))
    im.paste(ground, (0, 0), mask)
    p = Pen()
    shape(p)
    art = outlined(p.im)
    art.putalpha(Image.composite(art.getchannel("A"), Image.new("L", (n, n)), mask))
    im.alpha_composite(art)
    ImageDraw.Draw(im).rounded_rectangle((2 * S, 2 * S, 62 * S, 62 * S), radius=11 * S, outline=DARK, width=int(2.5 * S))
    return im.resize((64, 64), Image.LANCZOS)


# --- parts (upright, centred on 32,32) ---------------------------------------
def sword(p, blade=STEEL):
    p.poly([(32, 5), (37, 12), (37, 41), (27, 41), (27, 12)], blade)
    p.poly([(32, 5), (32, 41), (27, 41), (27, 12)], SHINE)
    p.line([(21, 43), (43, 43)], GOLD, 5)
    p.line([(32, 46), (32, 54)], WOOD, 5)
    p.dot(32, 57, 3.5, GOLD)


def knife(p):
    p.poly([(29, 12), (37, 20), (37, 38), (28, 38)], STEEL)
    p.poly([(29, 12), (32, 16), (32, 38), (28, 38)], SHINE)
    p.line([(24, 40), (41, 40)], GOLD, 4)
    p.line([(32, 43), (32, 53)], WOOD, 6)


def axe(p):
    p.line([(32, 8), (32, 57)], WOOD, 5)
    p.blob([(34, 14), (46, 8), (54, 20), (52, 34), (44, 36), (34, 28)], STEEL)
    p.blob([(47, 10), (54, 20), (52, 33), (48, 33), (49, 21)], SHINE)
    p.poly([(30, 16), (20, 13), (20, 27), (30, 25)], STEEL)


def spear(p):
    p.line([(32, 22), (32, 60)], WOOD, 4.5)
    p.poly([(32, 2), (40, 17), (32, 26), (24, 17)], STEEL)
    p.poly([(32, 2), (32, 26), (24, 17)], SHINE)
    p.line([(26, 28), (38, 28)], RED, 4)


def rod(p, gem=RED):
    p.line([(32, 24), (32, 59)], WOOD, 5)
    p.arc(32, 16, 11, 60, 300, GOLD, 4)
    p.dot(32, 16, 7, gem)
    p.dot(30, 13.5, 2, WHITE)


def shield(p, col=BLUE, rim=STEEL):
    outer = [(32, 7), (53, 13), (52, 34), (44, 48), (32, 57), (20, 48), (12, 34), (11, 13)]
    p.poly(outer, rim)
    p.poly([(32 + (x - 32) * .76, 31 + (y - 31) * .76) for x, y in outer], col)


def armor(p, col=STEEL):
    p.poly([(20, 13), (27, 18), (37, 18), (44, 13), (56, 20), (51, 31), (45, 29), (46, 52), (32, 56), (18, 52),
            (19, 29), (13, 31), (8, 20)], col)
    p.line([(32, 24), (32, 49)], GREY, 2)
    p.line([(22, 39), (42, 39)], GREY, 2)


def flame(p, x=32, y=34, k=1.0, cols=(RED, ORANGE, YELLOW)):
    outer = [(0, -27), (7, -13), (14, -17), (18, 4), (12, 19), (0, 24), (-12, 19), (-18, 4), (-11, -9), (-6, -11)]
    for col, m, dy in zip(cols, (1.0, .68, .36), (0, 6, 12)):
        p.blob([(x + a * m * k, y + (b * m + dy) * k) for a, b in outer], col)


def star(p, x, y, r, col, points=4, inner=.35, turn=0):
    p.poly([(x + (r if i % 2 == 0 else r * inner) * math.sin(math.pi * i / points + turn),
             y - (r if i % 2 == 0 else r * inner) * math.cos(math.pi * i / points + turn)) for i in range(2 * points)], col)


def cross(p, x, y, r, col, w=None):
    w = w or r * .72
    p.poly([(x - w / 2, y - r), (x + w / 2, y - r), (x + w / 2, y - w / 2), (x + r, y - w / 2), (x + r, y + w / 2),
            (x + w / 2, y + w / 2), (x + w / 2, y + r), (x - w / 2, y + r), (x - w / 2, y + w / 2), (x - r, y + w / 2),
            (x - r, y - w / 2), (x - w / 2, y - w / 2)], col)


def arrow(p, x, y0, y1, col, w=7):
    """Straight arrow from y0 to its tip at y1."""
    s = 1 if y1 > y0 else -1
    p.poly([(x - w / 2, y0), (x + w / 2, y0), (x + w / 2, y1 - s * w), (x + w * 1.25, y1 - s * w), (x, y1 + s * 2),
            (x - w * 1.25, y1 - s * w), (x - w / 2, y1 - s * w)], col)


def bolt(p, col=YELLOW, dx=0, dy=0, k=1.0):
    p.poly([(dx + 32 + a * k, dy + 32 + b * k) for a, b in
            ((4, -26), (-16, 5), (-3, 5), (-8, 26), (16, -7), (3, -7), (12, -26))], col)


def skull(p, x=32, y=30, k=1.0, col=WHITE):
    p.oval(x, y - 4 * k, 15 * k, 14 * k, col)
    p.poly([(x - 8 * k, y + 5 * k), (x + 8 * k, y + 5 * k), (x + 7 * k, y + 17 * k), (x - 7 * k, y + 17 * k)], col)
    for s in (-1, 1):
        p.dot(x + s * 6 * k, y - 2 * k, 4 * k, DARK)
    p.poly([(x, y + 3 * k), (x + 2.5 * k, y + 8 * k), (x - 2.5 * k, y + 8 * k)], DARK)
    for s in (-3, 0, 3):
        p.line([(x + s * k, y + 12 * k), (x + s * k, y + 16 * k)], DARK, 1.2 * k)


def drop(p, x, y, k, col):
    p.blob([(x, y - 15 * k), (x + 6 * k, y - 3 * k), (x + 9 * k, y + 6 * k), (x, y + 14 * k), (x - 9 * k, y + 6 * k),
            (x - 6 * k, y - 3 * k)], col)
    p.oval(x - 3 * k, y + 5 * k, 2 * k, 4 * k, WHITE)


def heart(p, x, y, k, col):
    p.blob([(x, y - 8 * k), (x + 10 * k, y - 15 * k), (x + 19 * k, y - 5 * k), (x + 12 * k, y + 9 * k), (x, y + 19 * k),
            (x - 12 * k, y + 9 * k), (x - 19 * k, y - 5 * k), (x - 10 * k, y - 15 * k)], col)


def person(p, x=32, col=WHITE, k=1.0, y=32):
    p.dot(x, y - 16 * k, 8 * k, col)
    p.blob([(x - 8 * k, y - 5 * k), (x + 8 * k, y - 5 * k), (x + 12 * k, y + 10 * k), (x + 8 * k, y + 24 * k),
            (x - 8 * k, y + 24 * k), (x - 12 * k, y + 10 * k)], col)


def bird(p, x=32, y=30, col=WHITE):
    """Seen from the side, wings up, flying right."""
    p.poly([(x - 12, y + 6), (x - 25, y + 2), (x - 22, y + 14)], col)
    p.oval(x, y + 7, 15, 7.5, col)
    p.dot(x + 14, y + 1, 7, col)
    p.poly([(x + 19, y - 2), (x + 28, y + 2), (x + 19, y + 5)], ORANGE)
    p.blob([(x + 6, y + 5), (x + 2, y - 10), (x - 12, y - 21), (x - 14, y - 8), (x - 9, y + 5)], col)
    p.line([(x + 5, y + 5), (x - 1, y - 8)], GREY, 2)
    p.dot(x + 15, y, 1.8, DARK)


# --- skills --------------------------------------------------------------------
def i_flail(p):
    p.line([(12, 54), (30, 24)], WOOD, 6)
    for i in range(4):
        p.dot(33 + i * 4, 20 + abs(i - 1.5) * -1.5, 2.6, GREY)
    star(p, 46, 33, 16, STEEL, 8, .62)
    p.dot(46, 33, 8.5, SHINE)


def i_bow(p):
    p.line([(18, 10), (18, 54)], SHINE, 1.8)
    p.arc(16, 32, 24, -66, 66, WOOD, 5.5)
    p.line([(10, 32), (48, 32)], STEEL, 3)
    p.poly([(58, 32), (46, 25), (46, 39)], STEEL)


def i_claws(p):
    for x in (18, 32, 46):
        p.blob([(x - 4, 38), (x - 3, 20), (x + 5, 6), (x + 5, 22), (x + 5, 38)], SHINE)
    p.poly([(11, 36), (53, 36), (50, 54), (14, 54)], WOOD)
    p.line([(13, 45), (51, 45)], GOLD, 3)


def i_armor_up(p):
    p.stamp(armor, dx=-5, dy=3, scale=.9)
    arrow(p, 49, 34, 10, GREEN, 8)


def i_break_armor(p):
    armor(p)
    p.line([(37, 12), (29, 25), (38, 33), (28, 44), (34, 57)], DARK, 4)


def i_efficacy(p):
    p.line([(27, 12), (37, 12)], WOOD, 6)
    p.poly([(28, 15), (36, 15), (36, 27), (28, 27)], SHINE)
    p.dot(32, 40, 16, SHINE)
    p.poly([(17.5, 38), (46.5, 38), (43, 48), (36, 53), (28, 53), (21, 48)], RED)
    star(p, 50, 18, 9, YELLOW)


def i_counter(p):
    p.stamp(lambda q: shield(q, BLUE), dx=-9, dy=3, scale=.8)
    p.arc(38, 30, 17, -110, 60, YELLOW, 5)
    p.poly([(36, 47), (50, 42), (49, 55)], YELLOW)


def i_tactics(p):
    p.line([(17, 8), (17, 57)], WOOD, 5)
    p.blob([(19, 10), (32, 14), (52, 9), (50, 22), (52, 35), (33, 38), (19, 34)], RED)
    star(p, 34, 24, 9, YELLOW, 5, .45)


def i_freeze(p):
    for a in range(0, 180, 60):
        c, s = math.cos(math.radians(a + 90)), math.sin(math.radians(a + 90))
        p.line([(32 - 24 * c, 32 - 24 * s), (32 + 24 * c, 32 + 24 * s)], ICE, 4)
        for e in (-1, 1):
            x, y = 32 + e * 13 * c, 32 + e * 13 * s
            for t in (-1, 1):
                b = math.radians(a + 90 + t * 50)
                p.line([(x, y), (x + e * 9 * math.cos(b), y + e * 9 * math.sin(b))], WHITE, 3)


def i_blast(p):
    star(p, 32, 32, 28, RED, 9, .62)
    star(p, 32, 32, 21, ORANGE, 9, .6, .2)
    star(p, 32, 32, 12, YELLOW, 9, .6)


def i_inferno(p):
    flame(p, 17, 38, .72)
    flame(p, 47, 38, .72)
    flame(p, 32, 33, 1.0)


def i_magic_shield(p):
    shield(p, PURPLE, GOLD)
    star(p, 32, 30, 14, WHITE, 4, .3)


def i_meditate(p):
    p.arc(32, 30, 25, 160, 380, ICE, 3)
    p.dot(32, 18, 8, WHITE)
    p.blob([(24, 28), (40, 28), (43, 44), (32, 48), (21, 44)], WHITE)
    p.line([(13, 51), (32, 46), (51, 51)], WHITE, 8)


def i_range(p):
    for r, c in ((25, WHITE), (19, RED), (13, WHITE), (7, RED)):
        p.dot(32, 32, r, c)
    p.line([(32, 32), (53, 11)], WOOD, 3.5)
    p.poly([(50, 6), (58, 14), (49, 16)], GOLD)


def i_enchant(p):
    p.stamp(i_bow, dx=-4, dy=4, scale=.9)
    star(p, 46, 16, 12, YELLOW)
    star(p, 53, 46, 6, YELLOW)


def i_anti_flying(p):
    bird(p, 31, 27)
    p.stamp(lambda q: arrow(q, 32, 60, 8, RED, 8), angle=40, dx=-2, dy=9, scale=.85)


def i_summon(p):
    p.oval(32, 50, 25, 9, PURPLE)
    p.oval(32, 50, 18, 5.5, (226, 190, 255))
    bird(p, 31, 28, YELLOW)


def i_critical(p):
    star(p, 32, 32, 28, YELLOW, 8, .5)
    p.poly([(27, 13), (37, 13), (34.5, 36), (29.5, 36)], RED)
    p.dot(32, 44, 4.5, RED)


def i_heal(p):
    cross(p, 32, 32, 22, WHITE)
    cross(p, 32, 32, 16, GREEN, 9)


def i_healing(p):
    heart(p, 32, 31, 1.3, RED)
    cross(p, 32, 30, 11, WHITE)


def i_breath(p, cols=(RED, ORANGE, YELLOW), head=GREEN):
    p.blob([(27, 33), (44, 18), (59, 14), (56, 30), (60, 44), (44, 46)], cols[0])
    p.blob([(27, 34), (42, 25), (53, 24), (50, 33), (52, 40), (41, 41)], cols[1])
    p.blob([(27, 34), (38, 30), (45, 32), (38, 37)], cols[2])
    p.poly([(7, 12), (17, 17), (31, 25), (26, 33), (33, 40), (23, 49), (7, 50)], head)
    p.poly([(9, 14), (3, 5), (18, 17)], WHITE)
    p.dot(17, 26, 2.8, DARK)


def i_weaken(p):
    p.stamp(sword, angle=0, dx=-9, dy=0, scale=.95)
    arrow(p, 47, 16, 46, PURPLE, 9)


def i_magic_res(p):
    shield(p, (44, 60, 120), GOLD)
    for x, y, c in ((32, 18, RED), (22, 30, ICE), (42, 30, YELLOW), (32, 42, PURPLE)):
        p.dot(x, y, 5, c)


def i_protect(p):
    shield(p, (226, 236, 250), GOLD)
    cross(p, 32, 30, 14, BLUE)


def i_resist(p):
    shield(p, (40, 130, 90), STEEL)
    bolt(p, YELLOW, 0, -1, .68)


def i_bless(p):
    p.d.ellipse((20 * S, 9 * S, 44 * S, 19 * S), outline=YELLOW, width=int(3.5 * S))
    for s in (-1, 1):
        p.blob([(32 + s * 4, 46), (32 + s * 9, 30), (32 + s * 26, 22), (32 + s * 26, 36), (32 + s * 18, 48), (32 + s * 8, 54)],
               WHITE)
        p.line([(32 + s * 12, 41), (32 + s * 22, 32)], ICE, 2)
    heart(p, 32, 40, .55, RED)


def i_shining_aura(p):
    for a in range(0, 360, 45):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        p.line([(32 + 19 * c, 32 + 19 * s), (32 + 25 * c, 32 + 25 * s)], YELLOW, 5)
    p.dot(32, 32, 14, YELLOW)
    p.dot(32, 32, 9, WHITE)


def i_evade(p):
    p.stamp(lambda q: person(q, 32, ICE), dx=-14, scale=.8, fade=.5)
    p.stamp(lambda q: person(q, 32, ICE), dx=-3, scale=.8, fade=.8)
    p.stamp(lambda q: person(q, 32, WHITE), dx=11, scale=.85)


def i_guts(p):
    p.poly([(22, 41), (42, 41), (41, 58), (23, 58)], SKIN)
    p.blob([(13, 18), (32, 14), (51, 18), (52, 34), (44, 45), (20, 45), (12, 34)], SKIN)
    for x in (22, 32, 42):
        p.line([(x, 16), (x, 29)], DARK, 2)
    p.line([(14, 32), (34, 32)], SKIN, 7)
    p.line([(14, 36), (34, 36)], DARK, 2)
    p.line([(23, 52), (41, 52)], RED, 5)


def i_stun(p):
    p.dot(32, 38, 17, SKIN)
    for x in (25, 39):
        p.line([(x - 3, 34), (x + 3, 40)], DARK, 2.4)
        p.line([(x + 3, 34), (x - 3, 40)], DARK, 2.4)
    p.line([(28, 47), (36, 47)], DARK, 2.4)
    for x, y in ((12, 19), (32, 11), (52, 19)):
        star(p, x, y, 8, YELLOW, 5, .45)


def i_demon_breath(p):
    i_breath(p, ((96, 40, 150), PURPLE, (236, 180, 255)), (150, 40, 60))


def i_venom(p):
    drop(p, 32, 30, 1.55, GREEN)
    skull(p, 32, 35, .6)


def i_darkness(p):
    p.dot(32, 32, 24, (92, 60, 150))
    p.dot(32, 32, 18, (52, 28, 92))
    p.dot(32, 32, 11, DARK)
    for a in (20, 140, 260):
        p.arc(32, 32, 21, a, a + 70, (206, 160, 255), 3)


def i_morph(p):
    p.arc(32, 32, 22, 200, 330, YELLOW, 5)
    p.arc(32, 32, 22, 20, 150, YELLOW, 5)
    p.poly([(55, 29), (46, 22), (57, 15)], YELLOW)
    p.poly([(9, 35), (18, 42), (7, 49)], YELLOW)
    p.blob([(21, 41), (23, 29), (32, 22), (41, 29), (43, 41), (32, 44)], GREEN)
    p.dot(28, 34, 2.4, DARK)
    p.dot(36, 34, 2.4, DARK)


def i_dagger_dance(p):
    for a, dx in ((-38, -13), (38, 13), (0, 0)):
        p.stamp(knife, angle=a, dx=dx, dy=-3 if a == 0 else 4, scale=.88)


def i_drain(p):
    heart(p, 23, 25, .95, RED)
    p.line([(32, 36), (46, 48)], (255, 120, 120), 4)
    p.poly([(56, 56), (41, 53), (52, 41)], (255, 120, 120))


def i_debris(p):
    for x, y, r in ((21, 23, 13), (45, 18, 8), (43, 42, 12), (18, 49, 7)):
        p.poly([(x - r, y - r * .2), (x - r * .4, y - r), (x + r * .7, y - r * .8), (x + r, y + r * .2), (x + r * .3, y + r),
                (x - r * .7, y + r * .8)], (164, 138, 112))
        p.poly([(x - r * .6, y - r * .2), (x - r * .3, y - r * .7), (x + r * .4, y - r * .5), (x, y)], (206, 184, 158))


def i_shadow(p):
    p.stamp(lambda q: person(q, 32, (74, 66, 110)), dx=10, dy=0, scale=.95)
    p.stamp(lambda q: person(q, 32, WHITE), dx=-9, dy=3, scale=.95)


def i_speed(p):
    p.poly([(22, 14), (37, 14), (38, 33), (55, 40), (56, 50), (20, 50)], WOOD)
    p.line([(21, 51), (56, 51)], GOLD, 4)
    p.blob([(23, 30), (6, 18), (9, 30), (5, 36), (12, 41), (24, 42)], WHITE)
    p.line([(23, 18), (37, 18)], GOLD, 4)


def i_replace(p):
    p.poly([(20, 22), (44, 22), (44, 52), (20, 52)], WOOD)
    p.oval(32, 52, 12, 4.5, WOOD)
    p.oval(32, 22, 12, 5, (226, 178, 122))
    p.arc(32, 22, 5, 0, 360, WOOD, 1.5)
    p.line([(26, 33), (26, 46)], DARK, 2)
    p.line([(37, 30), (37, 40)], DARK, 2)
    for x, y, r in ((12, 50, 8), (52, 48, 8), (51, 15, 6)):
        p.dot(x, y, r, WHITE)


def i_backstab(p):
    p.stamp(lambda q: person(q, 32, GREY), dx=-8, dy=3, scale=.98)
    p.stamp(knife, angle=-112, dx=13, dy=-1, scale=.85)


def turned(shape, angle=40):
    return lambda p: p.stamp(shape, angle=angle, scale=1.02)


BROWN, STONE = (128, 96, 66), (92, 104, 124)
C_FIRE, C_ICE, C_VOLT, C_HOLY = (122, 36, 34), (36, 84, 150), (70, 66, 130), (196, 148, 60)
C_HEAL, C_DARK, C_BODY = (56, 128, 92), (82, 52, 118), (160, 92, 48)
SKILLS = {
    "Sword": (turned(sword), STONE), "Axe": (turned(axe, 30), STONE), "Spear": (turned(spear), STONE),
    "Shield": (shield, STONE), "Flail": (i_flail, STONE), "Rod": (turned(rod), STONE), "Bow": (i_bow, STONE),
    "Claws": (i_claws, STONE), "Knife": (turned(knife), STONE),
    "Armor Up": (i_armor_up, BROWN), "Break Armor": (i_break_armor, C_FIRE), "Efficacy": (i_efficacy, C_HEAL),
    "Counter": (i_counter, C_BODY), "Tactics": (i_tactics, C_ICE),
    "Blaze": (flame, C_FIRE), "Freeze": (i_freeze, C_ICE), "Spark": (bolt, C_VOLT), "Blast": (i_blast, BROWN),
    "Inferno": (i_inferno, C_FIRE), "Magic Shield": (i_magic_shield, C_ICE), "Meditate": (i_meditate, C_VOLT),
    "Range": (i_range, C_HEAL), "Enchant": (i_enchant, C_DARK), "Anti-flying": (i_anti_flying, C_ICE),
    "Summon": (i_summon, C_VOLT), "Critical": (i_critical, C_FIRE), "Healing": (i_healing, C_HEAL),
    "Breath": (i_breath, C_FIRE), "Weaken": (i_weaken, C_DARK), "Magic Res": (i_magic_res, BROWN),
    "Heal": (i_heal, C_HEAL), "Protect": (i_protect, C_HOLY), "Resist": (i_resist, C_VOLT), "Bless": (i_bless, C_HOLY),
    "Shining Aura": (i_shining_aura, C_HOLY),
    "Evade": (i_evade, C_BODY), "Guts": (i_guts, C_FIRE), "Stun": (i_stun, C_BODY),
    "Demon Breath": (i_demon_breath, C_DARK), "Venom": (i_venom, (54, 84, 60)), "Darkness": (i_darkness, C_DARK),
    "Morph": (i_morph, C_DARK), "Dagger Dance": (i_dagger_dance, C_DARK), "Drain": (i_drain, C_DARK),
    "Debris": (i_debris, BROWN), "Shadow": (i_shadow, C_VOLT), "Speed": (i_speed, C_ICE),
    "Replace": (i_replace, C_HEAL), "Backstab": (i_backstab, C_FIRE),
}


# --- classes: a head each --------------------------------------------------------
def eyes(p, y=37, gap=7, col=DARK, r=2.8):
    for s in (-1, 1):
        p.oval(32 + s * gap, y, r, r * 1.5, col)


def k_warrior(p):
    p.oval(32, 37, 16, 17, SKIN)
    p.blob([(13, 36), (9, 22), (19, 18), (20, 7), (31, 12), (42, 5), (44, 17), (55, 21), (51, 36), (45, 27), (32, 24),
            (19, 27)], ORANGE)
    p.line([(16, 28), (32, 25), (48, 28)], BLUE, 5)
    eyes(p, 39)


def k_sorceress(p):
    p.blob([(16, 30), (48, 30), (53, 56), (43, 58), (21, 58), (11, 56)], (238, 126, 168))
    p.oval(32, 40, 14, 14, SKIN)
    p.poly([(17, 30), (28, 12), (42, 3), (40, 14), (47, 30)], PURPLE)
    p.oval(32, 30, 25, 6, PURPLE)
    p.line([(19, 26), (45, 26)], GOLD, 4)
    eyes(p, 42, 6)


def k_archer(p):
    for s in (-1, 1):
        p.poly([(32 + s * 12, 34), (32 + s * 29, 25), (32 + s * 14, 45)], SKIN)
    p.oval(32, 39, 15, 16, SKIN)
    p.blob([(14, 36), (14, 20), (32, 9), (50, 20), (50, 36), (44, 28), (32, 26), (20, 28)], GREEN)
    p.blob([(42, 22), (46, 8), (58, 3), (56, 14), (47, 24)], RED)
    eyes(p, 40, 6)


def k_dragonute(p):
    for s in (-1, 1):
        p.poly([(32 + s * 9, 20), (32 + s * 21, 4), (32 + s * 19, 25)], (240, 226, 190))
    p.blob([(16, 26), (32, 14), (48, 26), (48, 38), (42, 54), (32, 58), (22, 54), (16, 38)], (60, 150, 90))
    p.blob([(22, 44), (32, 40), (42, 44), (40, 54), (32, 57), (24, 54)], (150, 214, 130))
    for s in (-1, 1):
        p.poly([(32 + s * 5, 35), (32 + s * 14, 29), (32 + s * 13, 37)], YELLOW)
        p.dot(32 + s * 4, 48, 1.6, DARK)


def k_priestess(p):
    p.blob([(14, 30), (32, 6), (50, 30), (53, 56), (32, 60), (11, 56)], WHITE)
    p.oval(32, 38, 13, 15, SKIN)
    p.blob([(19, 36), (21, 25), (32, 22), (43, 25), (45, 36), (38, 29), (32, 30), (26, 29)], YELLOW)
    cross(p, 32, 15, 6, BLUE, 4)
    eyes(p, 40, 6)


def k_brawler(p):
    for s in (-1, 1):
        p.poly([(32 + s * 5, 22), (32 + s * 19, 4), (32 + s * 22, 30)], (150, 160, 184))
        p.poly([(32 + s * 11, 20), (32 + s * 17, 11), (32 + s * 18, 25)], (236, 160, 160))
    p.blob([(10, 38), (16, 22), (32, 16), (48, 22), (54, 38), (44, 46), (32, 60), (20, 46)], (150, 160, 184))
    p.blob([(24, 42), (32, 34), (40, 42), (37, 53), (32, 58), (27, 53)], WHITE)
    p.oval(32, 43, 4.5, 3.5, DARK)
    for s in (-1, 1):
        p.poly([(32 + s * 7, 35), (32 + s * 16, 29), (32 + s * 15, 37)], YELLOW)


def k_dark_wizard(p):
    p.blob([(12, 34), (18, 14), (32, 5), (46, 14), (52, 34), (55, 58), (32, 60), (9, 58)], (104, 62, 150))
    p.blob([(20, 36), (24, 23), (32, 18), (40, 23), (44, 36), (40, 49), (32, 53), (24, 49)], DARK)
    for s in (-1, 1):
        p.oval(32 + s * 6, 37, 3.4, 4, RED)
        p.oval(32 + s * 6, 37, 1.6, 2, YELLOW)


def k_ninja(p):
    p.blob([(46, 22), (60, 16), (57, 26), (61, 33), (48, 29)], RED)
    p.oval(32, 34, 20, 23, (52, 66, 112))
    p.blob([(16, 33), (22, 28), (42, 28), (48, 33), (44, 41), (32, 42), (20, 41)], SKIN)
    p.line([(14, 24), (32, 21), (50, 24)], RED, 5)
    p.poly([(25, 17), (39, 17), (38, 26), (26, 26)], STEEL)
    eyes(p, 35, 7, r=2.4)


CLASSES = {
    "Warrior": (k_warrior, (70, 96, 150)), "Sorceress": (k_sorceress, (58, 120, 128)), "Archer": (k_archer, (150, 112, 60)),
    "Dragonute": (k_dragonute, (136, 62, 54)), "Priestess": (k_priestess, (84, 130, 190)), "Brawler": (k_brawler, (150, 84, 48)),
    "Dark Wizard": (k_dark_wizard, (60, 84, 80)), "Ninja": (k_ninja, (126, 130, 150)),
}


# --- the rest ---------------------------------------------------------------------
def i_levels(p):
    for dy, col in ((0, YELLOW), (17, ORANGE)):
        p.poly([(32, 9 + dy), (54, 31 + dy), (43, 31 + dy), (32, 21 + dy), (21, 31 + dy), (10, 31 + dy)], col)


def i_colosseum(p):
    for s in (-1, 1):
        p.arc(32 + s * 14, 22, 8, 0, 360, GOLD, 4)
    p.blob([(16, 10), (48, 10), (46, 28), (36, 39), (28, 39), (18, 28)], GOLD)
    p.poly([(29, 37), (35, 37), (36, 48), (28, 48)], GOLD)
    p.line([(21, 52), (43, 52)], WOOD, 8)
    star(p, 32, 22, 8, WHITE, 5, .45)


def i_unknown(p):
    p.arc(32, 23, 11, 180, 390, WHITE, 7)
    p.line([(40, 30), (32, 37), (32, 42)], WHITE, 7)
    p.dot(32, 53, 4.5, WHITE)


def i_empty(p):
    star(p, 32, 32, 20, GREY, 4, .4)


OTHER = {"items/levels": (i_levels, (54, 104, 176)), "items/colosseum": (i_colosseum, (140, 60, 54)),
         "items/class": (i_unknown, (84, 86, 106)),
         **{f"skills/slot{k}": (i_empty, (70, 72, 90)) for k in range(1, 9)}}


def draw_all(folder, slug):
    """folder/skills, /classes and /items. Returns the paths by name."""
    jobs = {**{n: (f"skills/{slug(n)}", v) for n, v in SKILLS.items()},
            **{n: (f"classes/{slug(n)}", v) for n, v in CLASSES.items()},
            **{n: (n, v) for n, v in OTHER.items()}}
    paths = {}
    for name, (rel, (shape, bg)) in jobs.items():
        paths[name] = os.path.join(folder, rel + ".png")
        os.makedirs(os.path.dirname(paths[name]), exist_ok=True)
        tile(shape, bg).save(paths[name])
    return paths


if __name__ == "__main__":
    from PIL import ImageFont
    shown = [*CLASSES.items(), *SKILLS.items(), *list(OTHER.items())[:4]]
    cols, w, h = 10, 100, 92
    sheet = Image.new("RGB", (cols * w, -(-len(shown) // cols) * h), (32, 32, 40))
    d = ImageDraw.Draw(sheet)
    for i, (name, (shape, bg)) in enumerate(shown):
        x, y, im = i % cols * w, i // cols * h, tile(shape, bg)
        sheet.paste(im, (x + 18, y + 6), im)
        d.text((x + w / 2, y + 80), name.split("/")[-1], font=ImageFont.load_default(12), fill=WHITE, anchor="mm")
    sheet.save(sys.argv[1])
