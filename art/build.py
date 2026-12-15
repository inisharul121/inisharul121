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

    def __init__(self, w, h, seed, paper=True, top_pad=20):
        self.w, self.h = w, h
        self.rng = random.Random(seed)
        self.defs = []
        self.els = []
        self.paper = paper
        self.top_pad = top_pad if paper else 0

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

    def rrect(self, x, y, w, h, color=INK, width=2.2, passes=2, fill=None, shadow=False):
        if shadow:
            spts = [(x + 3 + self.jit(1.5), y + 5 + self.jit(1.5)), (x + w + 3 + self.jit(1.5), y + 5 + self.jit(1.5)),
                    (x + w + 3 + self.jit(1.5), y + h + 5 + self.jit(1.5)), (x + 3 + self.jit(1.5), y + h + 5 + self.jit(1.5))]
            self.els.append(f'<path d="M{" L".join(f"{f1(a)} {f1(b)}" for a, b in spts)}Z" fill="#000" opacity=".06"/>')
        if fill:
            pts = [(x + self.jit(2), y + self.jit(2)), (x + w + self.jit(2), y + self.jit(2)),
                   (x + w + self.jit(2), y + h + self.jit(2)), (x + self.jit(2), y + h + self.jit(2))]
            self.els.append(f'<path d="M{" L".join(f"{f1(a)} {f1(b)}" for a, b in pts)}Z" fill="{fill}"/>')
        for _ in range(passes):
            self.rline(x, y, x + w, y, color, width)
            self.rline(x + w, y, x + w, y + h, color, width)
            self.rline(x + w, y + h, x, y + h, color, width)
            self.rline(x, y + h, x, y, color, width)

    def rellipse(self, cx, cy, rx, ry, color=INK, width=2.2, over=0.45, opacity=1.0, fill=None, fill_opacity=1.0):
        a0 = self.rng.uniform(0, 2 * math.pi)
        n = 18
        pts = []
        for i in range(n + 1):
            a = a0 + (2 * math.pi + over) * i / n
            k = 1 + self.jit(0.05) + (0.04 * i / n)
            pts.append((cx + math.cos(a) * rx * k, cy + math.sin(a) * ry * k))
        d = self.smooth(pts)
        if fill:
            fop = f' fill-opacity="{fill_opacity}"' if fill_opacity < 1 else ""
            self.els.append(f'<path d="{d}Z" fill="{fill}"{fop}/>')
        if color:
            self.stroke(d, color, width, opacity)

    def coffee_ring(self, cx, cy, r, color="#8c6239", opacity=0.07):
        for dx, dy, w, dr in ((0, 0, 2.8, 0), (1.8, -1.2, 1.5, 2.2), (-1.4, 1.5, 1.2, -1.6)):
            self.rellipse(cx + dx, cy + dy, r + dr, (r + dr) * 0.94, color, w, over=0.35, opacity=opacity)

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

    def tape(self, cx, cy, w=110, h=28, angle=0):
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
                        f'fill="#e8dcc0" opacity=".84" stroke="#d3c49f" stroke-width=".8"/>')

    def star(self, cx, cy, r, color=RED, width=2):
        pts = []
        for i in range(6):
            a = -math.pi / 2 + i * 4 * math.pi / 5
            pts.append((cx + math.cos(a) * r + self.jit(1.2), cy + math.sin(a) * r + self.jit(1.2)))
        self.stroke("M" + " L".join(f"{f1(a)} {f1(b)}" for a, b in pts), color, width)

    def heart(self, cx, cy, s, color=RED, width=2.4, fill=None, fill_opacity=0.65):
        pts = []
        for i in range(30):
            t = 2 * math.pi * i / 29 + 0.2
            x = 16 * math.sin(t) ** 3
            y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + x * s / 16 + self.jit(.6), cy + y * s / 16 + self.jit(.6)))
        d = self.smooth(pts)
        if fill:
            self.els.append(f'<path d="{d}Z" fill="{fill}" opacity="{fill_opacity}"/>')
        self.stroke(d, color, width)

    def check(self, x, y, s, color=GREEN, width=2.8):
        self.stroke(self.smooth([(x, y + s * .42), (x + s * .32, y + s * .72), (x + s * .46, y + s * .84),
                                 (x + s * .75, y + s * .25), (x + s * 1.15, y - s * .2)]), color, width)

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
                f'<path d="{self.sheet_path()}" fill="{PAPER}" stroke="#dfd5c0" stroke-width="1" filter="url(#shadow)"/>'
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
        w, h, mx, yt, yb = self.w, self.h, 10, self.top_pad, self.h - 12
        top = [(mx + (w - 2 * mx) * t, yt + r.uniform(-1.2, 1.2)) for t in [i / 12 for i in range(13)]]
        right = [(w - mx + r.uniform(-1.2, 1.2), yt + (yb - yt) * t) for t in [i / 6 for i in range(1, 7)]]
        bot = [(w - mx - (w - 2 * mx) * t, yb + r.uniform(-1.2, 1.2)) for t in [i / 12 for i in range(1, 13)]]
        left = [(mx + r.uniform(-1.2, 1.2), yb - (yb - yt) * t) for t in [i / 6 for i in range(1, 6)]]
        pts = top + right + bot + left
        self._sheet = "M" + " L".join(f"{f1(a)} {f1(b)}" for a, b in pts) + "Z"
        return self._sheet


# ---------------------------------------------------------------- sections
HAND = HAND_B = SIG = None


def header():
    c = Canvas(1000, 490, seed=11, top_pad=20)
    c.tape(150, 22, 120, 28, -6)
    c.tape(850, 22, 112, 28, 5)

    c.text("hello there,", 72, 110, 46, HAND, RED, rotate=-3)

    size = 80
    first = "I'm Nisharul Islam "
    x0 = 66
    wa = HAND_B.width(first, size)
    wn = HAND_B.width("Nahid", size)
    c.highlight(x0 + wa - 8, 154, wn + 22, 42)
    c.text(first + "Nahid", x0, 194, size, HAND_B, INK)

    c.text("I build backends: APIs, databases & the quiet stuff", 72, 268, 40, HAND, INK)
    c.text("that keeps apps alive at 3 AM.", 72, 314, 40, HAND, INK)
    pre_w = HAND.width("that keeps apps ", 40)
    target_w = HAND.width("alive at 3 AM.", 40)
    c.squiggle(72 + pre_w, 72 + pre_w + target_w, 326, RED, 2.2, 3, 11)

    c.arrow([(96, 342), (104, 378), (130, 398)], PENCIL, 2)
    c.text("backend developer @ Tecognize Solutions · Dhaka, Bangladesh", 146, 410, 31, HAND, PENCIL)
    c.text("nisharulislam.xyz", 146, 452, 31, HAND_B, BLUE)
    c.rline(146, 460, 146 + HAND_B.width("nisharulislam.xyz", 31), 460, BLUE, 1.8, over=2)

    # doodle: coffee mug + steam + faint coffee ring
    c.coffee_ring(765, 398, 34)
    mx, my = 815, 242
    c.els.append(f'<ellipse cx="{mx + 54}" cy="{my + 124}" rx="52" ry="9" fill="#e2dac8"/>')
    c.els.append(f'<path d="M{mx} {my} L{mx + 8} {my + 120} Q{mx + 54} {my + 126} {mx + 100} {my + 120} L{mx + 108} {my} Z" fill="#fffdf8"/>')
    c.rline(mx, my, mx + 8, my + 120, INK, 2.4, over=2)
    c.rline(mx + 8, my + 120, mx + 100, my + 120, INK, 2.4, over=2)
    c.rline(mx + 100, my + 120, mx + 108, my, INK, 2.4, over=2)
    c.rellipse(mx + 54, my + 2, 48, 8, color=None, fill="#7c5338", fill_opacity=0.75)
    c.rellipse(mx + 54, my, 54, 10, INK, 2.2, over=.2)
    c.stroke(c.smooth([(mx + 104, my + 26), (mx + 136, my + 30), (mx + 140, my + 60), (mx + 128, my + 86), (mx + 100, my + 92)]), INK, 2.4)
    c.stroke(c.smooth([(mx + 105, my + 34), (mx + 128, my + 38), (mx + 131, my + 58), (mx + 122, my + 78), (mx + 101, my + 84)]), INK, 1.4, opacity=0.7)
    c.text("{ }", mx + 54, my + 80, 44, HAND_B, BLUE, anchor="middle")
    for i, sx in enumerate((mx + 30, mx + 56, mx + 82)):
        pts = [(sx + math.sin(k * 1.4 + i) * 6, my - 18 - k * 14) for k in range(5)]
        c.stroke(c.smooth(pts), PENCIL, 2, 0.8,
                 f'<animateTransform attributeName="transform" type="translate" values="0 0;0 -6;0 0" '
                 f'dur="{2.6 + i * .5}s" repeatCount="indefinite"/>')
    c.text("fuel", mx + 96, my + 162, 28, HAND, PENCIL, rotate=-8)
    c.arrow([(mx + 94, my + 152), (mx + 82, my + 138), (mx + 70, my + 130)], PENCIL, 1.8, 10)
    c.save("header.svg")


def now():
    c = Canvas(1000, 565, seed=23, top_pad=20)

    def note():
        c.els.append(f'<path d="M8 16 L452 8 L458 478 Q300 492 14 484 Z" fill="#000" opacity=".08" transform="translate(4 6)"/>')
        c.els.append(f'<path d="M8 16 L452 8 L458 478 Q300 492 14 484 Z" fill="{NOTE}"/>')
        c.tape(232, 10, 120, 28, 2)
        c.text("right now", 40, 82, 52, HAND_B, INK)
        c.squiggle(40, 40 + HAND_B.width("right now", 52), 96, RED, 2.4)
        items = [
            (True, "rebuild my GitHub profile", "(you're looking at it!)"),
            (False, "building REST APIs with Django & FastAPI", None),
            (False, "getting better at system design & caching", None),
            (False, "playing with async Python & event-driven stuff", None),
        ]
        y = 148
        for done, txt, note_after in items:
            c.rrect(40, y - 22, 22, 22, INK, 2, passes=1)
            if done:
                c.check(44, y - 18, 20)
            lines = c.wrap(txt, 31, HAND, 360)
            for k, ln in enumerate(lines):
                c.text(ln, 78, y + k * 32, 31, HAND, INK)
            if done:
                for k, ln in enumerate(lines):
                    c.rline(76, y - 9 + k * 32, 78 + HAND.width(ln, 31), y - 11 + k * 32, INK, 1.6, over=3)
            if note_after:
                c.text(note_after, 78, y + len(lines) * 32, 30, HAND_B, RED, rotate=-1)
                y += 32 * (len(lines) + 1) + 20
            else:
                y += 32 * len(lines) + 22

    c.group(note, "translate(42 52) rotate(-2 230 230)")

    bx = 555
    pre_hl = HAND_B.width("things I ", 50)
    hl_w = HAND_B.width("believe", 50)
    c.highlight(bx + pre_hl - 4, 72, hl_w + 12, 34, color=HL, opacity=0.65)
    c.text("things I believe", bx, 108, 50, HAND_B, INK, rotate=1)
    beliefs = [
        ("simple beats clever.", "future-me has to read this code too"),
        ("measure first, then optimize.", "profilers > gut feelings"),
        ("boring tech, bold products.", "save the creativity for the users"),
    ]
    y = 188
    for i, (a, b) in enumerate(beliefs, 1):
        c.rellipse(bx + 16, y - 10, 19, 20, RED, 1.9)
        c.text(str(i), bx + 16, y + 1, 33, HAND_B, RED, anchor="middle")
        c.text(a, bx + 48, y, 34, HAND_B, INK)
        c.text(b, bx + 52, y + 34, 27, HAND, PENCIL)
        y += 96

    # balance bottom-right space with paper airplane & note
    c.arrow([(568, 474), (590, 488), (618, 492)], BLUE, 1.8, 10)
    c.text("open to interesting backend", 628, 494, 26, HAND, BLUE, rotate=-1.5)
    c.text("problems & OSS!", 628, 522, 26, HAND, BLUE, rotate=-1.5)
    px, py = 918, 486
    c.stroke(c.smooth([(px, py), (px + 48, py - 14), (px + 18, py + 12), (px, py)]), INK, 1.8)
    c.stroke(c.smooth([(px + 18, py + 12), (px + 48, py - 14), (px + 34, py + 22), (px + 18, py + 12)]), INK, 1.8)
    c.stroke(c.smooth([(px + 18, py + 12), (px + 20, py + 24), (px + 28, py + 18)]), INK, 1.6)
    c.els.append(
        '<path d="M876 516 Q896 512 911 495" fill="none" stroke="#6b6f7b" stroke-width="1.6" stroke-dasharray="4 5" stroke-linecap="round"/>'
    )
    c.star(950, 68, 14, RED)
    c.save("now.svg")


def process():
    c = Canvas(1000, 430, seed=37, top_pad=20)
    c.tape(130, 22, 108, 28, -5)
    c.text("how I build stuff", 50, 88, 50, HAND_B, INK)
    c.text("(on repeat)", 52 + HAND_B.width("how I build stuff", 50) + 12, 90, 30, HAND, PENCIL, rotate=-6)
    steps = [
        ("idea", "why? for who?", "#fff3b0"),
        ("model", "schema & domain", "#e7f5ff"),
        ("API", "Django · FastAPI", "#f3f0ff"),
        ("data", "Postgres · Redis", "#fff0f6"),
        ("ship", "Docker · AWS", "#d3f9d8"),
    ]
    xs = [110, 305, 500, 695, 890]
    y, w, h = 148, 146, 114
    for i, ((t, sub, fill), cx) in enumerate(zip(steps, xs)):
        c.rrect(cx - w / 2, y, w, h, INK, 2.2, passes=2, fill=fill, shadow=True)
        c.text(t, cx, y + 54, 46, HAND_B, INK, anchor="middle")
        c.text(sub, cx, y + 88, 21, HAND, PENCIL, anchor="middle")
        if i < 4:
            x1, x2 = cx + w / 2 + 6, xs[i + 1] - w / 2 - 6
            c.arrow([(x1, y + 54), ((x1 + x2) / 2, y + 50 + c.jit(3)), (x2, y + 55)], INK, 2.2, 11)
    c.arrow([(890, 280), (870, 345), (500, 362), (130, 345), (110, 282)], RED, 2.2, 14)
    c.text("measure, learn, repeat", 500, 398, 32, HAND_B, RED, anchor="middle")
    c.save("process.svg")


def stack():
    c = Canvas(1000, 425, seed=41, top_pad=20)
    c.text("my toolbox", 50, 88, 50, HAND_B, INK)
    c.text("(what I reach for first)", 52 + HAND_B.width("my toolbox", 50) + 12, 88, 30, HAND, PENCIL)
    c.rellipse(705, 76, 16, 10, BLUE, 2)
    c.text("= daily drivers", 730, 86, 28, HAND, BLUE)

    rows = [
        ("talks to clients", ["Python", "Django", "DRF", "FastAPI", "Node", "React"], {"Django"}),
        ("remembers things", ["PostgreSQL", "MySQL", "MongoDB", "Redis"], {"PostgreSQL"}),
        ("ships it", ["Docker", "AWS", "Nginx", "Linux", "Git"], {"Docker"}),
    ]
    y = 174
    for label, items, favs in rows:
        c.text(label, 250, y, 32, HAND, RED, anchor="end", rotate=-1.5)
        c.arrow([(264, y - 10), (290, y - 13), (316, y - 10)], RED, 1.8, 9)
        x = 338
        for it in items:
            if it in favs:
                x += 10
            _, wd = c.text(it, x, y, 35, HAND_B, INK)
            if it in favs:
                c.rellipse(x + wd / 2, y - 11, wd / 2 + 14, 24, BLUE, 2)
                x += wd + 40
            else:
                x += wd + 26
        y += 92
    c.save("stack.svg")


def projects():
    c = Canvas(1000, 510, seed=53, paper=True, top_pad=20)
    c.text("things I've built", 52, 88, 50, HAND_B, INK)
    c.squiggle(52, 52 + HAND_B.width("things I've built", 50), 102, RED, 2.2)
    c.text("(ask me about the architecture)", 52 + HAND_B.width("things I've built", 50) + 18, 90, 29, HAND, PENCIL, rotate=-2)

    def doodle_lock(x, y):
        c.rrect(x, y + 12, 24, 18, BLUE, 1.8, passes=1, fill="#e7f5ff")
        c.stroke(c.smooth([(x + 5, y + 12), (x + 5, y + 2), (x + 12, y - 2), (x + 19, y + 2), (x + 19, y + 12)]), BLUE, 1.8)
        c.rellipse(x + 12, y + 21, 2.2, 2.2, BLUE, 1.8)

    def doodle_bag(x, y):
        c.rrect(x, y + 8, 24, 22, GREEN, 1.8, passes=1, fill="#ebfbee")
        c.stroke(c.smooth([(x + 6, y + 8), (x + 7, y), (x + 17, y), (x + 18, y + 8)]), GREEN, 1.8)

    def card(title, desc, tags, accent, hl_color, doodle_fn):
        c.els.append('<rect x="4" y="7" width="430" height="300" rx="4" fill="#3b2f1a" opacity=".14"/>')
        c.els.append(f'<rect x="0" y="0" width="430" height="300" rx="4" fill="{CARD}" stroke="#e4dcc9" stroke-width="1"/>')
        for ly in range(96, 300, 34):
            c.els.append(f'<line x1="0" y1="{ly}" x2="430" y2="{ly}" stroke="#cfe0f3" stroke-width="1"/>')
        c.els.append('<line x1="0" y1="72" x2="430" y2="72" stroke="#f0a3a3" stroke-width="1.6"/>')
        tw = HAND_B.width(title, 44)
        c.highlight(24, 24, tw + 12, 34, color=hl_color, opacity=0.6)
        c.text(title, 26, 54, 44, HAND_B, INK)
        doodle_fn(376, 22)
        y = 125
        for ln in c.wrap(desc, 31, HAND, 380):
            c.text(ln, 26, y, 31, HAND, INK)
            y += 34
        c.text(tags, 26, 260, 30, HAND_B, accent)
        c.tape(215, 0, 116, 28, -3)

    c.group(lambda: card("auth system", "Secure, token-based auth for Django: JWT rotation, permissions & locked-down endpoints.",
                         "#django  #drf  #jwt", BLUE, "#e7f5ff", doodle_lock), "translate(48 156) rotate(-1.8 215 150)")
    c.group(lambda: card("e-commerce API", "A complete shop backend: catalog, cart, orders & payments, with Redis caching for speed.",
                         "#python  #postgres  #redis", GREEN, "#d3f9d8", doodle_bag), "translate(522 152) rotate(1.6 215 150)")
    c.save("projects.svg")


def button(name, label, color, w, tilt, hl_color, icon_kind):
    c = Canvas(w, 84, seed=sum(map(ord, name)), paper=False)

    def inner():
        c.els.append(f'<rect x="12" y="16" width="{w - 22}" height="56" rx="4" fill="#000" opacity=".12"/>')
        c.rrect(10, 12, w - 20, 58, color, 2.2, passes=2, fill="#fbf8f1")
        lw = HAND_B.width(label, 31)
        ix = 28
        tx = ix + 34
        c.highlight(tx - 4, 28, lw + 10, 26, color=hl_color, opacity=0.6)
        # tiny hand-drawn icon doodle
        iy = 41
        if icon_kind == "globe":
            c.rellipse(ix + 10, iy, 10, 10, color, 1.8)
            c.rellipse(ix + 10, iy, 4.5, 10, color, 1.3, over=0.2)
            c.rline(ix, iy, ix + 20, iy, color, 1.3, over=0)
        elif icon_kind == "mail":
            c.rrect(ix, iy - 7, 21, 14, color, 1.8, passes=1)
            c.stroke(c.smooth([(ix + 1, iy - 6), (ix + 10.5, iy + 2), (ix + 20, iy - 6)]), color, 1.7)
        elif icon_kind == "in":
            c.rellipse(ix + 10, iy, 11, 11, color, 1.8)
            c.text("in", ix + 10, iy + 7, 20, HAND_B, color, anchor="middle")
        elif icon_kind == "x":
            c.rline(ix + 2, iy - 8, ix + 18, iy + 8, color, 2.4, over=1)
            c.rline(ix + 18, iy - 8, ix + 2, iy + 8, color, 2.4, over=1)
        c.text(label, tx, 50, 31, HAND_B, color)

    c.group(inner, f"rotate({tilt} {w / 2} 42)")
    c.save(f"btn-{name}.svg")


def snake_label():
    c = Canvas(1000, 148, seed=79, top_pad=20)
    c.tape(500, 22, 110, 28, -2)
    c.text("my commit trail", 60, 92, 50, HAND_B, INK)
    w = HAND_B.width("my commit trail", 50)
    c.text("(a hungry snake eats my green squares)", 60 + w + 18, 94, 30, HAND, PENCIL, rotate=-3)
    c.squiggle(60, 60 + w, 108, RED, 2.2)

    # cute small coiled green snake doodle + forked tongue
    sx, sy = 800, 86
    c.stroke(c.smooth([(sx - 24, sy + 14), (sx - 10, sy + 18), (sx + 6, sy + 10), (sx - 6, sy + 2),
                       (sx + 10, sy - 6), (sx + 26, sy + 2), (sx + 34, sy - 4)]), GREEN, 4.2)
    c.rellipse(sx + 36, sy - 5, 7, 5.5, GREEN, 2.0, fill="#40c057", fill_opacity=0.85)
    c.els.append(f'<circle cx="{sx + 38}" cy="{sy - 7}" r="1.6" fill="{INK}"/>')
    c.stroke(f"M{sx + 43} {sy - 4} L{sx + 50} {sy - 4} M{sx + 50} {sy - 4} L{sx + 54} {sy - 7} M{sx + 50} {sy - 4} L{sx + 54} {sy - 1}", RED, 1.4)

    c.arrow([(882, 62), (912, 86), (918, 126)], RED, 2.2, 12)
    c.save("snake-label.svg")


def footer():
    c = Canvas(1000, 290, seed=67, top_pad=20)
    c.tape(860, 22, 108, 28, 6)
    c.coffee_ring(108, 226, 32)
    c.text("thanks for stopping by!", 500, 106, 50, HAND_B, INK, anchor="middle")
    c.heart(500 + HAND_B.width("thanks for stopping by!", 50) / 2 + 34, 88, 16, fill="#ffc9c9", fill_opacity=0.65)
    sw = SIG.width("Nahid", 54)
    c.text("Nahid", 500, 194, 54, SIG, BLUE, anchor="middle", wobble=0.3)
    c.squiggle(500 - sw / 2, 500 + sw / 2, 214, BLUE, 1.6, 2, 18)
    c.text("p.s. every line on this page was drawn with code & coffee", 500, 254, 28, HAND, PENCIL, anchor="middle")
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
    button("website", "my website", BLUE, 236, -1.5, "#e7f5ff", "globe")
    button("email", "email me", RED, 210, 1.2, "#ffe3e3", "mail")
    button("linkedin", "linkedin", INK, 206, -1.0, "#e7f5ff", "in")
    button("x", "twitter / x", INK, 224, 1.4, "#fff3a8", "x")
    footer()


if __name__ == "__main__":
    main()
