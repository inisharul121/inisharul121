#!/usr/bin/env python3
"""
Hand-drawn README art generator.

Every word on the profile is real handwriting (Caveat + Homemade Apple),
converted to vector outlines so it renders identically everywhere on GitHub.
Boxes, arrows, highlighter, tape and doodles are drawn with a little
deliberate wobble so nothing looks machine-perfect.

Edit the text in the section functions below, then run:

    pip install -r art/requirements.txt
    python art/build.py

Output goes to ./assets/*.svg
"""
import io
import math
import random
import urllib.request
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = Path(__file__).resolve().parent
OUT = ROOT.parent / "assets"
FONT_DIR = ROOT / "fonts"
FONT_URLS = {
    "Caveat.ttf": "https://github.com/google/fonts/raw/main/ofl/caveat/Caveat%5Bwght%5D.ttf",
    "HomemadeApple.ttf": "https://github.com/google/fonts/raw/main/apache/homemadeapple/HomemadeApple-Regular.ttf",
}

# ink & paper
INK = "#1f2a44"      # navy gel pen
RED = "#c92a2a"      # red pen
BLUE = "#1c63b8"     # blue pen
GREEN = "#2b8a3e"
PENCIL = "#6b6f7b"
HL = "#ffe066"       # yellow highlighter
HL_PINK = "#ffb3c7"
PAPER = "#fbf8f1"
NOTE = "#fff3a8"     # sticky note
CARD = "#fffdf8"


def f1(v):
    s = f"{v:.1f}"
    return s[:-2] if s.endswith(".0") else s


# ---------------------------------------------------------------- fonts
class Font:
    def __init__(self, name, wght=None):
        path = FONT_DIR / name
        if not path.exists():
            FONT_DIR.mkdir(parents=True, exist_ok=True)
            print(f"downloading {name} ...")
            urllib.request.urlretrieve(FONT_URLS[name], path)
        tt = TTFont(path)
        if "fvar" in tt and wght is not None:
            tt = instancer.instantiateVariableFont(tt, {"wght": wght})
        buf = io.BytesIO()
        tt.save(buf)
        data = buf.getvalue()
        self.tt = TTFont(io.BytesIO(data))
        self.gs = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()
        self.upm = self.tt["head"].unitsPerEm
        self.hb = hb.Font(hb.Face(data))

    def shape(self, s):
        buf = hb.Buffer()
        buf.add_str(s)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": True, "calt": True})
        return buf.glyph_infos, buf.glyph_positions

    def width(self, s, size):
        _, pos = self.shape(s)
        return sum(p.x_advance for p in pos) * size / self.upm

    def path(self, s, x, y, size, rng, wobble=1.0):
        infos, pos = self.shape(s)
        sc = size / self.upm
        pen = SVGPathPen(self.gs, ntos=lambda v: str(round(v * 2) / 2).removesuffix(".0"))
        cx = x
        for info, p in zip(infos, pos):
            name = self.order[info.codepoint]
            th = math.radians(rng.uniform(-1.6, 1.6) * wobble)
            dy = rng.uniform(-0.018, 0.018) * size * wobble
            gx = cx + p.x_offset * sc
            gy = y - p.y_offset * sc + dy
            t = (sc * math.cos(th), sc * math.sin(th), sc * math.sin(th), -sc * math.cos(th), gx, gy)
            self.gs[name].draw(TransformPen(pen, t))
            cx += p.x_advance * sc
        return pen.getCommands()


class Canvas:
    """Collects SVG elements for one image."""

    def __init__(self, w, h, seed, paper=True):
        self.w, self.h = w, h
        self.rng = random.Random(seed)
        self.defs = []
        self.els = []
        self.paper = paper

    # ---- text
    def text(self, s, x, y, size, font, color=INK, anchor="start", rotate=0, wobble=1.0, extra=""):
        w = font.width(s, size)
        if anchor == "middle":
            x -= w / 2
        elif anchor == "end":
            x -= w
        d = font.path(s, x, y, size, self.rng, wobble)
        tr = f' transform="rotate({f1(rotate)} {f1(x)} {f1(y)})"' if rotate else ""
        self.els.append(f'<path{tr} d="{d}" fill="{color}"{extra}/>')
        return x, w

    def wrap(self, s, size, font, maxw):
        words, lines, cur = s.split(), [], ""
        for wd in words:
            t = (cur + " " + wd).strip()
            if font.width(t, size) > maxw and cur:
                lines.append(cur)
                cur = wd
            else:
                cur = t
        if cur:
            lines.append(cur)
        return lines

    # ---- rough geometry
    def jit(self, a):
        return self.rng.uniform(-a, a)

    def smooth(self, pts):
        d = f"M{f1(pts[0][0])} {f1(pts[0][1])}"
        n = len(pts)
        for i in range(n - 1):
            p0 = pts[i - 1] if i > 0 else pts[i]
            p1, p2 = pts[i], pts[i + 1]
            p3 = pts[i + 2] if i + 2 < n else p2
            c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
            c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
            d += f" C{f1(c1[0])} {f1(c1[1])} {f1(c2[0])} {f1(c2[1])} {f1(p2[0])} {f1(p2[1])}"
        return d

    def stroke(self, d, color=INK, width=2.2, opacity=1.0, child=""):
        op = f' opacity="{opacity}"' if opacity < 1 else ""
        end = f">{child}</path>" if child else "/>"
        self.els.append(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{f1(width)}" '
            f'stroke-linecap="round" stroke-linejoin="round"{op}{end}'
        )

    def line_pts(self, x1, y1, x2, y2, rough=1.4, bow=0.012, over=4):
        L = math.hypot(x2 - x1, y2 - y1) or 1
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        nx, ny = -uy, ux
        o1, o2 = self.rng.uniform(0, over), self.rng.uniform(0, over)
        x1, y1 = x1 - ux * o1, y1 - uy * o1
        x2, y2 = x2 + ux * o2, y2 + uy * o2
        segs = max(2, int(L / 70) + 1)
        bend = self.rng.uniform(-1, 1) * L * bow
        pts = []
        for i in range(segs + 1):
            t = i / segs
            b = math.sin(math.pi * t) * bend
            j = self.jit(rough) if 0 < i < segs else self.jit(rough * 0.6)
            pts.append((x1 + (x2 - x1) * t + nx * (b + j), y1 + (y2 - y1) * t + ny * (b + j)))
        return pts

    def rline(self, x1, y1, x2, y2, color=INK, width=2.2, passes=1, **kw):
        for k in range(passes):
            self.stroke(self.smooth(self.line_pts(x1, y1, x2, y2, **kw)), color, width if k == 0 else width * 0.7,
                        1 if k == 0 else 0.55)

    def rrect(self, x, y, w, h, color=INK, width=2.2, passes=2, fill=None):
        if fill:
            pts = [(x + self.jit(2), y + self.jit(2)), (x + w + self.jit(2), y + self.jit(2)),
                   (x + w + self.jit(2), y + h + self.jit(2)), (x + self.jit(2), y + h + self.jit(2))]
            self.els.append(f'<path d="M{" L".join(f"{f1(a)} {f1(b)}" for a, b in pts)}Z" fill="{fill}"/>')
        for _ in range(passes):
            self.rline(x, y, x + w, y, color, width)
            self.rline(x + w, y, x + w, y + h, color, width)
            self.rline(x + w, y + h, x, y + h, color, width)
            self.rline(x, y + h, x, y, color, width)

    def rellipse(self, cx, cy, rx, ry, color=INK, width=2.2, over=0.45):
        a0 = self.rng.uniform(0, 2 * math.pi)
        n = 18
        pts = []
        for i in range(n + 1):
            a = a0 + (2 * math.pi + over) * i / n
            k = 1 + self.jit(0.05) + (0.04 * i / n)
            pts.append((cx + math.cos(a) * rx * k, cy + math.sin(a) * ry * k))
        self.stroke(self.smooth(pts), color, width)

    def arrow(self, pts, color=INK, width=2.2, head=13):
        pts = [(x + self.jit(1.2), y + self.jit(1.2)) for x, y in pts]
        self.stroke(self.smooth(pts), color, width)
        (ax, ay), (bx, by) = pts[-2], pts[-1]
        ang = math.atan2(by - ay, bx - ax)
        for s in (-1, 1):
            a = ang + math.pi + s * math.radians(28 + self.jit(5))
            hl = head + self.jit(2)
            self.stroke(self.smooth([(bx, by), (bx + math.cos(a) * hl * .55 + self.jit(.8), by + math.sin(a) * hl * .55 + self.jit(.8)),
                                     (bx + math.cos(a) * hl, by + math.sin(a) * hl)]), color, width)

    def highlight(self, x, y, w, h, color=HL, opacity=0.75):
        top = [(x + w * t + self.jit(2), y + self.jit(2.5)) for t in (0, .25, .5, .75, 1)]
        bot = [(x + w * t + self.jit(2), y + h + self.jit(2.5)) for t in (1, .75, .5, .25, 0)]
        pts = top + bot
        d = "M" + " L".join(f"{f1(a)} {f1(b)}" for a, b in pts) + "Z"
        self.els.append(f'<path d="{d}" fill="{color}" opacity="{opacity}" style="mix-blend-mode:multiply"/>')

    def squiggle(self, x1, x2, y, color=RED, width=2.2, amp=3.5, step=14):
        pts, x, k = [], x1, 0
        while x < x2:
            pts.append((x, y + (amp if k % 2 else -amp) + self.jit(1)))
            x += step + self.jit(2)
            k += 1
        pts.append((x2, y))
        self.stroke(self.smooth(pts), color, width)

    def tape(self, cx, cy, w=110, h=30, angle=0):
        pts = []
        for i in range(7):
            pts.append((-w / 2 + w * i / 6, -h / 2 + self.jit(1)))
        for i in range(5):
            pts.append((w / 2 + (3 if i % 2 else -2), -h / 2 + h * (i + .5) / 5))
        for i in range(7):
            pts.append((w / 2 - w * i / 6, h / 2 + self.jit(1)))
        for i in range(5):
            pts.append((-w / 2 + (-3 if i % 2 else 2), h / 2 - h * (i + .5) / 5))
        d = "M" + " L".join(f"{f1(a)} {f1(b)}" for a, b in pts) + "Z"
        self.els.append(f'<path transform="translate({f1(cx)} {f1(cy)}) rotate({angle})" d="{d}" '
                        f'fill="#e8dcc0" opacity=".82" stroke="#d3c49f" stroke-width=".8"/>')

    def star(self, cx, cy, r, color=RED, width=2):
        pts = []
        for i in range(6):
            a = -math.pi / 2 + i * 4 * math.pi / 5
            pts.append((cx + math.cos(a) * r + self.jit(1.2), cy + math.sin(a) * r + self.jit(1.2)))
        self.stroke("M" + " L".join(f"{f1(a)} {f1(b)}" for a, b in pts), color, width)

    def heart(self, cx, cy, s, color=RED, width=2.4):
        pts = []
        for i in range(30):
            t = 2 * math.pi * i / 29 + 0.2
            x = 16 * math.sin(t) ** 3
            y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + x * s / 16 + self.jit(.6), cy + y * s / 16 + self.jit(.6)))
        self.stroke(self.smooth(pts), color, width)

    def check(self, x, y, s, color=GREEN, width=2.8):
        self.stroke(self.smooth([(x, y + s * .45), (x + s * .3, y + s * .75), (x + s * .45, y + s * .9),
                                 (x + s * .7, y + s * .35), (x + s * 1.05, y - s * .15)]), color, width)

    def group(self, inner_fn, transform):
        start = len(self.els)
        inner_fn()
        inner = self.els[start:]
        del self.els[start:]
        self.els.append(f'<g transform="{transform}">' + "".join(inner) + "</g>")

    # ---- output
    def save(self, name):
        w, h = self.w, self.h
        bg = ""
        if self.paper:
            bg = (
                f'<defs><pattern id="dots" width="26" height="26" patternUnits="userSpaceOnUse">'
                f'<circle cx="13" cy="13" r="1.1" fill="#d8d0bf"/></pattern>'
                f'<filter id="grain" x="0" y="0" width="100%" height="100%">'
                f'<feTurbulence type="fractalNoise" baseFrequency=".85" numOctaves="2" seed="7" stitchTiles="stitch"/>'
                f'<feColorMatrix values="0 0 0 0 .35  0 0 0 0 .28  0 0 0 0 .18  .16 0 0 0 0"/></filter>'
                f'<filter id="shadow" x="-5%" y="-5%" width="110%" height="120%">'
                f'<feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#3b2f1a" flood-opacity=".18"/></filter>'
                f'<clipPath id="sheet"><path d="{self.sheet_path()}"/></clipPath>'
                + "".join(self.defs) + "</defs>"
                f'<path d="{self.sheet_path()}" fill="{PAPER}" filter="url(#shadow)"/>'
                f'<g clip-path="url(#sheet)"><rect width="{w}" height="{h}" fill="url(#dots)"/>'
                f'<rect width="{w}" height="{h}" filter="url(#grain)"/></g>'
            )
        elif self.defs:
            bg = "<defs>" + "".join(self.defs) + "</defs>"
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
               + bg + "".join(self.els) + "</svg>\n")
        OUT.mkdir(exist_ok=True)
        (OUT / name).write_text(svg)
        print(f"wrote assets/{name}  ({len(svg) // 1024} KB)")

    def sheet_path(self):
        if hasattr(self, "_sheet"):
            return self._sheet
        r = random.Random(self.w * 7 + self.h)
        w, h, m = self.w, self.h, 8
        top = [(m + (w - 2 * m) * t, m + r.uniform(-1.2, 1.2)) for t in [i / 12 for i in range(13)]]
        right = [(w - m + r.uniform(-1.2, 1.2), m + (h - 2 * m - 6) * t) for t in [i / 6 for i in range(1, 7)]]
        bot = [(w - m - (w - 2 * m) * t, h - m - 6 + r.uniform(-1.2, 1.2)) for t in [i / 12 for i in range(1, 13)]]
        left = [(m + r.uniform(-1.2, 1.2), h - m - 6 - (h - 2 * m - 6) * t) for t in [i / 6 for i in range(1, 6)]]
        pts = top + right + bot + left
        self._sheet = "M" + " L".join(f"{f1(a)} {f1(b)}" for a, b in pts) + "Z"
        return self._sheet


# ---------------------------------------------------------------- sections
HAND = HAND_B = SIG = None


def header():
    c = Canvas(1000, 470, seed=11)
    c.tape(150, 16, 120, 32, -7)
    c.tape(860, 18, 110, 30, 5)

    c.text("hello there,", 72, 98, 46, HAND, RED, rotate=-3)

    size = 80
    first = "I'm Nisharul Islam "
    x0 = 66
    wa = HAND_B.width(first, size)
    wn = HAND_B.width("Nahid", size)
    c.highlight(x0 + wa - 8, 142, wn + 22, 42)
    c.text(first + "Nahid", x0, 182, size, HAND_B, INK)

    c.text("I build backends: APIs, databases & the quiet stuff", 72, 256, 40, HAND, INK)
    c.text("that keeps apps alive at 3 AM.", 72, 302, 40, HAND, INK)
    c.squiggle(330, 418, 314, RED, 2.2, 3, 11)

    c.arrow([(96, 330), (104, 366), (130, 386)], PENCIL, 2)
    c.text("backend developer @ Tecognize Solutions · Dhaka, Bangladesh", 146, 398, 31, HAND, PENCIL)
    c.text("nisharulislam.xyz", 146, 440, 31, HAND_B, BLUE)
    c.rline(146, 448, 146 + HAND_B.width("nisharulislam.xyz", 31), 448, BLUE, 1.8, over=2)

    # doodle: coffee mug + steam
    mx, my = 820, 232
    c.rline(mx, my, mx + 8, my + 120, INK, 2.4, over=2)
    c.rline(mx + 8, my + 120, mx + 100, my + 120, INK, 2.4, over=2)
    c.rline(mx + 100, my + 120, mx + 108, my, INK, 2.4, over=2)
    c.rellipse(mx + 54, my, 54, 10, INK, 2.2, over=.2)
    c.stroke(c.smooth([(mx + 104, my + 26), (mx + 136, my + 30), (mx + 140, my + 60), (mx + 128, my + 86), (mx + 100, my + 92)]), INK, 2.4)
    c.text("{ }", mx + 54, my + 80, 44, HAND_B, BLUE, anchor="middle")
    for i, sx in enumerate((mx + 30, mx + 56, mx + 82)):
        pts = [(sx + math.sin(k * 1.4 + i) * 6, my - 18 - k * 14) for k in range(5)]
        c.stroke(c.smooth(pts), PENCIL, 2, 0.8,
                 f'<animateTransform attributeName="transform" type="translate" values="0 0;0 -6;0 0" '
                 f'dur="{2.6 + i * .5}s" repeatCount="indefinite"/>')
    c.text("fuel", mx + 120, my + 160, 28, HAND, PENCIL, rotate=-8)
    c.arrow([(mx + 118, my + 150), (mx + 100, my + 136), (mx + 86, my + 128)], PENCIL, 1.8, 10)
    c.save("header.svg")


def now():
    c = Canvas(1000, 560, seed=23)

    def note():
        c.els.append(f'<path d="M8 16 L452 8 L458 478 Q300 492 14 484 Z" fill="#000" opacity=".08" transform="translate(4 6)"/>')
        c.els.append(f'<path d="M8 16 L452 8 L458 478 Q300 492 14 484 Z" fill="{NOTE}"/>')
        c.tape(232, 10, 120, 30, 2)
        c.text("right now", 40, 82, 52, HAND_B, INK)
        c.squiggle(40, 40 + HAND_B.width("right now", 52), 96, RED, 2.4)
        items = [
            (True, "rebuild my GitHub profile (you're looking at it)"),
            (False, "building REST APIs with Django & FastAPI"),
            (False, "getting better at system design & caching"),
            (False, "playing with async Python & event-driven stuff"),
        ]
        y = 148
        for done, txt in items:
            c.rrect(40, y - 22, 22, 22, INK, 2, passes=1)
            if done:
                c.check(42, y - 20, 22)
            lines = c.wrap(txt, 31, HAND, 360)
            for k, ln in enumerate(lines):
                c.text(ln, 78, y + k * 32, 31, HAND, INK)
            if done:
                for k, ln in enumerate(lines):
                    c.rline(76, y - 9 + k * 32, 78 + HAND.width(ln, 31), y - 11 + k * 32, INK, 1.6, over=3)
            y += 32 * len(lines) + 22

    c.group(note, "translate(40 40) rotate(-2.2 230 210)")

    bx = 560
    c.text("things I believe", bx, 96, 50, HAND_B, INK, rotate=1)
    beliefs = [
        ("simple beats clever.", "future-me has to read this code too"),
        ("measure first, then optimize.", "profilers > gut feelings"),
        ("boring tech, bold products.", "save the creativity for the users"),
    ]
    y = 196
    for i, (a, b) in enumerate(beliefs, 1):
        c.text(str(i), bx + 14, y, 34, HAND_B, RED, anchor="middle")
        c.rellipse(bx + 14, y - 11, 19, 21, RED, 1.9)
        c.text(a, bx + 46, y, 34, HAND_B, INK)
        c.text(b, bx + 50, y + 34, 27, HAND, PENCIL)
        y += 100
    c.star(950, 60, 14, RED)
    c.save("now.svg")


def process():
    c = Canvas(1000, 400, seed=37)
    c.text("how I build stuff", 50, 74, 50, HAND_B, INK)
    c.text("(on repeat)", 52 + HAND_B.width("how I build stuff", 50) + 10, 76, 30, HAND, PENCIL, rotate=-6)
    steps = [("idea", "why? for who?"), ("model", "schema & domain"), ("API", "Django · FastAPI"),
             ("data", "Postgres · Redis"), ("ship", "Docker · AWS")]
    xs = [112, 304, 496, 688, 880]
    y, w, h = 140, 160, 110
    for i, ((t, sub), cx) in enumerate(zip(steps, xs)):
        fill = None
        if i == 0:
            fill = "#fff1a6"
        if i == 4:
            fill = "#d3f9d8"
        c.rrect(cx - w / 2, y, w, h, INK, 2.2, passes=2, fill=fill)
        c.text(t, cx, y + 54, 46, HAND_B, INK, anchor="middle")
        c.text(sub, cx, y + 88, 23, HAND, PENCIL, anchor="middle")
        if i < 4:
            x1, x2 = cx + w / 2 + 6, xs[i + 1] - w / 2 - 6
            c.arrow([(x1, y + 52), ((x1 + x2) / 2, y + 47 + c.jit(4)), (x2, y + 54)], INK, 2.2, 11)
    c.arrow([(883, 262), (870, 330), (499, 350), (140, 330), (115, 268)], RED, 2.2, 14)
    c.text("measure, learn, repeat", 499, 382, 32, HAND_B, RED, anchor="middle")
    c.save("process.svg")


def stack():
    c = Canvas(1000, 380, seed=41)
    c.text("my toolbox", 50, 74, 50, HAND_B, INK)
    c.text("(what I reach for first)", 52 + HAND_B.width("my toolbox", 50) + 12, 74, 30, HAND, PENCIL)
    rows = [
        ("talks to clients", ["Python", "Django", "DRF", "FastAPI", "Node", "React"], {"Django"}),
        ("remembers things", ["PostgreSQL", "MySQL", "MongoDB", "Redis"], {"PostgreSQL"}),
        ("ships it", ["Docker", "AWS", "Nginx", "Linux", "Git"], {"Docker"}),
    ]
    y = 156
    fav_pos = None
    for label, items, favs in rows:
        _, lw = c.text(label, 60, y, 32, HAND, RED, rotate=-2)
        c.arrow([(60 + lw + 12, y - 10), (60 + lw + 30, y - 13), (60 + lw + 48, y - 10)], RED, 1.8, 9)
        x = 340
        for it in items:
            _, wd = c.text(it, x, y, 35, HAND_B, INK)
            if it in favs:
                c.rellipse(x + wd / 2, y - 12, wd / 2 + 14, 25, BLUE, 2)
                fav_pos = fav_pos or (x + wd / 2, y + 16)
            x += wd + 26
        y += 82
    c.star(720, 64, 11, BLUE, 1.8)
    c.text("circled = daily drivers", 738, 74, 28, HAND, BLUE)
    c.save("stack.svg")


def projects():
    c = Canvas(1000, 400, seed=53, paper=False)

    def card(title, desc, tags, accent):
        c.els.append('<rect x="4" y="8" width="440" height="300" rx="4" fill="#000" opacity=".1"/>')
        c.els.append(f'<rect x="0" y="0" width="440" height="300" rx="4" fill="{CARD}"/>')
        for ly in range(96, 300, 34):
            c.els.append(f'<line x1="0" y1="{ly}" x2="440" y2="{ly}" stroke="#cfe0f3" stroke-width="1"/>')
        c.els.append('<line x1="0" y1="72" x2="440" y2="72" stroke="#f0a3a3" stroke-width="1.6"/>')
        c.text(title, 26, 54, 44, HAND_B, INK)
        y = 125
        for ln in c.wrap(desc, 31, HAND, 390):
            c.text(ln, 26, y, 31, HAND, INK)
            y += 34
        c.text(tags, 26, 260, 30, HAND_B, accent)
        c.tape(220, 0, 120, 30, -3)

    c.group(lambda: card("auth system", "Secure, token-based auth for Django: JWT rotation, permissions & locked-down endpoints.",
                         "#django  #drf  #jwt", BLUE), "translate(40 50) rotate(-2 220 150)")
    c.group(lambda: card("e-commerce API", "A complete shop backend: catalog, cart, orders & payments, with Redis caching for speed.",
                         "#python  #postgres  #redis", GREEN), "translate(516 46) rotate(1.8 220 150)")
    c.save("projects.svg")


def button(name, label, color, w):
    c = Canvas(w, 76, seed=sum(map(ord, name)), paper=False)
    c.rrect(8, 10, w - 16, 54, color, 2.2, passes=2, fill="#fffdf8")
    c.text(label, w / 2, 48, 32, HAND_B, color, anchor="middle")
    c.save(f"btn-{name}.svg")


def snake_label():
    c = Canvas(1000, 130, seed=79)
    c.tape(500, 12, 110, 28, -2)
    c.text("my commit trail", 60, 70, 50, HAND_B, INK)
    x = 60 + HAND_B.width("my commit trail", 50) + 18
    c.text("(a hungry snake eats my green squares)", x, 72, 30, HAND, PENCIL, rotate=-3)
    c.squiggle(60, 60 + HAND_B.width("my commit trail", 50), 86, RED, 2.2)
    c.arrow([(862, 50), (895, 70), (906, 104)], RED, 2.2, 12)
    c.save("snake-label.svg")


def footer():
    c = Canvas(1000, 270, seed=67)
    c.text("thanks for stopping by!", 500, 90, 50, HAND_B, INK, anchor="middle")
    c.heart(500 + HAND_B.width("thanks for stopping by!", 50) / 2 + 34, 72, 16)
    sw = SIG.width("Nahid", 54)
    c.text("Nahid", 500, 180, 54, SIG, BLUE, anchor="middle", wobble=0.3)
    c.squiggle(500 - sw / 2, 500 + sw / 2, 200, BLUE, 1.6, 2, 18)
    c.text("p.s. every line on this page was drawn with code & coffee", 500, 238, 28, HAND, PENCIL, anchor="middle")
    c.save("footer.svg")


def main():
    global HAND, HAND_B, SIG
    HAND = Font("Caveat.ttf", 500)
    HAND_B = Font("Caveat.ttf", 700)
    SIG = Font("HomemadeApple.ttf")
    header()
    now()
    process()
    stack()
    projects()
    snake_label()
    button("website", "my website", BLUE, 200)
    button("email", "email me", RED, 180)
    button("linkedin", "linkedin", INK, 170)
    button("x", "twitter / x", INK, 190)
    footer()


if __name__ == "__main__":
    main()
