"""~12-second ASCII-terminal style sample (2D, Chinese captions, no voice-over).

Story: the baseline clears the 6x6 training room, gets lost in an unseen 8x8 room
(toggling the door until timeout); an LSTM memory remembers key and door; wiping
the memory makes it spin again. Agent motion comes from real replays exported by
export_video_traces.py.

    python docs/slides/video/ascii_sample.py            # render mp4
    python docs/slides/video/ascii_sample.py --stills   # key frames only
"""

import argparse
import math
import random
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import skia

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from make_intro_video import Episode, clamp  # noqa: E402

ROOT = HERE.parents[2]
OUT = ROOT / "artifacts" / "videos"
BUILD = OUT / "build_ascii"
W, H, FPS = 1920, 1080, 30
FS = 28
MONO = skia.FontMgr().matchFamilyStyle("IBM Plex Mono", skia.FontStyle(500, 5, skia.FontStyle.kUpright_Slant))
MONO_B = skia.FontMgr().matchFamilyStyle("IBM Plex Mono", skia.FontStyle(700, 5, skia.FontStyle.kUpright_Slant))
CJK = skia.FontMgr().matchFamilyStyle("PingFang SC", skia.FontStyle(600, 5, skia.FontStyle.kUpright_Slant))
FONT, FONT_B, FONT_CJK = skia.Font(MONO, FS), skia.Font(MONO_B, FS), skia.Font(CJK, FS * 1.1)
CW = FONT.measureText("M")
CH = 32
COLS, ROWS = int(W // CW), int(H // CH)
X0 = (W - COLS * CW) / 2
Y0 = (H - ROWS * CH) / 2

COL = {
    "bg": "#07090D", "text": "#D6DEE8", "dim": "#3B4656", "faint": "#222A35", "wall": "#56657C",
    "wall_d": "#262F3B", "floor": "#7D8A9C", "key": "#FFD166", "door": "#F4A261", "goal": "#2EE6A6",
    "agent": "#FF6B6B", "mem": "#4CC9F0", "green": "#7CFC9A", "red": "#FF4D6D", "yellow": "#FFD166",
    "view": "#121A24", "cyan": "#4CC9F0", "orange": "#FF9F43",
}


def C(name, a=1.0):
    h = COL.get(name, name).lstrip("#")
    return skia.Color(int(h[:2], 16), int(h[2:4], 16), int(h[4:], 16), max(0, min(255, int(255 * a))))


def seg(t, t0, t1):
    return clamp((t - t0) / max(1e-6, t1 - t0))


# ----------------------------------------------------------------------------- character buffer
class Screen:
    """A COLS x ROWS character grid; each cell holds (char, colour, alpha, bold)."""

    def __init__(self):
        self.cells = {}
        self.bg = []  # (col, row, w, h, colour, alpha)
        self.cjk = []  # (col, row, text, colour, alpha)

    def put(self, col, row, s, color="text", a=1.0, bold=False):
        for k, ch in enumerate(s):
            if ch != " " and 0 <= col + k < COLS and 0 <= row < ROWS:
                self.cells[(col + k, row)] = (ch, color, a, bold)
            elif ch == " " and (col + k, row) in self.cells:
                del self.cells[(col + k, row)]

    def clear(self, col, row, w, h=1):
        for r in range(row, row + h):
            for c in range(col, col + w):
                self.cells.pop((c, r), None)

    def shade(self, col, row, w, h, color, a=1.0):
        self.bg.append((col, row, w, h, color, a))

    def text_cjk(self, col, row, s, color="text", a=1.0):
        """Chinese text: each CJK glyph takes two cells, ASCII takes one."""
        self.cjk.append((col, row, s, color, a))
        width = sum(2 if ord(ch) > 0x2E80 else 1 for ch in s)
        self.clear(col, row, width)
        return width

    def box(self, col, row, w, h, title="", color="dim", a=1.0, title_color="text"):
        self.put(col, row, "+" + "-" * (w - 2) + "+", color, a)
        for r in range(row + 1, row + h - 1):
            self.put(col, r, "|", color, a)
            self.put(col + w - 1, r, "|", color, a)
        self.put(col, row + h - 1, "+" + "-" * (w - 2) + "+", color, a)
        if title:
            self.put(col + 2, row, f" {title} ", title_color, a, True)


def cell_xy(col, row):
    return X0 + col * CW, Y0 + row * CH


def draw_screen(canvas, scr, glow_surface):
    for col, row, w, h, color, a in scr.bg:
        x, y = cell_xy(col, row)
        canvas.drawRect(skia.Rect.MakeXYWH(x, y, w * CW, h * CH), skia.Paint(Color=C(color, a)))
    gl = glow_surface.getCanvas()
    gl.clear(skia.ColorTRANSPARENT)
    for target in (gl, canvas):
        for (col, row), (ch, color, a, bold) in scr.cells.items():
            x, y = cell_xy(col, row)
            target.drawString(ch, x, y + CH * 0.74, FONT_B if bold else FONT,
                              skia.Paint(AntiAlias=True, Color=C(color, a)))
        for col, row, s, color, a in scr.cjk:
            x, y = cell_xy(col, row)
            for chx in s:
                wide = ord(chx) > 0x2E80
                f = FONT_CJK if wide else FONT
                gw = f.measureText(chx)
                slot = CW * (2 if wide else 1)
                target.drawString(chx, x + (slot - gw) / 2, y + CH * 0.76, f,
                                  skia.Paint(AntiAlias=True, Color=C(color, a)))
                x += slot
        if target is gl:
            bloom = skia.Paint(BlendMode=skia.BlendMode.kPlus)
            bloom.setImageFilter(skia.ImageFilters.Blur(7, 7))
            bloom.setAlphaf(0.55)
            canvas.drawImage(glow_surface.makeImageSnapshot(), 0, 0, skia.SamplingOptions(), bloom)


# ----------------------------------------------------------------------------- map glyphs (7 x 3 per cell)
GW, GH = 7, 3
FLOOR = ["       ", "   .   ", "       "]
WALL = ["\u2591" * 7, "\u2591" * 7, "\u2591" * 7]
KEY = [" ,-.   ", "( o )=+", " `-'   "]
DOOR_LOCKED = ["+-----+", "| [#] |", "+-----+"]
DOOR_CLOSED = ["+-----+", "|   o |", "+-----+"]
DOOR_OPEN = ["|      ", "|      ", "|      "]
GOAL = [" \\ | / ", " -[*]- ", " / | \\ "]


def agent_glyph(direction, eyes):
    e = eyes
    if direction == 0:
        return [" .--.  ", f"( {e} )>", " `--'  "]
    if direction == 2:
        return ["  .--. ", f"<( {e} )", "  `--' "]
    if direction == 3:
        return ["  /^\\  ", f" ( {e} )", "  `--' "]
    return ["  .--. ", f" ( {e} )", "  \\v/  "]


ACTIONS = ["left", "right", "forward", "pickup", "drop", "toggle", "done"]


class Clip:
    def __init__(self, name, keys):
        self.ep = Episode(name)
        self.keys = keys
        import json
        self.actions = [s["action"] for s in json.loads((ROOT / "artifacts/videos/traces" / f"{name}.json")
                                                        .read_text())["steps"]]

    def u(self, t):
        ks = self.keys
        if t <= ks[0][0]:
            return 0
        for (t0, s0), (t1, s1) in zip(ks, ks[1:]):
            if t <= t1:
                return int(s0 + (s1 - s0) * (t - t0) / (t1 - t0))
        return min(ks[-1][1], self.ep.steps)

    def time_of(self, step):
        for (t0, s0), (t1, s1) in zip(self.keys, self.keys[1:]):
            if s0 <= step <= s1 and s1 > s0:
                return t0 + (t1 - t0) * (step - s0) / (s1 - s0)
        return None


A = Clip("task_baseline_6x6", [(0.4, 0), (2.4, 12)])
B = Clip("baseline_8x8_fail", [(3.7, 0), (4.9, 6), (6.2, 16), (6.7, 640)])
E = Clip("lstm_8x8_normal", [(7.6, 0), (9.4, 18)])
F = Clip("lstm_8x8_wiped", [(10.4, 0), (11.2, 6), (11.9, 14), (12.3, 640)])
END = 13.3

MAP_COL, MAP_ROW = 4, 4
PANEL = 68

CAPTIONS = [
    (0.15, 2.8, "训练房间 6x6 —— 基线轻松过关"),
    (3.45, 7.0, "换到陌生的 8x8 —— 在门口反复开关门，直到超时"),
    (7.1, 9.8, "加入 LSTM 记忆 —— 记住看过的钥匙和门"),
    (9.9, END, "擦掉记忆 —— 立刻原地打转"),
]
STAMPS = [(2.5, "91%", "训练房间 6x6 成功率", True), (6.8, "48%", "陌生房间 8x8 成功率", False),
          (12.35, "18%", "擦掉记忆后 8x8", False)]

BIG = {
    "1": ["  #  ", " ##  ", "  #  ", "  #  ", " ### "], "4": ["#   #", "#   #", "#####", "    #", "    #"],
    "8": [" ### ", "#   #", " ### ", "#   #", " ### "], "9": [" ### ", "#   #", " ####", "    #", " ### "],
    "%": ["##  #", "## # ", "  #  ", " # ##", "#  ##"],
}


# ----------------------------------------------------------------------------- scene pieces
def map_origin(ep):
    off = (8 - ep.n) // 2
    return MAP_COL + off * GW, MAP_ROW + off * GH


def draw_map(scr, clip, t, *, memory=None, mood="normal", scramble=None, trail=True, agent=True):
    ep = clip.ep
    u = clip.u(t)
    st = ep.states[u]
    pos, dr, carrying, key, door_state = st
    view = ep.view(pos, dr)
    ox, oy = map_origin(ep)
    rnd = random.Random(int(t * 12))
    for i in range(ep.n):
        for j in range(ep.n):
            cx, cy = ox + i * GW, oy + j * GH
            seen = (i, j) in view
            if seen and (i, j) not in ep.walls:
                scr.shade(cx, cy, GW, GH, "view", 1.0)
            if (i, j) in ep.walls:
                glyph, color = WALL, "wall" if seen else "wall_d"
            elif (i, j) == ep.door:
                glyph = DOOR_LOCKED if door_state == 2 else (DOOR_OPEN if door_state == 0 else DOOR_CLOSED)
                color = "door"
            elif (i, j) == key:
                glyph, color = KEY, "key"
            elif (i, j) == ep.goal:
                glyph, color = GOAL, "goal"
            else:
                glyph, color = FLOOR, "floor"
            a = 1.0 if seen else 0.28
            if memory and not seen and memory.get((i, j), 0) > 0:
                if glyph is FLOOR:
                    glyph, color = ["       ", "   :   ", "       "], "mem"
                a = 0.28 + 0.5 * memory[(i, j)]
                if glyph is not FLOOR:
                    scr.shade(cx, cy, GW, GH, "#0B2230", 0.9 * memory[(i, j)])
            if scramble is not None:
                q = scramble(i, j)
                if q < 1:
                    if q > 0:
                        glyph = ["".join(rnd.choice("#$%&*+=:;~<>/\\") if rnd.random() < 0.6 else " "
                                         for _ in range(GW)) for _ in range(GH)]
                        color, a = "cyan", 0.8
                    else:
                        continue
            for r, line in enumerate(glyph):
                scr.put(cx, cy + r, line, color, a)
    if trail:
        for back in range(1, 6):
            k = u - back
            if k < 0:
                break
            p = ep.states[k][0]
            if p != pos:
                cx, cy = ox + p[0] * GW, oy + p[1] * GH
                scr.put(cx + 3, cy + 1, ".", "agent", 0.6 - back * 0.1)
    if agent:
        eyes = {"normal": "oo", "happy": "^^", "dizzy": "@@"}[mood]
        if mood == "normal" and (t % 2.3) < 0.1:
            eyes = "--"
        cx, cy = ox + pos[0] * GW, oy + pos[1] * GH
        scr.clear(cx, cy, GW, GH)
        for r, line in enumerate(agent_glyph(dr, eyes)):
            scr.put(cx, cy + r, line, "agent", 1.0, True)
        if carrying:
            scr.put(cx, cy + 2, "o=", "key", 1.0, True)
    return u, st


def header(scr, t, label, room, clip):
    scr.put(2, 1, "MiniGrid :: DoorKey", "green", 1.0, True)
    x = 24
    for part, color, bold in ((f"agent: {label}", "cyan" if "LSTM" in label else "text", True),
                              (f"room: {room}", "text", False)):
        scr.put(x, 1, "|", "dim")
        scr.put(x + 2, 1, part, color, 1.0, bold)
        x += len(part) + 5
    if clip is not None:
        u = clip.u(t)
        limit = 10 * clip.ep.n ** 2  # MiniGrid DoorKey max_steps
        timeout = u >= clip.ep.steps and not clip.ep.success
        scr.put(80, 1, "|", "dim")
        scr.put(82, 1, f"step {u:03d}/{limit}", "red" if timeout else "text", 1.0, timeout)
        if timeout:
            scr.put(98, 1, "TIMEOUT", "red", 1.0 if (t * 4) % 1 < 0.6 else 0.3, True)
        elif clip.keys[-1][1] > 100 and u > clip.keys[-2][1]:
            scr.put(98, 1, ">> fast-fwd", "orange", 1.0, True)
    scr.put(2, 2, "-" * (COLS - 4), "faint")


def brain(scr, t, lstm, t_ins=0.0):
    scr.box(PANEL, 4, 44, 5, "policy", "dim")
    if not lstm:
        scr.put(PANEL + 2, 6, "obs 7x7 -> CNN -> MLP -> PPO", "text")
    else:
        q = seg(t, t_ins, t_ins + 0.5)
        full = "obs 7x7 -> CNN -> LSTM -> PPO"
        n = int(len(full) * q) if q < 1 else len(full)
        s = full[:n] if q < 1 else full
        scr.put(PANEL + 2, 6, "obs 7x7 -> CNN -> ", "text")
        if n > 18:
            scr.put(PANEL + 20, 6, s[18:24], "cyan", 1.0, True)
        if n > 24:
            scr.put(PANEL + 26, 6, s[24:], "text")
        if q >= 1:
            spin = "|/-\\"[int(t * 8) % 4]
            scr.put(PANEL + 22, 7, f"({spin})", "cyan", 1.0, True)


def memory_panel(scr, t, lstm, icons=(), wipe=0.0):
    scr.box(PANEL, 10, 44, 5, "memory", "dim")
    if not lstm:
        scr.put(PANEL + 2, 12, "none  (feed-forward: sees only now)", "dim")
        return
    slots = []
    for kind, t0 in icons:
        if t >= t0:
            slots.append(kind)
    x = PANEL + 2
    for k in range(4):
        label = slots[k] if k < len(slots) else "    "
        color = {"key": "key", "door": "door"}.get(label, "dim")
        a = 1.0 - wipe if label.strip() else 0.6
        if wipe > 0 and label.strip() and random.Random(int(t * 30) + k).random() < wipe:
            label = random.Random(int(t * 30) + k).choice(["#$%&", "*~=+", "@#!?"])
            color = "cyan"
        scr.put(x, 12, "[" + label.center(6) + "]", color, a, True)
        x += 10


def action_log(scr, clip, t, rows=5):
    scr.box(PANEL, 16, 44, rows + 2, "action log", "dim")
    u = clip.u(t)
    start = max(0, u - rows)
    for k in range(start, u):
        name = ACTIONS[clip.actions[k]]
        r = 17 + (k - start)
        rep = k > 0 and clip.actions[k] == clip.actions[k - 1] or (
            k > 1 and clip.actions[k] == clip.actions[k - 2] and clip.actions[k] in (0, 1))
        color = "orange" if name == "toggle" else ("key" if name == "pickup" else "text")
        if rep and name in ("toggle", "left", "right"):
            color = "red"
        scr.put(PANEL + 2, r, f"{k + 1:03d}", "dim")
        scr.put(PANEL + 7, r, f"{name:<8}", color, 1.0 if k == u - 1 else 0.75, k == u - 1)
        if rep and name in ("toggle", "left", "right"):
            scr.put(PANEL + 17, r, "<< again", "red", 0.8)


def big_number(scr, t, t0, s, label, ok, col=PANEL, row=24):
    if t < t0:
        return
    q = seg(t, t0, t0 + 0.35)
    color = "green" if ok else "red"
    scr.box(col, row - 1, 44, 9, "result", color, 1.0, color)
    rnd = random.Random(int(t * 25))
    x = col + 4
    for ch in s:
        for r, line in enumerate(BIG[ch]):
            out = "".join(("\u2588\u2588" if q >= 1 else rnd.choice("#%&*@") * 2) if p == "#" else "  " for p in line)
            scr.put(x, row + r, out, color, 1.0, True)
        x += 12
    scr.text_cjk(col + 4, row + 6, label, "text", seg(t, t0 + 0.2, t0 + 0.5))


def caption(scr, t):
    for t0, t1, s in CAPTIONS:
        if t0 <= t < t1:
            n = int((t - t0) * 22)
            shown = s[:n]
            scr.put(2, ROWS - 1, ">", "green", 1.0, True)
            w = scr.text_cjk(4, ROWS - 1, shown, "text")
            if (t * 2.5) % 1 < 0.6:
                scr.put(4 + w, ROWS - 1, "\u2588", "green")


def sweep(scr, t, t0, t1, ep):
    """Glitch scan line that erases memory; returns its column (map coords) or None."""
    q = seg(t, t0, t1)
    if q <= 0 or q >= 1:
        return None
    ox, oy = map_origin(ep)
    col = ox - 3 + q * (ep.n * GW + 6)
    rnd = random.Random(int(t * 40))
    for r in range(oy - 1, oy + ep.n * GH + 1):
        for dc in range(3):
            scr.put(int(col) - dc, r, rnd.choice("#%&@$*"), "cyan" if dc == 0 else "mem", 1.0 - dc * 0.3, True)
    return col


# ----------------------------------------------------------------------------- frame
def seen_first(clip, t):
    first = {}
    for k in range(clip.u(t) + 1):
        pos, dr = clip.ep.states[k][0], clip.ep.states[k][1]
        for cell in clip.ep.view(pos, dr):
            if 0 <= cell[0] < clip.ep.n and 0 <= cell[1] < clip.ep.n and cell not in first:
                first[cell] = clip.time_of(k) or 0.0
    return first


def build(t):
    scr = Screen()
    if t < 2.85:
        header(scr, t, "CNN+PPO baseline", "6x6 train", A)
        done = A.u(t) >= A.ep.steps
        draw_map(scr, A, t, mood="happy" if done else "normal")
        brain(scr, t, False)
        memory_panel(scr, t, False)
        action_log(scr, A, t)
    elif t < 3.65:
        header(scr, t, "CNN+PPO baseline", "8x8 unseen", None)
        old = seg(t, 2.85, 3.2)
        new = seg(t, 3.15, 3.65)
        rnd = random.Random(5)
        delays = {(i, j): rnd.random() * 0.6 for i in range(8) for j in range(8)}
        if old < 1:
            draw_map(scr, A, t, scramble=lambda i, j: 1.0 if old < delays[(i, j)] * 0.8 else
                     (0.5 if old < delays[(i, j)] * 0.8 + 0.3 else 0.0), agent=False, trail=False)
        if new > 0:
            draw_map(scr, B, 3.69, scramble=lambda i, j: 0.0 if new < delays[(i, j)] * 0.7 else
                     (0.5 if new < delays[(i, j)] * 0.7 + 0.25 else 1.0), agent=new >= 1, trail=False)
        brain(scr, t, False)
        memory_panel(scr, t, False)
        action_log(scr, B, 3.7)
    elif t < 7.05:
        header(scr, t, "CNN+PPO baseline", "8x8 unseen", B)
        u = B.u(t)
        draw_map(scr, B, t, mood="dizzy" if u > 8 else "normal")
        brain(scr, t, False)
        memory_panel(scr, t, False)
        action_log(scr, B, t)
    elif t < 9.95:
        header(scr, t, "CNN+LSTM memory", "8x8 unseen", E if t >= 7.6 else None)
        first = seen_first(E, t)
        memory = {cell: seg(t, t0, t0 + 0.4) for cell, t0 in first.items()}
        done = E.u(t) >= E.ep.steps
        draw_map(scr, E, t, memory=memory, mood="happy" if done else "normal", agent=t >= 7.4)
        brain(scr, t, True, 7.1)
        icons = [(kind, first[cell]) for kind, cell in (("key", E.ep.key), ("door", E.ep.door)) if cell in first]
        memory_panel(scr, t, True, icons)
        action_log(scr, E, t)
    else:
        header(scr, t, "CNN+LSTM memory", "8x8 unseen", F if t >= 10.4 else None)
        if t < 10.4:
            first = seen_first(E, 9.4)
            ox, _ = map_origin(E.ep)
            col = sweep(scr, t, 9.95, 10.35, E.ep)
            memory = {}
            for cell in first:
                cx = ox + cell[0] * GW + 3
                memory[cell] = 0.0 if (col is None or cx < col) else 1.0
            if col is None and t >= 10.35:
                memory = {}
            draw_map(scr, E, 9.4, memory=memory, mood="happy", trail=False)
            sweep(scr, t, 9.95, 10.35, E.ep)
            memory_panel(scr, t, True, [("key", 0), ("door", 0)], wipe=seg(t, 10.0, 10.3))
            action_log(scr, E, 9.4)
        else:
            u = F.u(t)
            draw_map(scr, F, t, mood="dizzy" if u > 7 else "normal")
            memory_panel(scr, t, True, [])
            action_log(scr, F, t)
        brain(scr, t, True, -1)
    for t0, num, label, ok in STAMPS:
        if t0 <= t < t0 + (1.0 if num != "18%" else 9):
            big_number(scr, t, t0, num, label, ok)
    caption(scr, t)
    return scr


def background(c, t):
    c.clear(C("bg"))
    v = skia.Paint()
    v.setShader(skia.GradientShader.MakeRadial((W / 2, H / 2), W * 0.7, [C("#0E1520"), C("#020304")], [0, 1]))
    c.drawRect(skia.Rect.MakeWH(W, H), v)


def overlay(c, t):
    p = skia.Paint(Color=C("#000000", 0.18))
    for y in range(0, H, 3):
        c.drawRect(skia.Rect.MakeXYWH(0, y, W, 1), p)
    flick = 0.02 + 0.015 * math.sin(t * 50)
    c.drawRect(skia.Rect.MakeWH(W, H), skia.Paint(Color=C("#9FD8FF", flick)))


# ----------------------------------------------------------------------------- audio (chiptune + sfx, no voice)
SR = 48000


def sq(freq, dur, amp=0.2, decay=6.0, duty=0.5, sweep=0.0):
    t = np.arange(int(dur * SR)) / SR
    f = freq * (1 + sweep * t / dur)
    ph = np.cumsum(f) / SR % 1.0
    return amp * np.where(ph < duty, 1.0, -1.0) * np.exp(-t * decay) * np.minimum(1, t / 0.003)


def nz(dur, amp=0.2, decay=20.0, seed=0):
    t = np.arange(int(dur * SR)) / SR
    return amp * np.random.default_rng(seed).uniform(-1, 1, len(t)) * np.exp(-t * decay)


def place(y, t0, sig, gain=1.0):
    i = int(t0 * SR)
    if 0 <= i < len(y):
        y[i:i + len(sig)] += gain * sig[: len(y) - i]


def sfx():
    y = np.zeros(int((END + 1) * SR))
    for clip in (A, B, E, F):
        last = -1.0
        for k in range(1, clip.ep.steps + 1):
            tk = clip.time_of(k)
            if tk is None or tk - last < 0.09:
                continue
            last = tk
            a = clip.actions[k - 1]
            if a == 5:
                place(y, tk, sq(660, 0.07, 0.12, 30, 0.25))
            elif a == 3 and clip.ep.states[k][2] and not clip.ep.states[k - 1][2]:
                for n, f in enumerate((880, 1109, 1319, 1760)):
                    place(y, tk + n * 0.045, sq(f, 0.08, 0.12, 20, 0.25))
            else:
                place(y, tk, sq(220, 0.03, 0.05, 60, 0.5))
    for clip in (A, E):
        t_end = clip.keys[-1][0]
        for n, f in enumerate((523, 659, 784, 1047, 1319)):
            place(y, t_end + n * 0.06, sq(f, 0.14, 0.12, 12, 0.25))
    for t0, _, _, ok in STAMPS:
        if ok:
            place(y, t0, sq(1047, 0.25, 0.12, 8, 0.5))
        else:
            place(y, t0, sq(330, 0.45, 0.16, 5, 0.5, sweep=-0.5))
            place(y, t0, nz(0.25, 0.15, 14, 3))
    place(y, 2.85, nz(0.8, 0.12, 3, 1))
    place(y, 9.95, nz(0.45, 0.16, 4, 2))
    for f, t0 in ((392, 7.1), (523, 7.2), (659, 7.3)):
        place(y, t0, sq(f, 0.1, 0.1, 14, 0.25))
    for t0, t1, s in CAPTIONS:
        for k in range(len(s)):
            tk = t0 + k / 22
            if tk < t1:
                place(y, tk, nz(0.012, 0.05, 200, k))
    return y


def music():
    n = int((END + 1) * SR)
    y = np.zeros(n)
    beat = 60 / 120
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    prog = [[57, 60, 64], [53, 57, 60], [55, 59, 62], [52, 55, 59]]
    for b in range(int(END / beat) + 2):
        t0 = b * beat
        ch = prog[(b // 4) % 4]
        place(y, t0, sq(hz(ch[0] - 24), 0.4, 0.07, 5, 0.5))
        for k in range(4):
            place(y, t0 + k * beat / 4, sq(hz(ch[k % 3] + 12), 0.1, 0.035, 18, 0.125))
    t = np.arange(n) / SR
    return y * np.minimum(1, t / 0.5) * np.clip((END + 0.3 - t) / 0.8, 0, 1)


def write_wav(path, y):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stills", action="store_true")
    args = ap.parse_args()
    BUILD.mkdir(parents=True, exist_ok=True)
    surface, glow = skia.Surface(W, H), skia.Surface(W, H)
    c = surface.getCanvas()

    def frame(t):
        background(c, t)
        draw_screen(c, build(t), glow)
        overlay(c, t)

    if args.stills:
        d = OUT / "ascii_stills"
        d.mkdir(parents=True, exist_ok=True)
        for t in (1.2, 2.7, 3.3, 5.2, 6.5, 6.95, 8.3, 9.6, 10.15, 11.6, 12.8):
            frame(t)
            surface.makeImageSnapshot().save(str(d / f"t{t:05.2f}.png"), skia.kPNG)
        return
    video = BUILD / "video.mp4"
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                             "-pix_fmt", "yuv420p", str(video)], stdin=subprocess.PIPE)
    for i in range(int(END * FPS)):
        frame(i / FPS)
        proc.stdin.write(surface.makeImageSnapshot().toarray(colorType=skia.ColorType.kRGBA_8888_ColorType).tobytes())
    proc.stdin.close()
    proc.wait()
    write_wav(BUILD / "audio.wav", sfx() * 1.0 + music())
    out = OUT / "ascii_sample_zh.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(BUILD / "audio.wav"),
                    "-af", "volume=2.4,alimiter=limit=0.9", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{END:.2f}",
                    str(out)], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
