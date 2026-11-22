"""~13-second style sample: isometric, character-driven explainer (Chinese narration).

Story: the baseline clears the small training room, gets lost in an unseen 8x8 room;
an LSTM memory lets it remember what it saw; wiping the memory makes it spin again.
Agent motion comes from real replays in artifacts/videos/traces (see export_video_traces.py).

    python docs/slides/video/style_sample.py            # render mp4
    python docs/slides/video/style_sample.py --stills   # key frames only
"""

import argparse
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import skia

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from make_intro_video import Episode, back_out, clamp, ease_in_out, ease_out  # noqa: E402

ROOT = HERE.parents[2]
OUT = ROOT / "artifacts" / "videos"
BUILD = OUT / "build_sample"
W, H, FPS = 1920, 1080, 30
TW = 185  # iso tile width at zoom 1

# ----------------------------------------------------------------------------- palette
P = {
    "bg_top": "#1D2550", "bg_bot": "#3A2459",
    "tile": "#F7EEDD", "tile2": "#F0E4CE", "slab": "#C9B79B", "slab2": "#A8977E",
    "fog": "#2B3160", "mem": "#7DE0F0",
    "wall_top": "#6F7FB0", "wall_l": "#525F92", "wall_r": "#414C7C",
    "door": "#FFB547", "door_dark": "#C97A16", "key": "#FFD23F",
    "goal": "#3FCB8B", "agent": "#FF6B6B", "agent_hi": "#FF9C8F", "agent_lo": "#E04F5B",
    "white": "#FFFFFF", "ink": "#1B1F3B", "red": "#FF5468", "green": "#3FCB8B",
    "cyan": "#7DE0F0", "yellow": "#FFD23F", "text": "#FFFFFF",
}


def C(name, a=1.0):
    h = P.get(name, name).lstrip("#")
    return skia.Color(int(h[:2], 16), int(h[2:4], 16), int(h[4:], 16), max(0, min(255, int(255 * a))))


def mix(c1, c2, f):
    a = [int(P.get(c1, c1).lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(P.get(c2, c2).lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{int(x + (y - x) * f):02X}" for x, y in zip(a, b))


FM = skia.FontMgr()
_F = {}


def font(size, family="PingFang SC", weight=600):
    k = (size, family, weight)
    if k not in _F:
        tf = FM.matchFamilyStyle(family, skia.FontStyle(weight, 5, skia.FontStyle.kUpright_Slant))
        _F[k] = skia.Font(tf, size)
    return _F[k]


def text(c, s, x, y, size, color="text", a=1.0, family="PingFang SC", weight=600, align="center"):
    f = font(size, family, weight)
    w = f.measureText(s)
    x -= w / 2 if align == "center" else (w if align == "right" else 0)
    c.drawString(s, x, y, f, skia.Paint(AntiAlias=True, Color=C(color, a)))
    return w


def pt(color, a=1.0, stroke=None):
    p = skia.Paint(AntiAlias=True, Color=C(color, a))
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        p.setStrokeCap(skia.Paint.kRound_Cap)
        p.setStrokeJoin(skia.Paint.kRound_Join)
    return p


def poly(c, pts, paint):
    path = skia.Path()
    path.moveTo(*pts[0])
    for q in pts[1:]:
        path.lineTo(*q)
    path.close()
    c.drawPath(path, paint)


def seg(t, t0, t1):
    return clamp((t - t0) / max(1e-6, t1 - t0))


# ----------------------------------------------------------------------------- camera
class Cam:
    x = y = 3.0
    zoom = 1.0
    sx = W / 2
    sy = H / 2 - 30


CAM = Cam()


def iso(x, y, z=0.0):
    s = CAM.zoom
    dx, dy = x - CAM.x, y - CAM.y
    return (CAM.sx + (dx - dy) * TW / 2 * s, CAM.sy + (dx + dy) * TW / 4 * s - z * TW * 0.5 * s)


# ----------------------------------------------------------------------------- timeline
# Narration (Tingting): starts chosen so scenes land under the right sentence.
LINES = [
    (0.30, "在训练用的小房间里，基线轻松过关。"),
    (3.70, "换到没见过的大房间，它却在门口反复开关门。"),
    (7.75, "装上记忆，它记得钥匙和门在哪。"),
    (10.45, "记忆一擦掉，马上原地打转。"),
]
END = 13.7


class Clip:
    def __init__(self, name, keys):
        self.ep = Episode(name)
        self.keys = keys  # [(time, step)] piecewise linear

    def u(self, t):
        ks = self.keys
        if t <= ks[0][0]:
            return 0.0
        for (t0, s0), (t1, s1) in zip(ks, ks[1:]):
            if t <= t1:
                return s0 + (s1 - s0) * (t - t0) / (t1 - t0)
        return float(min(ks[-1][1], self.ep.steps))

    def time_of(self, step):
        for (t0, s0), (t1, s1) in zip(self.keys, self.keys[1:]):
            if s0 <= step <= s1 and s1 > s0:
                return t0 + (t1 - t0) * (step - s0) / (s1 - s0)
        return None


A = Clip("task_baseline_6x6", [(0.35, 0), (2.55, 12)])
Cb = Clip("baseline_8x8_fail", [(4.15, 0), (5.35, 6), (6.75, 14), (7.15, 640)])
E = Clip("lstm_8x8_normal", [(8.15, 0), (10.15, 18)])
F = Clip("lstm_8x8_wiped", [(11.0, 0), (11.9, 6), (12.75, 12), (13.05, 640)])

STAMPS = [  # time, number, label, ok
    (2.6, "91%", "训练房间 6×6", True),
    (7.15, "48%", "陌生房间 8×8", False),
    (13.05, "18%", "擦掉记忆后 8×8", False),
]


def phase(t):
    if t < 3.0:
        return "A"
    if t < 4.05:
        return "B"
    if t < 7.6:
        return "C"
    if t < 8.1:
        return "D"
    if t < 10.4:
        return "E"
    return "F"


# ----------------------------------------------------------------------------- world drawing
def world_state(clip, t):
    ep = clip.ep
    u = clip.u(t)
    k = min(int(u), ep.steps)
    frac = u - k if k < ep.steps else 0.0
    cur, nxt = ep.states[k], ep.states[min(k + 1, ep.steps)]
    e = ease_in_out(frac)
    px = cur[0][0] + (nxt[0][0] - cur[0][0]) * e
    py = cur[0][1] + (nxt[0][1] - cur[0][1]) * e
    a0, a1 = cur[1] * math.pi / 2, nxt[1] * math.pi / 2
    d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    moving = cur[0] != nxt[0]
    disc = nxt if frac >= 0.5 else cur
    door_open = lambda s: 1.0 if s[4] == 0 else 0.0
    door = door_open(cur) + (door_open(nxt) - door_open(cur)) * ease_out(frac * 1.6)
    return {"u": u, "x": px, "y": py, "ang": a0 + d * e, "hop": 0.18 * math.sin(math.pi * frac) if moving else 0.0,
            "turn": abs(d) * math.sin(math.pi * frac), "carry": disc[2], "key": disc[3], "door": door,
            "locked": disc[4] == 2, "view": ep.view(disc[0], disc[1]) if True else set(), "pos": disc[0],
            "dir": disc[1]}


def tile_top(c, i, j, z, color, a=1.0, inset=0.035):
    pts = [iso(i + inset, j + inset, z), iso(i + 1 - inset, j + inset, z),
           iso(i + 1 - inset, j + 1 - inset, z), iso(i + inset, j + 1 - inset, z)]
    poly(c, pts, pt(color, a))


def block(c, i, j, z0, h, top, left, right, a=1.0):
    poly(c, [iso(i, j + 1, z0), iso(i + 1, j + 1, z0), iso(i + 1, j + 1, z0 + h), iso(i, j + 1, z0 + h)], pt(left, a))
    poly(c, [iso(i + 1, j, z0), iso(i + 1, j + 1, z0), iso(i + 1, j + 1, z0 + h), iso(i + 1, j, z0 + h)], pt(right, a))
    poly(c, [iso(i, j, z0 + h), iso(i + 1, j, z0 + h), iso(i + 1, j + 1, z0 + h), iso(i, j + 1, z0 + h)], pt(top, a))


def key_sprite(c, x, y, s, a=1.0, spin=1.0):
    c.save()
    c.translate(x, y)
    c.scale(max(0.25, abs(spin)), 1)
    p = pt("key", a)
    c.drawCircle(-0.25 * s, 0, 0.22 * s, p)
    c.drawCircle(-0.25 * s, 0, 0.09 * s, pt("#8A6200", a))
    c.drawRoundRect(skia.Rect.MakeXYWH(-0.06 * s, -0.065 * s, 0.62 * s, 0.13 * s), 4, 4, p)
    c.drawRect(skia.Rect.MakeXYWH(0.36 * s, 0, 0.09 * s, 0.2 * s), p)
    c.drawRect(skia.Rect.MakeXYWH(0.18 * s, 0, 0.09 * s, 0.14 * s), p)
    c.restore()


def shadow(c, x, y, rx, ry, a=0.25):
    c.drawOval(skia.Rect.MakeXYWH(x - rx, y - ry, 2 * rx, 2 * ry), pt("#000000", a))


def draw_door(c, ep, st, fog, a, t):
    i, j = ep.door
    along_y = (i, j - 1) in ep.walls or (i, j + 1) in ep.walls
    th = st["door"] * math.pi / 2 * 0.92
    hgt = 0.62
    if along_y:
        hx, hy = i + 0.5, j + 0.06
        fx, fy = hx + math.sin(th) * 0.88, hy + math.cos(th) * 0.88
    else:
        hx, hy = i + 0.06, j + 0.5
        fx, fy = hx + math.cos(th) * 0.88, hy + math.sin(th) * 0.88
    quad = [iso(hx, hy, 0), iso(fx, fy, 0), iso(fx, fy, hgt), iso(hx, hy, hgt)]
    col = mix("door", "fog", fog * 0.55)
    poly(c, quad, pt(col, a))
    poly(c, quad, pt(mix("door_dark", "fog", fog * 0.55), a, 4 * CAM.zoom))
    if st["locked"]:
        mx, my = iso((hx + fx) / 2, (hy + fy) / 2, hgt * 0.55)
        c.drawCircle(mx, my, 7 * CAM.zoom, pt("#5A3300", a))
        c.drawRect(skia.Rect.MakeXYWH(mx - 3 * CAM.zoom, my, 6 * CAM.zoom, 13 * CAM.zoom), pt("#5A3300", a))


def draw_goal(c, ep, fog, a, t):
    i, j = ep.goal
    bx, by = iso(i + 0.5, j + 0.5, 0)
    tx, ty = iso(i + 0.5, j + 0.5, 1.05)
    c.drawLine(bx, by, tx, ty, pt(mix("#EDEDF5", "fog", fog * 0.5), a, 5 * CAM.zoom))
    s = CAM.zoom
    path = skia.Path()
    path.moveTo(tx, ty)
    for k in range(9):
        q = k / 8
        path.lineTo(tx + 62 * s * q, ty + 6 * s * math.sin(t * 7 + q * 4) * q + 2)
    for k in range(8, -1, -1):
        q = k / 8
        path.lineTo(tx + 62 * s * q, ty + 36 * s + 6 * s * math.sin(t * 7 + q * 4) * q - 14 * s * q)
    path.close()
    c.drawPath(path, pt(mix("goal", "fog", fog * 0.5), a))


def draw_agent(c, st, a=1.0, scale=1.0, mood="normal", t=0.0, brain=None, brain_pop=1.0):
    x, y = st["x"] + 0.5, st["y"] + 0.5
    s = CAM.zoom * scale
    r = 0.23 * TW * s
    gx, gy = iso(x, y, 0)
    shadow(c, gx, gy, r * 1.1, r * 0.5, 0.28 * a)
    z = 0.34 + st["hop"]
    cx, cy = iso(x, y, z)
    squash = 1 + 0.08 * st["turn"]
    dx, dy = math.cos(st["ang"]), math.sin(st["ang"])
    ux, uy = dx - dy, (dx + dy) / 2
    n = math.hypot(ux, uy) or 1
    ux, uy = ux / n, uy / n
    # beak shows heading even from behind
    bx, by = cx + ux * r * 1.08, cy + uy * r * 0.7 + r * 0.25
    poly(c, [(bx + ux * r * 0.38, by + uy * r * 0.22), (bx - uy * r * 0.32, by + ux * r * 0.2),
             (bx + uy * r * 0.32, by - ux * r * 0.2)], pt("agent_lo", a))
    # antenna
    ax, ay = cx - ux * r * 0.2, cy - r * 1.0
    wob = math.sin(t * 9) * 0.2 + st["turn"] * 0.6
    tipx, tipy = ax + math.sin(wob) * r * 0.55, ay - r * 0.55
    c.drawLine(ax, ay + r * 0.2, tipx, tipy, pt("agent_lo", a, 4 * s))
    c.drawCircle(tipx, tipy, r * 0.17, pt("yellow", a))
    # body
    p = skia.Paint(AntiAlias=True)
    p.setShader(skia.GradientShader.MakeRadial((cx - r * 0.35, cy - r * 0.45), r * 1.5,
                                               [C("agent_hi", a), C("agent", a), C("agent_lo", a)], [0, 0.55, 1]))
    c.drawOval(skia.Rect.MakeXYWH(cx - r * squash, cy - r / squash, 2 * r * squash, 2 * r / squash), p)
    # face (hidden when facing away)
    if uy > -0.35:
        fx, fy = cx + ux * r * 0.38, cy + uy * r * 0.3 - r * 0.05
        px_, py_ = -uy, ux
        for side in (-1, 1):
            ex, ey = fx + px_ * side * r * 0.32, fy + py_ * side * r * 0.18
            if mood == "happy":
                arc = skia.Path()
                arc.addArc(skia.Rect.MakeXYWH(ex - r * 0.16, ey - r * 0.08, r * 0.32, r * 0.3), 200, 140)
                c.drawPath(arc, pt("ink", a, 4.5 * s))
            elif mood == "dizzy":
                c.drawCircle(ex, ey, r * 0.2, pt("white", a))
                sp = skia.Path()
                for k in range(26):
                    th = t * 10 * side + k * 0.5
                    rr = r * 0.015 * k * 0.6
                    (sp.moveTo if k == 0 else sp.lineTo)(ex + rr * math.cos(th), ey + rr * math.sin(th))
                c.drawPath(sp, pt("ink", a, 2.6 * s))
            else:
                blink = 0.15 if (t % 2.7) < 0.09 else 1.0
                c.drawOval(skia.Rect.MakeXYWH(ex - r * 0.17, ey - r * 0.21 * blink, r * 0.34, r * 0.42 * blink),
                           pt("white", a))
                c.drawCircle(ex + ux * r * 0.07, ey + uy * r * 0.06, r * 0.09 * blink, pt("ink", a))
    if st["carry"]:
        key_sprite(c, cx + r * 0.95, cy + r * 0.15 + math.sin(t * 6) * 3, r * 0.9, a, 1)
    if brain:
        pop_ = back_out(brain_pop)
        bw = text_width(brain, 26) + 34
        bx0, by0 = cx - bw / 2, cy - r * 3.25
        c.save()
        c.translate(cx, by0 + 22)
        c.scale(pop_, pop_)
        c.translate(-cx, -(by0 + 22))
        rr = skia.Rect.MakeXYWH(bx0, by0, bw, 44)
        c.drawRoundRect(rr, 22, 22, pt("ink", 0.85 * a))
        c.drawRoundRect(rr, 22, 22, pt("cyan" if "LSTM" in brain else "white", 0.9 * a, 2.5))
        text(c, brain, cx, by0 + 31, 26, "white", a, "Avenir Next", 700)
        c.restore()
    return cx, cy, r


def text_width(s, size, family="Avenir Next", weight=700):
    return font(size, family, weight).measureText(s)


def draw_world(c, ep, st, t, *, rise=None, sink=None, memory=None, a=1.0, mood="normal", brain=None,
               brain_pop=1.0, agent_scale=1.0, agent_alpha=1.0, show_agent=True):
    n = ep.n
    view = st["view"]
    anim = rise or sink

    def tile_anim(i, j):
        if anim is None:
            return 0.0, 1.0
        dist = math.hypot(i - n / 2 + 0.5, j - n / 2 + 0.5)
        q = clamp(anim - dist * 0.05)
        if rise is not None:
            e = back_out(clamp(q / 0.6))
            return -(1 - e) * 2.2, clamp(q * 3)
        e = ease_in_out(clamp(q / 0.6))
        return -e * 2.5, 1 - clamp(q * 1.8)

    def fog_of(i, j):
        if (i, j) in view:
            return 0.0
        return 1.0 - 0.75 * (memory.get((i, j), 0.0) if memory else 0.0)

    # slab under the room
    dz, al = tile_anim(n - 1, n - 1)
    if anim is None or al > 0.02:
        za = (dz if anim is not None else 0.0)
        poly(c, [iso(0, n, za), iso(n, n, za), iso(n, n, za - 0.35), iso(0, n, za - 0.35)], pt("slab", a * al))
        poly(c, [iso(n, 0, za), iso(n, n, za), iso(n, n, za - 0.35), iso(n, 0, za - 0.35)], pt("slab2", a * al))
    # floors
    for i in range(n):
        for j in range(n):
            if (i, j) in ep.walls:
                continue
            dz, al = tile_anim(i, j)
            f = fog_of(i, j)
            base = "goal" if (i, j) == ep.goal else ("tile" if (i + j) % 2 else "tile2")
            colr = mix(base, "fog", f * 0.78)
            if memory and (i, j) not in view and memory.get((i, j), 0) > 0:
                colr = mix(colr, "mem", 0.35 * memory[(i, j)])
            tile_top(c, i, j, dz, colr, a * al)
    # depth-sorted objects
    items = []
    for (i, j) in ep.walls:
        items.append((i + j + 1.0, "wall", (i, j)))
    if ep.door:
        items.append((ep.door[0] + ep.door[1] + 1.0, "door", None))
    if st["key"]:
        items.append((st["key"][0] + st["key"][1] + 1.0, "key", st["key"]))
    if ep.goal:
        items.append((ep.goal[0] + ep.goal[1] + 1.0, "goal", None))
    if show_agent:
        items.append((st["x"] + st["y"] + 1.05, "agent", None))
    items.sort(key=lambda q: q[0])
    head = None
    for _, kind, data in items:
        if kind == "wall":
            i, j = data
            dz, al = tile_anim(i, j)
            f = fog_of(i, j) * 0.8
            h = 0.22 if (i == n - 1 or j == n - 1) else 0.42
            block(c, i, j, dz, h, mix("wall_top", "fog", f * 0.6), mix("wall_l", "fog", f * 0.6),
                  mix("wall_r", "fog", f * 0.6), a * al)
        elif kind == "door":
            dz, al = tile_anim(*ep.door)
            if al > 0.5:
                draw_door(c, ep, st, fog_of(*ep.door), a * al, t)
        elif kind == "key":
            i, j = data
            dz, al = tile_anim(i, j)
            kx, ky = iso(i + 0.5, j + 0.5, dz + 0.42 + 0.06 * math.sin(t * 3.2))
            gx, gy = iso(i + 0.5, j + 0.5, dz)
            shadow(c, gx, gy, 24 * CAM.zoom, 10 * CAM.zoom, 0.2 * a * al)
            key_sprite(c, kx, ky, 58 * CAM.zoom, a * al, math.cos(t * 2.4))
        elif kind == "goal":
            dz, al = tile_anim(*ep.goal)
            if al > 0.5:
                draw_goal(c, ep, fog_of(*ep.goal), a * al, t)
        elif kind == "agent":
            head = draw_agent(c, st, a * agent_alpha, agent_scale, mood, t, brain, brain_pop)
    return head


# ----------------------------------------------------------------------------- overlays
def stamp(c, t, t0, number, label, ok, x=1610, y=225):
    if t < t0:
        return 0.0
    q = clamp((t - t0) / 0.28)
    s = 2.3 - 1.3 * ease_out(q)
    out = clamp((t - (t0 + 1.25)) / 0.3) if number != "18%" else 0.0
    a = clamp(q * 2) * (1 - out)
    c.save()
    c.translate(x + out * 500, y - out * 120)
    c.rotate(-8 + out * 25)
    c.scale(s, s)
    colr = "green" if ok else "red"
    rr = skia.Rect.MakeXYWH(-200, -95, 400, 190)
    c.drawRoundRect(rr, 26, 26, pt("ink", 0.55 * a))
    c.drawRoundRect(rr, 26, 26, pt(colr, a, 9))
    text(c, number, 0, 38, 118, colr, a, "Avenir Next", 900)
    text(c, label, 0, 80, 30, "white", a, "PingFang SC", 600)
    c.restore()
    # dust burst
    if q >= 1:
        for k in range(14):
            th = k / 14 * 2 * math.pi
            life = clamp((t - t0 - 0.28) / 0.5)
            if 0 < life < 1:
                d = 230 + 120 * ease_out(life)
                c.drawCircle(x + math.cos(th) * d, y + math.sin(th) * d * 0.55, 9 * (1 - life),
                             pt("white", 0.6 * (1 - life)))
    return clamp((t - t0) / 0.15) * (1 - clamp((t - t0 - 0.15) / 0.25))  # shake amount


def caption(c, t):
    for k, (t0, s) in enumerate(LINES):
        t1 = LINES[k + 1][0] - 0.05 if k + 1 < len(LINES) else END
        if t0 - 0.1 <= t < t1:
            a = clamp((t - t0 + 0.1) / 0.2) * clamp((t1 - t) / 0.15)
            w = font(46).measureText(s)
            rr = skia.Rect.MakeXYWH(W / 2 - w / 2 - 34, 958, w + 68, 78)
            c.drawRoundRect(rr, 39, 39, pt("ink", 0.62 * a))
            text(c, s, W / 2, 1013, 46, "white", a)


def title_tag(c, t):
    if t < 7.65:
        label, color, t0 = "基线  CNN + PPO", "white", 0.0
    else:
        label, color, t0 = "加入记忆  LSTM", "cyan", 7.65
    q = ease_out(seg(t, t0, t0 + 0.4))
    x = 70 - (1 - q) * 60
    w = text_width(label, 34, "PingFang SC", 700) + 50
    rr = skia.Rect.MakeXYWH(x, 52, w, 64)
    c.drawRoundRect(rr, 32, 32, pt("ink", 0.5 * q))
    c.drawRoundRect(rr, 32, 32, pt(color, 0.9 * q, 3))
    text(c, label, x + 25, 97, 34, color, q, "PingFang SC", 700, "left")


def step_counter(c, t, clip, ff_from):
    u = clip.u(t)
    a = 1.0
    timeout = u >= clip.ep.steps and not clip.ep.success
    colr = "red" if timeout else "white"
    s = f"步数 {int(u)}"
    w = text_width(s, 30, "PingFang SC", 600) + 44
    rr = skia.Rect.MakeXYWH(70, 132, w, 52)
    c.drawRoundRect(rr, 26, 26, pt("ink", 0.45 * a))
    text(c, s, 92, 168, 30, colr, a, "PingFang SC", 600, "left")
    if ff_from is not None and t > ff_from and not u >= clip.ep.steps:
        for k in range(2):
            x0 = 70 + w + 20 + k * 22
            poly(c, [(x0, 142), (x0 + 20, 158), (x0, 174)], pt("yellow", 0.95))
    if timeout:
        text(c, "超时", 70 + w + 20, 168, 30, "red", 1, "PingFang SC", 700, "left")


def bubble(c, head, icons, t, wipe=0.0):
    if head is None:
        return
    cx, cy, r = head
    bx, by = cx + r * 4.4, cy - r * 1.9
    a = clamp(len(icons) * 3) * (1 - wipe)
    if a <= 0:
        return
    for k, (dx, dy, rr) in enumerate(((1.35, -0.55, 0.16), (2.2, -1.0, 0.24))):
        c.drawCircle(cx + r * dx, cy + r * dy, r * rr, pt("white", 0.92 * a))
    path = skia.Path()
    for ox, oy, rad in ((-60, 0, 52), (0, -22, 60), (62, 0, 52), (0, 26, 48), (-30, 18, 44), (34, 20, 44)):
        path.addCircle(bx + ox, by + oy, rad)
    c.drawPath(path, pt("white", 0.95 * a))
    for k, (kind, t0) in enumerate(icons):
        q = back_out(clamp((t - t0) / 0.35))
        ix, iy = bx - 45 + k * 90, by
        c.save()
        c.translate(ix, iy)
        c.scale(q, q)
        if kind == "key":
            key_sprite(c, 0, 0, 62, a, 1)
        else:
            rr = skia.Rect.MakeXYWH(-24, -32, 48, 64)
            c.drawRoundRect(rr, 6, 6, pt("door", a))
            c.drawRoundRect(rr, 6, 6, pt("door_dark", a, 4))
            c.drawCircle(12, 2, 5, pt("door_dark", a))
        c.restore()


def eraser(c, t, t0, t1):
    q = seg(t, t0, t1)
    if q <= 0 or q >= 1:
        return None
    x = -200 + (W + 400) * ease_in_out(q)
    y = 430 + math.sin(q * 18) * 40
    c.save()
    c.translate(x, y)
    c.rotate(-28)
    c.drawRoundRect(skia.Rect.MakeXYWH(-110, -55, 220, 110), 22, 22, pt("#FF9EC4"))
    c.drawRect(skia.Rect.MakeXYWH(10, -55, 55, 110), pt("#5C7CFA"))
    c.drawRoundRect(skia.Rect.MakeXYWH(-110, -55, 220, 110), 22, 22, pt("ink", 0.5, 4))
    c.restore()
    for k in range(10):
        ph = (q * 6 + k * 0.37) % 1
        c.drawCircle(x - 140 - ph * 200, y + 60 + math.sin(k * 3.1) * 50 + ph * 40, 8 * (1 - ph),
                     pt("white", 0.7 * (1 - ph)))
    return x


def background(c, t):
    p = skia.Paint()
    p.setShader(skia.GradientShader.MakeLinear([(0, 0), (0, H)], [C("bg_top"), C("bg_bot")]))
    c.drawRect(skia.Rect.MakeWH(W, H), p)
    rng = np.random.default_rng(7)
    for k in range(26):
        x0, y0, r, sp = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(4, 16), rng.uniform(8, 25)
        y = (y0 - t * sp) % H
        c.drawCircle(x0 + math.sin(t * 0.5 + k) * 20, y, r, pt("white", 0.05))
    v = skia.Paint()
    v.setShader(skia.GradientShader.MakeRadial((W / 2, H / 2), W * 0.75, [C("#000000", 0), C("#000000", 0.4)],
                                               [0.55, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), v)


def sparkles(c, x, y, t, t0, color="yellow", n=10, dist=110):
    life = clamp((t - t0) / 0.6)
    if 0 < life < 1:
        for k in range(n):
            th = k / n * 2 * math.pi + 0.3
            d = dist * ease_out(life)
            sx, sy = x + math.cos(th) * d, y + math.sin(th) * d * 0.7 - 40 * life
            s = 12 * (1 - life)
            poly(c, [(sx, sy - s), (sx + s * 0.35, sy), (sx, sy + s), (sx - s * 0.35, sy)], pt(color, 1 - life))


# ----------------------------------------------------------------------------- frame
def seen_cells(clip, t):
    """Cells the agent has seen so far (for the memory glow) with the time each was first seen."""
    ep = clip.ep
    u = clip.u(t)
    first = {}
    for k in range(min(int(u), ep.steps) + 1):
        pos, dr = ep.states[k][0], ep.states[k][1]
        for cell in ep.view(pos, dr):
            if 0 <= cell[0] < ep.n and 0 <= cell[1] < ep.n and cell not in first:
                first[cell] = clip.time_of(k) or 0
    return first


# camera keyframes: (time, centre x, centre y, zoom); eased between neighbours
CAMERA = [(0.0, 3.0, 3.0, 1.22), (3.0, 3.0, 3.0, 1.22), (4.0, 4.0, 4.0, 1.0), (4.4, 4.0, 4.0, 1.0),
          (5.3, 2.7, 3.1, 1.28), (7.55, 2.7, 3.1, 1.28), (8.2, 4.0, 4.0, 1.0), (10.9, 4.0, 4.0, 1.0),
          (11.6, 2.7, 3.1, 1.32), (END, 2.6, 3.0, 1.36)]


def camera(t):
    for (t0, x0, y0, z0), (t1, x1, y1, z1) in zip(CAMERA, CAMERA[1:]):
        if t <= t1:
            e = ease_in_out(seg(t, t0, t1))
            return x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, z0 + (z1 - z0) * e
    return CAMERA[-1][1:]


def render(c, t):
    background(c, t)
    ph = phase(t)
    shake = 0.0
    # camera: 6x6 room zoomed in, then 8x8
    CAM.x, CAM.y, CAM.zoom = camera(t)
    for t0, *_ in STAMPS:
        if t0 <= t < t0 + 0.4:
            shake = max(shake, 1 - (t - t0) / 0.4)
    c.save()
    c.translate(math.sin(t * 90) * 14 * shake, math.cos(t * 77) * 10 * shake)
    head, clip, mood, brain, bpop = None, None, "normal", "CNN", 1.0
    if ph in ("A", "B") and t < 3.6:
        clip = A
        st = world_state(A, t)
        sink = seg(t, 3.0, 3.6) * 1.3 if t >= 3.0 else None
        done = t > A.keys[-1][0]
        mood = "happy" if done else "normal"
        ag = 1 - seg(t, 2.85, 3.05)
        head = draw_world(c, A.ep, st, t, sink=sink, mood=mood, brain="CNN", agent_alpha=ag,
                          agent_scale=1 - 0.6 * seg(t, 2.85, 3.05))
        kt = A.time_of(A.ep.key_step)
        if head and kt:
            sparkles(c, head[0], head[1], t, kt)
        if done and head:
            sparkles(c, head[0], head[1] - 30, t, A.keys[-1][0], "green", 14, 150)
    if ph in ("B", "C", "D") and t >= 3.35:
        clip = Cb
        st = world_state(Cb, t)
        rise = seg(t, 3.35, 4.1) * 1.4 if t < 4.15 else None
        u = st["u"]
        mood = "dizzy" if u > 8 else "normal"
        pop_in = seg(t, 3.95, 4.2)
        out = seg(t, 7.6, 7.85)
        head = draw_world(c, Cb.ep, st, t, rise=rise, mood=mood, brain="CNN", agent_scale=0.4 + 0.6 * back_out(pop_in)
                          * (1 - out), agent_alpha=clamp(pop_in * 3) * (1 - out), show_agent=t >= 3.95)
        kt = Cb.time_of(Cb.ep.key_step)
        if head and kt:
            sparkles(c, head[0], head[1], t, kt)
        if head and 8 < u < Cb.ep.steps:
            text(c, "?", head[0] + 50, head[1] - 110 + math.sin(t * 8) * 8, 64, "yellow", 1, "Avenir Next", 900)
    if ph in ("D", "E") and t >= 7.85:
        clip = E
        st = world_state(E, t)
        first = seen_cells(E, t)
        memory = {cell: clamp((t - t0) / 0.4) for cell, t0 in first.items()}
        done = t > E.keys[-1][0]
        pop_in = seg(t, 7.85, 8.1)
        head = draw_world(c, E.ep, st, t, memory=memory, mood="happy" if done else "normal", brain="CNN + LSTM",
                          brain_pop=seg(t, 7.8, 8.15), agent_scale=0.4 + 0.6 * back_out(pop_in),
                          agent_alpha=clamp(pop_in * 3))
        icons = [(kind, first[cell]) for kind, cell in (("key", E.ep.key), ("door", E.ep.door)) if cell in first]
        bubble(c, head, icons, t)
        kt = E.time_of(E.ep.key_step)
        if head and kt:
            sparkles(c, head[0], head[1], t, kt)
        if done and head:
            sparkles(c, head[0], head[1] - 30, t, E.keys[-1][0], "green", 14, 150)
    if ph == "F":
        # memory from the successful run is wiped by the eraser, then the wiped replay starts
        first = seen_cells(E, 10.2)
        wipe_x = -200 + (W + 400) * ease_in_out(seg(t, 10.45, 11.15))
        memory = {}
        for cell, _ in first.items():
            sx, _y = iso(cell[0] + 0.5, cell[1] + 0.5)
            memory[cell] = 0.0 if sx < wipe_x - 100 else 1.0
        if t < 10.95:
            clip = E
            st = world_state(E, t)
            out = seg(t, 10.75, 10.95)
            head = draw_world(c, E.ep, st, t, memory=memory, mood="happy", brain="CNN + LSTM",
                              agent_scale=1 - 0.6 * out, agent_alpha=1 - out)
            icons = [(kind, 0) for kind in ("key", "door")]
            bubble(c, head, icons, t, wipe=seg(t, 10.55, 10.8))
        else:
            clip = F
            st = world_state(F, t)
            u = st["u"]
            pop_in = seg(t, 10.95, 11.15)
            head = draw_world(c, F.ep, st, t, mood="dizzy" if u > 7 else "normal", brain="CNN + LSTM",
                              agent_scale=0.4 + 0.6 * back_out(pop_in), agent_alpha=clamp(pop_in * 3))
            kt = F.time_of(F.ep.key_step)
            if head and kt:
                sparkles(c, head[0], head[1], t, kt)
            if head and 7 < u < F.ep.steps:
                text(c, "?", head[0] + 50, head[1] - 110 + math.sin(t * 8) * 8, 64, "yellow", 1, "Avenir Next", 900)
    c.restore()
    if ph == "F":
        eraser(c, t, 10.45, 11.15)
    for t0, num, label, ok in STAMPS:
        stamp(c, t, t0, num, label, ok)
    title_tag(c, t)
    if clip is not None and t >= 0.2 and not (3.0 <= t < 4.1) and not (7.6 <= t < 8.15) and not (10.75 <= t < 11.0):
        ff = {id(Cb): 6.75, id(F): 12.75}.get(id(clip))
        step_counter(c, t, clip, ff)
    caption(c, t)


# ----------------------------------------------------------------------------- audio
SR = 48000


def tone(freq, dur, decay=8.0, amp=0.5, kind="sine", sweep=0.0):
    t = np.arange(int(dur * SR)) / SR
    f = freq * (1 + sweep * t / dur)
    phase = 2 * np.pi * np.cumsum(f) / SR
    w = np.sin(phase) if kind == "sine" else np.sign(np.sin(phase)) * 0.5 + np.sin(phase) * 0.5
    return amp * w * np.exp(-t * decay) * np.minimum(1, t / 0.004)


def layer(*sigs):
    out = np.zeros(max(len(x) for x in sigs))
    for x in sigs:
        out[: len(x)] += x
    return out


def noise(dur, decay=20.0, amp=0.4, lowpass=0.2):
    n = np.random.default_rng(1).standard_normal(int(dur * SR))
    out = np.zeros_like(n)
    for i in range(1, len(n)):
        out[i] = out[i - 1] + lowpass * (n[i] - out[i - 1])
    t = np.arange(len(n)) / SR
    return amp * out * np.exp(-t * decay)


def sfx_track():
    y = np.zeros(int(END * SR) + SR)

    def add(t0, sig, gain=1.0):
        i = int(t0 * SR)
        y[i:i + len(sig)] += gain * sig[: len(y) - i]

    ding = layer(tone(1568, 0.6, 7, 0.35), tone(2349, 0.5, 9, 0.18))
    click = layer(noise(0.06, 60, 0.9, 0.5), tone(700, 0.05, 50, 0.2))
    chime = sum(tone(f, 0.7, 5, 0.18) * 1.0 for f in (1047, 1319, 1568))
    thump = layer(tone(70, 0.45, 9, 0.9), noise(0.25, 18, 0.5, 0.08))
    buzz = tone(110, 0.4, 5, 0.22, "square")
    whoosh = noise(0.7, 3, 0.6, 0.04) * np.hanning(int(0.7 * SR))
    pop = tone(500, 0.18, 14, 0.4, sweep=1.5)
    for clip in (A, Cb, E, F):
        kt = clip.time_of(clip.ep.key_step)
        if kt:
            add(kt, ding)
        last = -1
        for k in range(1, clip.ep.steps + 1):
            if clip.ep.states[k][4] != clip.ep.states[k - 1][4]:
                tk = clip.time_of(k)
                if tk is not None and tk - last > 0.12:
                    add(tk, click, 0.8)
                    last = tk
    add(A.keys[-1][0], chime)
    add(E.keys[-1][0], chime)
    for t0, num, _, ok in STAMPS:
        add(t0 + 0.2, thump)
        if not ok:
            add(t0 + 0.2, buzz)
    add(3.0, whoosh, 0.8)
    add(7.6, whoosh, 0.6)
    add(10.45, whoosh, 0.9)
    add(7.8, pop)
    add(3.95, pop, 0.6)
    add(8.0, pop, 0.5)
    add(10.98, pop, 0.5)
    return y


def music_track():
    n = int(END * SR) + SR
    t = np.arange(n) / SR
    beat = 60 / 116
    y = np.zeros(n)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    prog = [[62, 66, 69], [59, 62, 66], [55, 59, 62], [57, 61, 64]]
    for b in range(int(END / beat) + 2):
        t0 = b * beat
        i = int(t0 * SR)
        if i >= n:
            break
        ch = prog[(b // 4) % 4]
        kick = tone(55, 0.3, 14, 0.5, sweep=-0.4)
        y[i:i + len(kick)] += kick[: n - i]
        for k in range(2):
            j = int((t0 + k * beat / 2) * SR)
            note = ch[(b * 2 + k) % 3] + 12
            pl = layer(tone(hz(note), 0.35, 10, 0.12), tone(hz(note) * 2, 0.25, 14, 0.04))
            y[j:j + len(pl)] += pl[: n - j]
    pad = sum(0.03 * np.sin(2 * np.pi * hz(m - 12) * t) for m in (62, 66, 69))
    y += pad
    fade = np.minimum(1, t / 0.6) * np.clip((END + 0.3 - t) / 0.8, 0, 1)
    return y * fade


def write_wav(path, y):
    y = np.clip(y, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((y * 32767).astype(np.int16).tobytes())


def run(cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def narration():
    files = []
    for k, (t0, s) in enumerate(LINES):
        aiff, wav = BUILD / f"zh{k}.aiff", BUILD / f"zh{k}.wav"
        run(["say", "-v", "Tingting", "-r", "230", "-o", str(aiff), s])
        run(["ffmpeg", "-y", "-v", "error", "-i", str(aiff), "-af",
             "silenceremove=start_periods=1:start_threshold=-50dB,areverse,"
             "silenceremove=start_periods=1:start_threshold=-50dB,areverse", "-ar", str(SR), "-ac", "1", str(wav)])
        files.append((t0, wav))
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", action="store_true")
    args = ap.parse_args()
    BUILD.mkdir(parents=True, exist_ok=True)
    surface = skia.Surface(W, H)
    c = surface.getCanvas()
    if args.stills:
        d = OUT / "sample_stills"
        d.mkdir(parents=True, exist_ok=True)
        for t in (1.4, 2.9, 3.6, 5.0, 6.4, 7.3, 8.05, 9.4, 10.3, 10.7, 12.2, 13.3):
            c.clear(C("bg_top"))
            render(c, t)
            surface.makeImageSnapshot().save(str(d / f"t{t:05.2f}.png"), skia.kPNG)
        return
    video = BUILD / "video.mp4"
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "17",
                             "-pix_fmt", "yuv420p", str(video)], stdin=subprocess.PIPE)
    for i in range(int(END * FPS)):
        c.clear(C("bg_top"))
        render(c, i / FPS)
        proc.stdin.write(surface.makeImageSnapshot().toarray(colorType=skia.ColorType.kRGBA_8888_ColorType).tobytes())
    proc.stdin.close()
    proc.wait()
    write_wav(BUILD / "sfx.wav", sfx_track() * 0.8)
    write_wav(BUILD / "music.wav", music_track() * 0.9)
    voices = narration()
    inputs, filt = [], []
    for k, (t0, wav) in enumerate(voices):
        inputs += ["-i", str(wav)]
        ms = int(t0 * 1000)
        filt.append(f"[{k + 3}:a]adelay={ms}|{ms},volume=1.5[v{k}]")
    filt.append("".join(f"[v{k}]" for k in range(len(voices))) + f"amix=inputs={len(voices)}:normalize=0[voice]")
    filt.append("[1:a]volume=0.55[sfx]")
    filt.append("[2:a]volume=0.32[mus]")
    filt.append("[voice][sfx][mus]amix=inputs=3:normalize=0,alimiter=limit=0.95[aout]")
    out = OUT / "style_sample_zh.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(BUILD / "sfx.wav"), "-i", str(BUILD / "music.wav"),
         *inputs, "-filter_complex", ";".join(filt), "-map", "0:v", "-map", "[aout]", "-c:v", "copy", "-c:a", "aac",
         "-b:a", "192k", "-t", f"{END:.2f}", str(out)])
    print("wrote", out)


if __name__ == "__main__":
    main()
