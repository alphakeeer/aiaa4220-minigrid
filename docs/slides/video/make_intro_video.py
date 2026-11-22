"""Render the 60-second animated intro video for the Project 3 presentation.

Requirements: macOS `say` (narration), ffmpeg, Python with numpy + skia-python.
Run export_video_traces.py first (project environment), then:

    python docs/slides/video/make_intro_video.py            # full render
    python docs/slides/video/make_intro_video.py --stills   # key frames only

Output: artifacts/videos/intro_v1.mp4 (+ build/ intermediates, stills/).
All numbers on screen are copied from the result reports cited in README.md.
"""

import argparse
import json
import math
import subprocess
import wave
from pathlib import Path

import numpy as np
import skia

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TRACES = ROOT / "artifacts" / "videos" / "traces"
OUT = ROOT / "artifacts" / "videos"
BUILD = OUT / "build"
W, H, FPS = 1920, 1080, 30
VOICE, RATE, TEMPO = "Samantha", 192, 1.04
LEAD, GAP, TAIL = 0.35, 0.22, 1.1

# ----------------------------------------------------------------------------- style
PAL = {
    "bg0": "#132238", "bg1": "#1B3150", "panel": "#22395A", "panel2": "#2A4468",
    "text": "#F3F6FA", "muted": "#9DB0C7", "faint": "#5F7896",
    "blue": "#5B9BEA", "yellow": "#FFC84A", "green": "#45C486", "red": "#FF6B6B",
    "purple": "#A98BFA", "teal": "#3CC9C0", "orange": "#FF9F43",
    "floor": "#E4EBF4", "line": "#C9D5E3", "wall": "#24385A", "fog": "#0D1828",
}


def col(name, a=1.0):
    h = PAL.get(name, name).lstrip("#")
    return skia.Color(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), max(0, min(255, int(255 * a))))


FM = skia.FontMgr()
_FONTS = {}


def font(size, weight="regular", mono=False):
    key = (size, weight, mono)
    if key not in _FONTS:
        weights = {"regular": 400, "medium": 500, "demi": 600, "bold": 700, "heavy": 800}
        style = skia.FontStyle(weights[weight], skia.FontStyle.kNormal_Width, skia.FontStyle.kUpright_Slant)
        tf = FM.matchFamilyStyle("Menlo" if mono else "Avenir Next", style)
        _FONTS[key] = skia.Font(tf, size)
    return _FONTS[key]


def paint(color, stroke=None, cap_round=True):
    p = skia.Paint(AntiAlias=True, Color=color)
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        if cap_round:
            p.setStrokeCap(skia.Paint.kRound_Cap)
            p.setStrokeJoin(skia.Paint.kRound_Join)
    return p


def text(c, s, x, y, size, color="text", a=1.0, weight="regular", align="left", mono=False):
    f = font(size, weight, mono)
    w = f.measureText(s)
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    c.drawString(s, x, y, f, paint(col(color, a)))
    return w


def text_width(s, size, weight="regular", mono=False):
    return font(size, weight, mono).measureText(s)


def rrect(c, x, y, w, h, r, color, a=1.0, stroke=None, shadow=False):
    p = paint(col(color, a), stroke)
    if shadow and a > 0:
        p.setImageFilter(skia.ImageFilters.DropShadow(0, 8, 14, 14, col("#000000", 0.28 * a)))
    c.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, h), r, r, p)


# ----------------------------------------------------------------------------- easing
def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ease_out(v):
    v = clamp(v)
    return 1 - (1 - v) ** 3


def ease_in_out(v):
    v = clamp(v)
    return 4 * v ** 3 if v < 0.5 else 1 - (-2 * v + 2) ** 3 / 2


def back_out(v):
    v = clamp(v)
    k = 1.70158
    return 1 + (k + 1) * (v - 1) ** 3 + k * (v - 1) ** 2


def appear(t, t0, dur=0.4):
    return ease_out((t - t0) / dur)


class pop:
    """Context manager: fade + scale-in around (cx, cy)."""

    def __init__(self, c, t, t0, cx, cy, dur=0.45, slide=0):
        self.c, self.v = c, clamp((t - t0) / dur)
        self.cx, self.cy, self.slide = cx, cy, slide

    def __enter__(self):
        s = 0.85 + 0.15 * back_out(self.v)
        self.c.save()
        self.c.saveLayerAlpha(None, int(255 * ease_out(self.v)))
        self.c.translate(self.cx, self.cy + self.slide * (1 - ease_out(self.v)))
        self.c.scale(s, s)
        self.c.translate(-self.cx, -self.cy)
        return self.v > 0

    def __exit__(self, *exc):
        self.c.restore()
        self.c.restore()


# ----------------------------------------------------------------------------- icons
def arrow(c, x0, y0, x1, y1, color="muted", a=1.0, w=4, head=14):
    p = paint(col(color, a), w)
    c.drawLine(x0, y0, x1, y1, p)
    ang = math.atan2(y1 - y0, x1 - x0)
    path = skia.Path()
    path.moveTo(x1, y1)
    path.lineTo(x1 - head * math.cos(ang - 0.45), y1 - head * math.sin(ang - 0.45))
    path.moveTo(x1, y1)
    path.lineTo(x1 - head * math.cos(ang + 0.45), y1 - head * math.sin(ang + 0.45))
    c.drawPath(path, p)


def check(c, x, y, s, color="green", a=1.0, w=None):
    path = skia.Path()
    path.moveTo(x - 0.45 * s, y)
    path.lineTo(x - 0.12 * s, y + 0.33 * s)
    path.lineTo(x + 0.48 * s, y - 0.35 * s)
    c.drawPath(path, paint(col(color, a), w or s * 0.2))


def cross(c, x, y, s, color="red", a=1.0, w=None):
    p = paint(col(color, a), w or s * 0.2)
    c.drawLine(x - 0.38 * s, y - 0.38 * s, x + 0.38 * s, y + 0.38 * s, p)
    c.drawLine(x + 0.38 * s, y - 0.38 * s, x - 0.38 * s, y + 0.38 * s, p)


def badge(c, x, y, ok, size=44, a=1.0):
    c.drawCircle(x, y, size / 2, paint(col("green" if ok else "red", a)))
    (check if ok else cross)(c, x, y, size * 0.55, "text", a)


def key_icon(c, x, y, s, color="yellow", a=1.0):
    p = paint(col(color, a))
    c.drawCircle(x - 0.22 * s, y, 0.2 * s, p)
    c.drawCircle(x - 0.22 * s, y, 0.08 * s, paint(col("#1A2A40", a)))
    c.drawRect(skia.Rect.MakeXYWH(x - 0.05 * s, y - 0.055 * s, 0.5 * s, 0.11 * s), p)
    c.drawRect(skia.Rect.MakeXYWH(x + 0.28 * s, y, 0.08 * s, 0.17 * s), p)
    c.drawRect(skia.Rect.MakeXYWH(x + 0.14 * s, y, 0.08 * s, 0.12 * s), p)


def dice_icon(c, x, y, s, a=1.0, rot=0.0):
    c.save()
    c.translate(x, y)
    c.rotate(rot)
    rrect(c, -s / 2, -s / 2, s, s, s * 0.18, "text", a)
    for dx, dy in ((-0.25, -0.25), (0, 0), (0.25, 0.25), (0.25, -0.25), (-0.25, 0.25)):
        c.drawCircle(dx * s, dy * s, s * 0.08, paint(col("bg0", a)))
    c.restore()


def clock_icon(c, x, y, s, a=1.0):
    c.drawCircle(x, y, s / 2, paint(col("text", a), s * 0.09))
    c.drawLine(x, y, x, y - s * 0.3, paint(col("text", a), s * 0.08))
    c.drawLine(x, y, x + s * 0.22, y + s * 0.1, paint(col("text", a), s * 0.08))


def lock_icon(c, x, y, s, color="muted", a=1.0):
    rrect(c, x - s * 0.35, y - s * 0.05, s * 0.7, s * 0.55, s * 0.08, color, a)
    arc = skia.Path()
    arc.addArc(skia.Rect.MakeXYWH(x - s * 0.22, y - s * 0.42, s * 0.44, s * 0.6), 180, 180)
    c.drawPath(arc, paint(col(color, a), s * 0.09))


def loop_icon(c, x, y, r, color="red", a=1.0, spin=0.0):
    arc = skia.Path()
    start = math.degrees(spin)
    arc.addArc(skia.Rect.MakeXYWH(x - r, y - r, 2 * r, 2 * r), start, 290)
    c.drawPath(arc, paint(col(color, a), r * 0.22))
    end = math.radians(start + 290)
    hx, hy = x + r * math.cos(end), y + r * math.sin(end)
    tang = end + math.pi / 2
    head = skia.Path()
    head.moveTo(hx + r * 0.45 * math.cos(tang), hy + r * 0.45 * math.sin(tang))
    head.lineTo(hx + r * 0.32 * math.cos(tang + 2.3), hy + r * 0.32 * math.sin(tang + 2.3))
    head.lineTo(hx + r * 0.32 * math.cos(tang - 2.3), hy + r * 0.32 * math.sin(tang - 2.3))
    head.close()
    c.drawPath(head, paint(col(color, a)))


def chip(c, s, x, y, color="blue", a=1.0, size=24, fill_a=0.18, align="left"):
    w = text_width(s, size, "bold") + 30
    if align == "center":
        x -= w / 2
    rrect(c, x, y, w, size + 20, (size + 20) / 2, color, a * fill_a)
    rrect(c, x, y, w, size + 20, (size + 20) / 2, color, a * 0.9, stroke=2)
    text(c, s, x + 15, y + size + 3, size, color, a, "bold")
    return w


# ----------------------------------------------------------------------------- grid world
DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]


class Episode:
    """Rebuilds the world state at every step of a saved trace (MiniGrid rules)."""

    def __init__(self, name):
        d = json.loads((TRACES / f"{name}.json").read_text())
        grid = d["initial_grid"]
        self.n = len(grid)
        self.walls, self.key, self.door, self.goal, door_state = set(), None, None, None, 0
        for x in range(self.n):
            for y in range(self.n):
                obj = grid[x][y][0]
                if obj == 2:
                    self.walls.add((x, y))
                elif obj == 5:
                    self.key = (x, y)
                elif obj == 4:
                    self.door, door_state = (x, y), grid[x][y][2]
                elif obj == 8:
                    self.goal = (x, y)
        pos, dr, carrying, key = tuple(d["initial_position"]), d["initial_direction"], False, self.key
        self.states = [(pos, dr, carrying, key, door_state)]
        self.key_step = self.door_step = None
        for i, s in enumerate(d["steps"], 1):
            a = s["action"]
            front = (pos[0] + DIRS[dr][0], pos[1] + DIRS[dr][1])
            if a == 3 and not carrying and front == key:
                carrying, key = True, None
                self.key_step = self.key_step or i
            elif a == 4 and carrying and front not in self.walls and front not in (self.door, self.goal):
                carrying, key = False, front
            elif a == 5 and front == self.door:
                if door_state == 2 and carrying:
                    door_state = 0
                elif door_state != 2:
                    door_state = 1 if door_state == 0 else 0
                if door_state == 0:
                    self.door_step = self.door_step or i
            pos, dr = tuple(s["next_agent_position"]), s["next_agent_direction"]
            self.states.append((pos, dr, carrying, key, door_state))
        self.steps = len(d["steps"])
        self.success = bool(d["outcome"]["success"])
        assert self.key_step == s["first_key_step"], (name, self.key_step, s["first_key_step"])
        assert self.door_step == s["first_door_step"], (name, self.door_step, s["first_door_step"])

    def view(self, pos, dr):
        fx, fy = DIRS[dr]
        rx, ry = -fy, fx
        return {(pos[0] + fx * i + rx * j, pos[1] + fy * i + ry * j) for i in range(7) for j in range(-3, 4)}


def playback(n, dur, rate=3.0, normal=None, hold=0.7):
    """Map clip time to a fractional step: real-time first, then fast-forward."""
    if n / rate <= dur - hold:
        return lambda t: clamp(t * rate, 0, n), 1
    normal = normal if normal is not None else min(n, int(rate * dur * 0.45))
    t1 = normal / rate
    fast = (n - normal) / max(0.1, dur - hold - t1)

    def f(t):
        if t <= t1:
            return t * rate
        return clamp(normal + (t - t1) * fast, 0, n)

    return f, fast / rate


def draw_door(c, x, y, s, state, a):
    if state == 0:  # open: door swung against the frame
        rrect(c, x + s * 0.06, y + s * 0.06, s * 0.16, s * 0.88, 4, "yellow", a)
        return
    rrect(c, x + s * 0.06, y + s * 0.06, s * 0.88, s * 0.88, 6, "yellow", a * (1 if state == 2 else 0.35))
    rrect(c, x + s * 0.06, y + s * 0.06, s * 0.88, s * 0.88, 6, "#C98F12", a, stroke=s * 0.06)
    if state == 2:
        c.drawCircle(x + s * 0.5, y + s * 0.43, s * 0.09, paint(col("#5A3E05", a)))
        c.drawRect(skia.Rect.MakeXYWH(x + s * 0.46, y + s * 0.45, s * 0.08, s * 0.2), paint(col("#5A3E05", a)))
    else:
        c.drawCircle(x + s * 0.75, y + s * 0.5, s * 0.06, paint(col("#C98F12", a)))


def draw_agent(c, cx, cy, s, angle, a, carrying=False):
    c.save()
    c.translate(cx, cy)
    c.rotate(math.degrees(angle))
    tri = skia.Path()
    tri.moveTo(s * 0.4, 0)
    tri.lineTo(-s * 0.3, -s * 0.32)
    tri.lineTo(-s * 0.3, s * 0.32)
    tri.close()
    p = paint(col("red", a))
    p.setPathEffect(skia.CornerPathEffect.Make(s * 0.1))
    c.drawPath(tri, p)
    for ey in (-0.11, 0.11):
        c.drawCircle(s * 0.02, ey * s, s * 0.075, paint(col("#FFFFFF", a)))
        c.drawCircle(s * 0.05, ey * s, s * 0.038, paint(col("#1A2333", a)))
    c.restore()
    if carrying:
        key_icon(c, cx + s * 0.2, cy + s * 0.32, s * 0.5, "yellow", a)


def draw_world(c, ep, u, x0, y0, size, a=1.0, fog=True):
    n, cell = ep.n, size / ep.n
    k = int(math.floor(u))
    k = min(k, ep.steps)
    frac = u - k if k < ep.steps else 0.0
    cur, nxt = ep.states[k], ep.states[min(k + 1, ep.steps)]
    disc = nxt if frac >= 0.5 else cur
    pos0, pos1 = cur[0], nxt[0]
    e = ease_in_out(frac)
    px = pos0[0] + (pos1[0] - pos0[0]) * e
    py = pos0[1] + (pos1[1] - pos0[1]) * e
    a0, a1 = cur[1] * math.pi / 2, nxt[1] * math.pi / 2
    diff = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    ang = a0 + diff * e
    _, _, carrying, key, door_state = disc
    visible = ep.view(disc[0], disc[1])
    rrect(c, x0 - 10, y0 - 10, size + 20, size + 20, 18, "#0B1626", a * 0.55)
    for x in range(n):
        for y in range(n):
            cx, cy = x0 + x * cell, y0 + y * cell
            if (x, y) in ep.walls:
                c.drawRect(skia.Rect.MakeXYWH(cx, cy, cell + 0.5, cell + 0.5), paint(col("wall", a)))
                continue
            c.drawRect(skia.Rect.MakeXYWH(cx, cy, cell + 0.5, cell + 0.5), paint(col("floor", a)))
            c.drawRect(skia.Rect.MakeXYWH(cx, cy, cell, cell), paint(col("line", a), 1.2, False))
            if (x, y) == ep.goal:
                rrect(c, cx + cell * 0.06, cy + cell * 0.06, cell * 0.88, cell * 0.88, 8, "green", a)
                star(c, cx + cell / 2, cy + cell / 2, cell * 0.26, a)
            if (x, y) == key:
                key_icon(c, cx + cell / 2, cy + cell / 2, cell * 0.8, "yellow", a)
            if (x, y) == ep.door:
                draw_door(c, cx, cy, cell, door_state, a)
    if fog:
        for x in range(n):
            for y in range(n):
                if (x, y) not in visible:
                    c.drawRect(skia.Rect.MakeXYWH(x0 + x * cell, y0 + y * cell, cell + 0.5, cell + 0.5),
                               paint(col("fog", a * 0.58)))
    draw_agent(c, x0 + (px + 0.5) * cell, y0 + (py + 0.5) * cell, cell, ang, a, carrying)


def star(c, x, y, r, a):
    path = skia.Path()
    for i in range(10):
        rad = r if i % 2 == 0 else r * 0.45
        th = -math.pi / 2 + i * math.pi / 5
        (path.moveTo if i == 0 else path.lineTo)(x + rad * math.cos(th), y + rad * math.sin(th))
    path.close()
    c.drawPath(path, paint(col("#FFFFFF", a)))


def world_clip(c, ep, t, t0, dur, x0, y0, size, label=None, rate=3.0, normal=None, fog=True, show_result=True):
    """Draw a replay that starts at t0 and lasts dur, with a step counter and outcome badge."""
    a = appear(t, t0 - 0.3, 0.35)
    if a <= 0:
        return 0
    f, speed = playback(ep.steps, dur, rate, normal)
    u = f(max(0.0, t - t0))
    draw_world(c, ep, u, x0, y0, size, a, fog)
    yb = y0 + size + 46
    if label:
        text(c, label, x0, y0 - 26, 28, "text", a, "demi")
    done = show_result and u >= ep.steps
    if not done:
        text(c, f"step {int(u):>3d}", x0, yb, 24, "muted", a, mono=True)
        ff = u < ep.steps and speed > 1.5 and (t - t0) > (normal if normal is not None else rate * dur * 0.45) / rate
        if ff:
            text(c, f">> x{speed:.0f}", x0 + size, yb, 24, "orange", a, "bold", "right", mono=True)
    else:
        t_end = t0 + _finish_time(f, ep.steps, dur)
        v = appear(t, t_end, 0.3)
        with pop(c, t, t_end, x0 + size - 24, y0 + 24):
            badge(c, x0 + size - 24, y0 + 24, ep.success, 52, a)
        msg = f"goal in {ep.steps} steps" if ep.success else f"timeout at {ep.steps} steps"
        text(c, msg, x0, yb, 26, "green" if ep.success else "red", a * v, "bold")
    return u


def _finish_time(f, n, dur):
    lo, hi = 0.0, dur
    for _ in range(30):
        mid = (lo + hi) / 2
        if f(mid) >= n:
            hi = mid
        else:
            lo = mid
    return hi


# ----------------------------------------------------------------------------- charts
def hbar(c, t, t0, x, y, w, h, value, color, label, *, ghost=None, ghost_label=None, a=1.0,
         label_w=330, note=None, emphasis=False):
    v = appear(t, t0, 0.9)
    la = appear(t, t0 - 0.15, 0.3) * a
    if la <= 0:
        return
    text(c, label, x + label_w - 18, y + h * 0.68, 26, "text" if emphasis else "muted", la,
         "demi" if emphasis else "medium", "right")
    bx, bw = x + label_w, w - label_w - 120
    rrect(c, bx, y, bw, h, h / 2, "#FFFFFF", la * 0.07)
    fw = max(h, bw * value / 100 * v)
    rrect(c, bx, y, fw, h, h / 2, color, la * clamp(v * 4))
    if ghost is not None:
        g = paint(col("text", la * 0.85), 3, False)
        g.setPathEffect(skia.DashPathEffect.Make([8, 6], 0))
        gx = bx + bw * ghost / 100
        c.drawLine(gx, y - 8, gx, y + h + 8, g)
        if ghost_label:
            text(c, ghost_label, gx, y - 14, 19, "muted", la, "medium", "center")
    shown = value * v
    text(c, f"{shown:.1f}%", bx + fw + 14, y + h * 0.72, 30, "text", la * clamp(v * 4), "bold")
    if note:
        text(c, note, bx + bw + 110, y + h * 0.72, 22, "muted", la, "medium")


def footnote(c, s, t, t0=0.6, y=968):
    text(c, s, 120, y, 21, "faint", appear(t, t0, 0.5), "medium")


def header(c, t, tag, title, tag_color="blue", extra=None):
    a = appear(t, 0.0, 0.35)
    w = chip(c, tag, 120, 92, tag_color, a, 24)
    text(c, title, 120 + w + 24, 133, 54, "text", a, "bold")
    if extra:
        chip(c, extra[0], W - 120, 92, extra[1], appear(t, extra[2], 0.4), 22, align="right_hack")


def box(c, x, y, w, h, s, color, a, sub=None, glow=0.0, k=1.0):
    if glow > 0:
        rrect(c, x - 8, y - 8, w + 16, h + 16, 22, color, a * 0.25 * glow)
    rrect(c, x, y, w, h, 16, "panel2", a, shadow=True)
    rrect(c, x, y, w, h, 16, color, a, stroke=3)
    text(c, s, x + w / 2, y + h / 2 + (2 if sub else 11) * k, round(30 * k), "text", a, "bold", "center")
    if sub:
        text(c, sub, x + w / 2, y + h / 2 + 32 * k, round(20 * k), "muted", a, "medium", "center")


def pipeline(c, t, t0, x, y, lstm=False, lstm_t=0.0, scale=1.0):
    a = appear(t, t0, 0.4)
    items = [("7x7 view", "partial obs", "teal"), ("CNN", "features", "blue")]
    if lstm:
        items.append(("LSTM", "memory", "yellow"))
    items += [("MLP", "actor / critic", "blue"), ("PPO", "7 actions", "purple")]
    bw, bh, gap = 190 * scale, 100 * scale, 58 * scale
    for i, (name, sub, color) in enumerate(items):
        bx = x + i * (bw + gap)
        ta = a
        g = 0.0
        if name == "LSTM":
            ta = appear(t, lstm_t, 0.45)
            g = 0.6 + 0.4 * math.sin(t * 4)
            with pop(c, t, lstm_t, bx + bw / 2, y + bh / 2):
                box(c, bx, y, bw, bh, name, color, ta, sub, g, scale)
                loop_icon(c, bx + bw / 2, y - 30 * scale, 22 * scale, "yellow", ta, t * 2.5)
            continue
        box(c, bx, y, bw, bh, name, color, ta, sub, k=scale)
        if i < len(items) - 1:
            arrow(c, bx + bw + 8, y + bh / 2, bx + bw + gap - 8, y + bh / 2, "muted", a, 4, 12)


# ----------------------------------------------------------------------------- scenes
EP = {}


def ep(name):
    if name not in EP:
        EP[name] = Episode(name)
    return EP[name]


def scene_task(c, t, d):
    a = appear(t, 0, 0.4)
    chip(c, "MINIGRID  ·  DOORKEY", 120, 92, "teal", a, 24)
    text(c, "The task", 120, 200, 64, "text", a, "bold")
    e = ep("task_baseline_6x6")
    u = world_clip(c, e, t, 0.7, d - 1.0, 1100, 150, 690, rate=2.4, show_result=False)
    steps = [("Pick up the key", e.key_step, "yellow"), ("Unlock the door", e.door_step, "orange"),
             ("Reach the goal", e.steps, "green")]
    f, _ = playback(e.steps, d - 1.0, 2.4)
    for i, (label, at, color) in enumerate(steps):
        y = 300 + i * 105
        ra = appear(t, 0.5 + i * 0.25, 0.4)
        done = u >= at
        rrect(c, 120, y, 640, 82, 20, "panel", ra, shadow=True)
        rrect(c, 120, y, 640, 82, 20, color if done else "panel2", ra, stroke=3)
        c.drawCircle(176, y + 41, 24, paint(col(color if done else "panel2", ra)))
        if done:
            check(c, 176, y + 41, 26, "bg0", ra)
        else:
            text(c, str(i + 1), 176, y + 51, 28, "text", ra, "bold", "center")
        text(c, label, 226, y + 52, 34, "text", ra, "demi")
    ia = appear(t, 2.2, 0.5)
    rrect(c, 120, 640, 640, 150, 20, "panel", ia * 0.85)
    rrect(c, 146, 668, 46, 46, 6, "floor", ia)
    rrect(c, 146, 668, 46, 46, 6, "fog", ia * 0.0)
    text(c, "Sees only the bright 7x7 window", 212, 700, 28, "text", ia, "demi")
    ib = appear(t, 3.6, 0.5)
    star_box_y = 730
    rrect(c, 146, star_box_y, 46, 46, 8, "green", ib)
    star(c, 169, star_box_y + 23, 13, ib)
    text(c, "Reward only at the goal", 212, star_box_y + 32, 28, "text", ib, "demi")
    footnote(c, "Real replay · baseline policy, 6x6 test map 2000000 · 7 discrete actions", t, 1.5)


def scene_baseline(c, t, d):
    header(c, t, "BASELINE", "CNN + PPO (official tutorial)", "blue")
    pipeline(c, t, 0.2, 120, 210, scale=0.82)
    hbar(c, t, 1.0, 120, 450, 900, 58, 90.67, "green", "Train size 6x6", emphasis=True)
    hbar(c, t, 3.4, 120, 560, 900, 58, 48.33, "red", "Unseen 8x8", emphasis=True)
    with pop(c, t, 4.4, 520, 700):
        if t > 4.4:
            text(c, "Larger room = the policy gets lost", 450, 712, 30, "orange", 1, "demi")
    e = ep("baseline_8x8_fail")
    world_clip(c, e, t, 3.0, d - 3.2, 1290, 400, 500, "Unseen 8x8: toggles the door forever", rate=3.0, normal=14)
    footnote(c, "Success rate · mean of 3 training seeds x 1M steps · 100 final-test episodes per size per seed",
             t, 0.8)


def scene_lstm(c, t, d):
    header(c, t, "FIX 1", "Memory: add an LSTM", "yellow")
    pipeline(c, t, 0.0, 120, 230, lstm=True, lstm_t=0.5, scale=0.72)
    hbar(c, t, 2.2, 120, 470, 1000, 54, 99.33, "green", "6x6", ghost=90.67, ghost_label="baseline",
         emphasis=True, label_w=250)
    hbar(c, t, 4.0, 120, 580, 1000, 54, 54.67, "blue", "8x8", ghost=48.33, ghost_label="baseline",
         emphasis=True, label_w=250)
    hbar(c, t, 5.0, 120, 690, 1000, 54, 18.33, "red", "8x8, memory wiped", label_w=250, emphasis=True)
    e1, e2 = ep("lstm_8x8_normal"), ep("lstm_8x8_wiped")
    world_clip(c, e1, t, 4.4, d - 4.6, 1200, 460, 300, "Memory on", rate=4)
    world_clip(c, e2, t, 4.4, d - 4.6, 1560, 460, 300, "Memory wiped", rate=4, normal=10)
    sa = appear(t, 6.6, 0.4)
    rrect(c, 120, 800, 1000, 66, 18, "panel", sa * 0.9)
    x = 146 + text(c, "Also tried:", 146, 843, 25, "muted", sa, "demi") + 34
    cross(c, x, 834, 20, "red", sa)
    x += 22 + text(c, "4-frame stack", x + 22, 843, 25, "text", sa, "demi") + 40
    cross(c, x, 834, 20, "red", sa)
    text(c, "bigger MLP (same #params)", x + 22, 843, 25, "text", sa, "demi")
    text(c, "neither helps", 1096, 843, 24, "orange", sa, "bold", "right")
    footnote(c, "Same seeds, budget and test maps as baseline · wiped = LSTM hidden + cell state reset every step"
             " · replays: test map 2000000, seed 0", t, 1.0)


def scene_curriculum(c, t, d):
    header(c, t, "FIX 2", "Curriculum: small rooms first", "purple")
    x0, y0, w = 120, 250, 1680
    a = appear(t, 0.2, 0.4)
    fill = ease_in_out((t - 0.4) / 2.6)
    rrect(c, x0, y0, w, 64, 32, "#FFFFFF", a * 0.07)
    half = w / 2
    rrect(c, x0, y0, max(64, w * fill), 64, 32, "blue", a * 0.85)
    if fill > 0.5:
        rrect(c, x0 + half, y0, w * (fill - 0.5), 64, 0, "purple", a * 0.9)
        rrect(c, x0 + half, y0, w * (fill - 0.5), 64, 0, "purple", a)
        if fill > 0.99:
            rrect(c, x0 + half, y0, half, 64, 32, "purple", a)
            c.drawRect(skia.Rect.MakeXYWH(x0 + half, y0, 40, 64), paint(col("purple", a)))
    text(c, "steps 0 - 500k:  6x6 only", x0 + 30, y0 + 43, 28, "text", a, "bold")
    text(c, "500k - 1M:  mix 6x6 + 7x7", x0 + half + 30, y0 + 43, 28, "text", appear(t, 1.8, 0.4), "bold")
    text(c, "0", x0, y0 + 100, 22, "muted", a, "medium")
    text(c, "1M steps", x0 + w, y0 + 100, 22, "muted", a, "medium", "right")
    with pop(c, t, 3.3, 380, 520):
        if t > 3.3:
            rrect(c, 120, 440, 560, 170, 20, "panel", 1, shadow=True)
            rrect(c, 120, 440, 560, 170, 20, "red", 1, stroke=3)
            cross(c, 175, 495, 34, "red")
            text(c, "Mix sizes from step 0", 215, 507, 32, "text", 1, "bold")
            text(c, "6x6 success collapses to 10%", 150, 570, 28, "red", 1, "demi")
    with pop(c, t, 5.0, 380, 730):
        if t > 5.0:
            rrect(c, 120, 650, 560, 170, 20, "panel", 1, shadow=True)
            rrect(c, 120, 650, 560, 170, 20, "green", 1, stroke=3)
            check(c, 175, 705, 34, "green")
            text(c, "Staged instead", 215, 717, 32, "text", 1, "bold")
            text(c, "basics first, then generalize", 150, 780, 28, "green", 1, "demi")
    yb = 470
    text(c, "Zero-shot 8x8 success", 790, yb - 20, 26, "muted", appear(t, 5.0, 0.4), "demi")
    hbar(c, t, 5.4, 760, yb, 1060, 48, 42.33, "faint", "CNN", label_w=310)
    hbar(c, t, 5.7, 760, yb + 70, 1060, 48, 60.67, "blue", "CNN + curriculum", label_w=310)
    hbar(c, t, 6.3, 760, yb + 170, 1060, 48, 55.33, "faint", "LSTM", label_w=310)
    hbar(c, t, 6.6, 760, yb + 240, 1060, 48, 88.67, "purple", "LSTM + curriculum", label_w=310, emphasis=True)
    with pop(c, t, 7.6, 1300, 860):
        if t > 7.6:
            text(c, "memory + curriculum work best together", 1820, 880, 28, "yellow", 1, "bold", "right")
    footnote(c, "Same 100 held-out 8x8 maps x 3 seeds for every method · training only ever sees 6x6 / 7x7", t, 1.0)


def scene_onehot(c, t, d):
    header(c, t, "FIX 3", "One-hot inputs", "teal")
    a = appear(t, 0.3, 0.4)
    labels = [("object", "5 = key"), ("color", "4 = yellow"), ("state", "0")]
    text(c, "Each cell was 3 integers", 120, 270, 30, "muted", a, "demi")
    for i, (name, val) in enumerate(labels):
        x = 120 + i * 190
        rrect(c, x, 300, 170, 120, 18, "panel2", a, shadow=True)
        text(c, val.split(" ")[0], x + 85, 380, 64, "yellow", a, "bold", "center", mono=True)
        text(c, name, x + 85, 455, 24, "muted", a, "medium", "center")
    b = appear(t, 1.4, 0.5)
    arrow(c, 700, 360, 820, 360, "text", b, 5, 16)
    groups = [("object", 11, 5, "yellow"), ("color", 6, 4, "orange"), ("state", 3, 0, "teal")]
    gx = 860
    for gi, (name, n, on, color) in enumerate(groups):
        for k in range(n):
            ka = appear(t, 1.5 + 0.03 * (k + gi * 11), 0.25)
            lit = k == on and t > 2.4
            rrect(c, gx + k * 46, 320 + gi * 0, 38, 80, 8, color if lit else "panel2", ka)
            if lit:
                text(c, "1", gx + k * 46 + 19, 372, 30, "bg0", ka, "bold", "center", mono=True)
        text(c, name, gx + n * 23, 455, 24, "muted", b, "medium", "center")
        gx += n * 46 + 34
    text(c, "20 binary channels", 1820, 270, 30, "muted", b, "demi", "right")
    ca = appear(t, 2.8, 0.5)
    text(c, "IDs are labels, not quantities: the network no longer reads \"key (5) > door (4)\".",
         120, 545, 30, "text", ca, "demi")
    text(c, "Zero-shot 8x8 success", 120, 640, 26, "muted", appear(t, 3.6, 0.4), "demi")
    hbar(c, t, 3.9, 120, 670, 1300, 54, 88.67, "faint", "LSTM + curriculum", label_w=360)
    hbar(c, t, 4.4, 120, 750, 1300, 54, 92.00, "teal", "+ one-hot", label_w=360, emphasis=True)
    with pop(c, t, 5.2, 1650, 800):
        if t > 5.2:
            rrect(c, 1450, 690, 360, 120, 18, "panel", 1, shadow=True)
            rrect(c, 1450, 690, 360, 120, 18, "orange", 1, stroke=3)
            text(c, "smaller gain:", 1475, 738, 26, "orange", 1, "bold")
            text(c, "seed 1 dropped 17 pts", 1475, 782, 26, "text", 1, "demi")
    footnote(c, "Same held-out maps and 3 seeds as the curriculum comparison · trained with the same curriculum", t, 1.0)


def scene_sampling(c, t, d):
    header(c, t, "FIX 4 + 5", "Break the loop at test time", "orange")
    ea = appear(t, 0.4, 0.4)
    chip(c, "NO RETRAINING", 1580, 92, "orange", ea, 22)
    g, s = ep("loop_greedy"), ep("loop_sample")
    ug = world_clip(c, g, t, 0.5, d - 0.7, 120, 290, 420, "Greedy (argmax)", rate=5, normal=30)
    world_clip(c, s, t, 0.5, d - 0.7, 640, 290, 420, "Sample from policy", rate=5, normal=30)
    if 30 < ug < g.steps:
        loop_icon(c, 120 + 210, 290 + 210, 60, "red", 0.9, t * 6)
    dice_icon(c, 1000, 248, 44, appear(t, 2.6, 0.4), math.sin(t * 5) * 15)
    xb = 1130
    text(c, "Zero-shot 8x8, 5 seeds", xb, 300, 26, "muted", appear(t, 1.2, 0.4), "demi")
    hbar(c, t, 1.5, xb, 340, 690, 52, 91.20, "faint", "Greedy", label_w=200)
    hbar(c, t, 4.0, xb, 440, 690, 52, 99.13, "orange", "Sampled", label_w=200, emphasis=True)
    hbar(c, t, 6.6, xb, 540, 690, 52, 99.90, "green", "+ planner", label_w=200, emphasis=True)
    pa = appear(t, 6.8, 0.5)
    rrect(c, xb, 640, 690, 150, 18, "panel", pa * 0.9)
    text(c, "Local planner (rule-based):", xb + 24, 685, 26, "green", pa, "bold")
    text(c, "when the goal is visible, walk a", xb + 24, 725, 25, "text", pa, "medium")
    text(c, "shortest known path; else use the policy", xb + 24, 760, 25, "text", pa, "medium")
    footnote(c, "One-hot curriculum LSTM · 5 training seeds x 200 fresh 8x8 maps x 3 action seeds · replays: seed 1,"
             " map 12000009", t, 1.0)


def scene_limits(c, t, d):
    header(c, t, "STILL OPEN", "What we haven't solved", "red")
    cards = [
        (0.5, "dice", "Needs test-time help", ["Greedy policy alone:", "91.2% on 8x8"]),
        (2.4, "spread", "Seed-sensitive", ["Worst greedy seed 80.5%", "one-hot hurt seed 1"]),
        (3.6, "clock", "About 3x training cost", ["LSTM \u2248 40 min vs CNN", "\u2248 13 min per 1M-step run"]),
    ]
    for i, (t0, icon, title, lines) in enumerate(cards):
        x, y, w, h = 120 + i * 570, 300, 540, 470
        with pop(c, t, t0, x + w / 2, y + h / 2, slide=30):
            if t > t0:
                rrect(c, x, y, w, h, 26, "panel", 1, shadow=True)
                c.save()
                c.clipRRect(skia.RRect.MakeRectXY(skia.Rect.MakeXYWH(x, y, w, h), 26, 26), doAntiAlias=True)
                c.drawRect(skia.Rect.MakeXYWH(x, y, w, 10), paint(col("red")))
                c.restore()
                cx, cy = x + w / 2, y + 130
                if icon == "dice":
                    dice_icon(c, cx, cy, 110, 1, math.sin(t * 3) * 10)
                elif icon == "clock":
                    clock_icon(c, cx, cy, 120)
                else:
                    for k, (hgt, colr) in enumerate(((0.9, "green"), (0.55, "red"), (0.95, "green"), (0.8, "orange"))):
                        rrect(c, cx - 110 + k * 58, cy + 60 - 130 * hgt, 40, 130 * hgt, 8, colr, 1)
                text(c, title, cx, y + 280, 38, "text", 1, "bold", "center")
                for j, line in enumerate(lines):
                    text(c, line, cx, y + 350 + j * 44, 28, "muted", 1, "medium", "center")
    footnote(c, "Also: only DoorKey, only up to 8x8 · learning is slower with the LSTM (lower curve AUC)", t, 1.0)


def scene_future(c, t, d):
    header(c, t, "NEXT", "Learn the fixes, don't patch them", "green")
    cards = [("Action masking in training", "prototype + tests ready"),
             ("Last action as LSTM input", "helps notice its own loops"),
             ("Loop-aware exploration", "penalize revisiting the same state")]
    for i, (s, sub) in enumerate(cards):
        x, y, w, h = 120 + i * 570, 280, 540, 230
        t0 = 0.3 + i * 0.35
        with pop(c, t, t0, x + w / 2, y + h / 2, slide=20):
            if t > t0:
                rrect(c, x, y, w, h, 24, "panel", 1, shadow=True)
                pd = paint(col("green", 0.9), 3, False)
                pd.setPathEffect(skia.DashPathEffect.Make([12, 8], 0))
                c.drawRoundRect(skia.Rect.MakeXYWH(x, y, w, h), 24, 24, pd)
                lock_icon(c, x + w / 2, y + 70, 60, "green")
                text(c, s, x + w / 2, y + 160, 31, "text", 1, "bold", "center")
                text(c, sub, x + w / 2, y + 200, 24, "muted", 1, "medium", "center")
    with pop(c, t, 2.2, W / 2, 730, slide=20):
        if t > 2.2:
            text(c, "Details in our talk", W / 2 - 30, 760, 72, "text", 1, "heavy", "center")
            arrow(c, W / 2 + 320, 736, W / 2 + 420, 736, "yellow", 1, 9, 26)


SCENES = [
    ("task", "Task", scene_task),
    ("baseline", "Baseline", scene_baseline),
    ("lstm", "Memory", scene_lstm),
    ("curriculum", "Curriculum", scene_curriculum),
    ("onehot", "One-hot", scene_onehot),
    ("sampling", "Sampling", scene_sampling),
    ("limits", "Limits", scene_limits),
    ("future", "Next", scene_future),
]


# ----------------------------------------------------------------------------- frame + timeline
def background(c):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([(0, 0), (W, H)], [col("bg1"), col("bg0")]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    dots = paint(col("#FFFFFF", 0.035))
    for x in range(40, W, 80):
        for y in range(40, H, 80):
            c.drawCircle(x, y, 2, dots)


def progress(c, idx, frac):
    x0, y = 120, 1032
    seg = (W - 240) / len(SCENES)
    for i, (_, label, _) in enumerate(SCENES):
        x = x0 + i * seg
        rrect(c, x + 4, y, seg - 8, 6, 3, "#FFFFFF", 0.12)
        if i < idx:
            rrect(c, x + 4, y, seg - 8, 6, 3, "blue", 0.9)
        elif i == idx:
            rrect(c, x + 4, y, max(6, (seg - 8) * frac), 6, 3, "blue", 0.9)
        text(c, label, x + seg / 2, y - 12, 18, "text" if i == idx else "faint", 0.95 if i == idx else 0.8,
             "demi", "center")
    text(c, "AIAA 4220 · Project 3 · MiniGrid", W - 120, 60, 20, "faint", 0.9, "demi", "right")


def render_frame(c, timeline, t):
    background(c)
    for idx, (start, dur, fn) in enumerate(timeline):
        if start <= t < start + dur or (idx == len(timeline) - 1 and t >= start):
            local = t - start
            fade = clamp((dur - local) / 0.22) if idx < len(timeline) - 1 else 1.0
            c.saveLayerAlpha(None, int(255 * ease_out(fade)))
            fn(c, local, dur)
            c.restore()
            progress(c, idx, clamp(local / dur))
            break


# ----------------------------------------------------------------------------- audio
def run(cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def duration(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(path)], check=True, capture_output=True, text=True).stdout)


def narration():
    BUILD.mkdir(parents=True, exist_ok=True)
    segs = json.loads((HERE / "narration.json").read_text())
    out = []
    for s in segs:
        aiff, wav = BUILD / f"{s['id']}.aiff", BUILD / f"{s['id']}.wav"
        run(["say", "-v", VOICE, "-r", str(RATE), "-o", str(aiff), s["text"]])
        trim = ("silenceremove=start_periods=1:start_threshold=-50dB,areverse,"
                "silenceremove=start_periods=1:start_threshold=-50dB,areverse")
        run(["ffmpeg", "-y", "-v", "error", "-i", str(aiff), "-af", f"{trim},atempo={TEMPO}", "-ar", "48000",
             "-ac", "1", str(wav)])
        out.append((s["id"], wav, duration(wav)))
    return out


def music(total, path):
    """Soft synthesized pad + pluck loop (no external assets)."""
    sr = 48000
    n = int(total * sr)
    t = np.arange(n) / sr
    bpm = 104
    beat = 60 / bpm
    chords = [[60, 64, 67, 71], [57, 60, 64, 67], [53, 57, 60, 64], [55, 59, 62, 67]]
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    y = np.zeros(n)
    bar = 4 * beat
    for b in range(int(total / bar) + 1):
        ch = chords[b % 4]
        s0, s1 = int(b * bar * sr), min(n, int((b + 1) * bar * sr))
        if s0 >= n:
            break
        tt = t[s0:s1] - b * bar
        env = np.minimum(1, tt / 0.4) * np.minimum(1, (bar - tt) / 0.4)
        for m in ch:
            y[s0:s1] += 0.05 * env * np.sin(2 * np.pi * hz(m - 12) * tt)
        for k in range(8):
            start = b * bar + k * beat / 2
            i0 = int(start * sr)
            if i0 >= n:
                break
            i1 = min(n, i0 + int(0.5 * sr))
            tp = t[i0:i1] - start
            note = ch[[0, 2, 1, 3, 2, 1, 3, 2][k]] + 12
            y[i0:i1] += 0.06 * np.exp(-tp * 9) * np.sin(2 * np.pi * hz(note) * tp) * (1 + 0.3 * np.sin(2 * np.pi * 3 * tp))
    fade = np.minimum(1, t / 1.0) * np.minimum(1, (total - t) / 1.5)
    y = (y * fade / max(1e-6, np.abs(y).max()) * 0.9 * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(y.tobytes())


def build_timeline(segs):
    fns = {key: fn for key, _, fn in SCENES}
    timeline, starts, t = [], [], LEAD
    for i, (sid, _, dur) in enumerate(segs):
        start = 0.0 if i == 0 else t - 0.12
        length = (t + dur + GAP) - start + (TAIL if i == len(segs) - 1 else 0)
        timeline.append((start, length, fns[sid]))
        starts.append(t)
        t += dur + GAP
    total = timeline[-1][0] + timeline[-1][1]
    return timeline, starts, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", action="store_true", help="only render key frames to artifacts/videos/stills")
    ap.add_argument("--out", default=str(OUT / "intro_v1.mp4"))
    args = ap.parse_args()
    segs = narration()
    timeline, starts, total = build_timeline(segs)
    print(f"total duration {total:.2f}s")
    for (sid, _, dur), (start, length, _) in zip(segs, timeline):
        print(f"  {sid:<11} scene {start:6.2f}+{length:5.2f}  speech {dur:5.2f}")
    surface = skia.Surface(W, H)
    canvas = surface.getCanvas()

    def frame(t):
        canvas.clear(col("bg0"))
        render_frame(canvas, timeline, t)
        return surface.makeImageSnapshot().toarray(colorType=skia.ColorType.kRGBA_8888_ColorType)

    if args.stills:
        stills = OUT / "stills"
        stills.mkdir(parents=True, exist_ok=True)
        for idx, (start, length, fn) in enumerate(timeline):
            for k, p in enumerate((0.35, 0.95)):
                t = start + length * p - (0.3 if p > 0.9 else 0)
                surface.makeImageSnapshot()
                frame(t)
                surface.makeImageSnapshot().save(str(stills / f"{idx}_{SCENES[idx][0]}_{k}.png"), skia.kPNG)
        return

    video = BUILD / "video.mp4"
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                             "-pix_fmt", "yuv420p", str(video)], stdin=subprocess.PIPE)
    frames = int(math.ceil(total * FPS))
    for i in range(frames):
        proc.stdin.write(frame(i / FPS).tobytes())
        if i % 150 == 0:
            print(f"  frame {i}/{frames}")
    proc.stdin.close()
    proc.wait()

    bgm = BUILD / "music.wav"
    music(total, bgm)
    inputs, filters = [], []
    for i, ((sid, wav, _), at) in enumerate(zip(segs, starts)):
        inputs += ["-i", str(wav)]
        ms = int(at * 1000)
        filters.append(f"[{i + 2}:a]adelay={ms}|{ms}[v{i}]")
    mix = "".join(f"[v{i}]" for i in range(len(segs)))
    filters.append(f"{mix}amix=inputs={len(segs)}:normalize=0[voice]")
    filters.append("[1:a]volume=0.16[bg]")
    filters.append("[voice][bg]amix=inputs=2:normalize=0,alimiter=limit=0.95[aout]")
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(bgm), *inputs,
         "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac",
         "-b:a", "192k", "-t", f"{total:.3f}", args.out])
    print("wrote", args.out)


if __name__ == "__main__":
    main()
