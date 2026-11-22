"""60-second ASCII-terminal explainer for the Project 3 presentation (Chinese captions, no voice).

Story: task -> baseline fails in unseen 8x8 -> (1) LSTM memory -> (2) staged curriculum ->
(3) one-hot inputs -> (4) sampling + (5) local planner at test time -> open problems -> next steps.
Each improvement opens with a "module card" (problem + what changed, as a diff) and a module
stack under the header shows what has been added so far. Every agent move is a real replay
exported by export_video_traces.py; every number comes from the reports listed in README.md.

    python docs/slides/video/ascii_explainer.py            # render artifacts/videos/explainer_zh.mp4
    python docs/slides/video/ascii_explainer.py --stills   # key frames to artifacts/videos/explainer_stills
"""

import argparse
import json
import random
import subprocess
import sys
from collections import deque
from pathlib import Path

import numpy as np
import skia

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ascii_sample as base  # noqa: E402
from ascii_sample import (  # noqa: E402
    BUILD, C, COLS, GH, GW, OUT, PANEL, SR, W, H, FPS, Clip, Screen, action_log, background, big_number,
    draw_map, draw_screen, header, memory_panel, nz, overlay, place, seen_first, seg, sq, sweep, write_wav,
)
from make_intro_video import ease_out  # noqa: E402


def centred_origin(ep):
    return base.MAP_COL + (8 - ep.n) * GW // 2, base.MAP_ROW + (8 - ep.n) * GH // 2


base.map_origin = centred_origin
map_origin = centred_origin
END = 60.0
LOG_ROWS = 3

# ----------------------------------------------------------------------------- timeline (section starts)
T1, T2, K1, T3, K2, T4, K3, T5, K4, T6, T7, T8 = 1.4, 6.8, 11.8, 14.4, 22.8, 25.4, 32.6, 35.2, 39.8, 42.4, 51.0, 55.6
CARD_LEN = 2.6

A = Clip("task_baseline_6x6", [(T1 + 0.6, 0), (T1 + 3.4, 12)])
B = Clip("baseline_8x8_fail", [(T2 + 0.8, 0), (T2 + 1.9, 6), (T2 + 3.2, 16), (T2 + 3.7, 640)])
E = Clip("lstm_8x8_normal", [(T3 + 0.3, 0), (T3 + 1.9, 18)])
F = Clip("lstm_8x8_wiped", [(T3 + 3.9, 0), (T3 + 4.6, 6), (T3 + 5.4, 14), (T3 + 5.8, 640)])
C6 = Clip("curriculum_6x6", [(T4 + 0.35, 0), (T4 + 1.4, 22)])
C7 = Clip("curriculum_7x7", [(T4 + 2.0, 0), (T4 + 3.0, 19)])
C8 = Clip("curriculum_8x8", [(T4 + 3.6, 0), (T4 + 4.5, 14)])
O = Clip("onehot_8x8", [(T5 + 0.35, 0), (T5 + 2.4, 25)])
G = Clip("loop_greedy", [(T6 + 0.35, 0), (T6 + 1.4, 15), (T6 + 2.1, 30), (T6 + 2.5, 640)])
S = Clip("loop_sample", [(T6 + 3.2, 0), (T6 + 4.0, 15), (T6 + 4.9, 171)])
P = Clip("loop_sample_plan", [(T6 + 5.2, 0), (T6 + 7.2, 26)])
PLANNED = json.loads((base.ROOT / "artifacts/videos/traces/loop_sample_plan.json").read_text())["planned"]
CLIPS = (A, B, E, F, C6, C7, C8, O, G, S, P)

# {...} marks highlighted words
CAPTIONS = [
    (0.1, T1, "60 秒看懂：我们怎样让智能体走出{陌生房间}"),
    (T1 + 0.1, T1 + 2.0, "任务：拿{钥匙} → 开{门} → 走到{终点}"),
    (T1 + 2.0, T1 + 3.5, "它只能看到面前 {7×7} 的亮区，走到终点才有奖励"),
    (T1 + 3.5, T2, "基线 {CNN+PPO}：训练房间 6×6 成功率 {91%}"),
    (T2 + 0.1, K1, "换到没见过的 {8×8}：它在门口反复开关门，直到超时 → {48%}"),
    (T3 + 0.1, T3 + 3.2, "加了 {LSTM 记忆}：记住看过的钥匙和门 → 6×6 {99%}"),
    (T3 + 3.2, T3 + 5.9, "检验一下：把记忆{擦掉}，再跑同一张地图"),
    (T3 + 5.9, K2, "一擦掉就原地打转，8×8 掉到 {18%} → 它{真的在用记忆}"),
    (T4 + 0.1, T4 + 2.3, "先在 6×6 打基础，后半程再混入 {7×7}"),
    (T4 + 2.3, T4 + 4.6, "对照：一开始就混着练 → 6×6 掉到 {10%}，基础没打好"),
    (T4 + 4.6, K3, "分阶段练：8×8 从 55% 升到 {89%}（同一批测试局）"),
    (T5 + 0.1, T5 + 2.5, "同一格 [物体, 颜色, 状态] → 三组{独热编码}，类别不再有“大小”"),
    (T5 + 2.5, K4, "8×8 再到 {92%}，但种子 1 反而掉了 17 点：{收益不稳定}"),
    (T6 + 0.1, T6 + 2.6, "{贪心}：开门后原地打转，直到超时"),
    (T6 + 2.6, T6 + 5.1, "{采样}：掷个骰子跳出循环 → {99.1%}"),
    (T6 + 5.1, T7, "{规划}：看见终点就沿最短路线走 → {99.9%}（规则，不改权重）"),
    (T7 + 0.1, T7 + 2.3, "还没解决：高分靠{测试时技巧}，纯贪心只有 91%"),
    (T7 + 2.3, T8, "很看种子（最差 {80.5%}），训练成本约 {3 倍}"),
    (T8 + 0.1, T8 + 2.6, "下一步：把这些技巧{学进训练}，而不是测试时打补丁"),
    (T8 + 2.6, END, "详细内容 → {见答辩}"),
]
CPS = 30

CARDS = [  # start, index, title, problem, removed, added, tag
    (K1, "改进 1 / 5", "记忆：LSTM",
     "问题：前馈网络只看当前一帧，转个身就忘了钥匙和门在哪",
     "obs → CNN → MLP → PPO", "obs → CNN → {LSTM} → PPO", None),
    (K2, "改进 2 / 5", "课程学习",
     "问题：8×8 只有 55%，而且很看种子（三个种子 76 / 79 / 9）",
     "训练：全程只用 6×6", "训练：前 50 万步只练 6×6，{之后混入 7×7}", None),
    (K3, "改进 3 / 5", "one-hot 输入",
     "问题：钥匙编号 5、门编号 4 —— 网络可能把编号当成“大小”",
     "每格 3 个整数  [物体, 颜色, 状态]", "每格 {20 个 0/1 通道}，每类只亮一个", None),
    (K4, "改进 4–5 / 5", "采样 + 规划",
     "问题：贪心总选最可能的动作 → 同一状态永远同一动作 → 打转",
     "动作 = argmax π(a|s)", "动作 ~ {π(a|s) 采样}；看见终点时{沿最短路线走}", "测试时 · 不重新训练"),
]

STAMPS = [(T1 + 3.5, "91%", "训练房间 6×6", True, T2), (T2 + 3.8, "48%", "陌生房间 8×8", False, K1),
          (T3 + 2.0, "99%", "6×6 · 加记忆后", True, T3 + 3.2), (T3 + 5.9, "18%", "8×8 · 擦掉记忆", False, K2)]

MODULES = [("基线 CNN+PPO", T1, "text"), ("LSTM 记忆", K1, "cyan"), ("课程学习", K2, "orange"),
           ("one-hot", K3, "cyan"), ("采样", K4, "orange"), ("规划", K4, "green")]


# ----------------------------------------------------------------------------- rich text (skia, outside the grid)
_FM = skia.FontMgr()
_FONTS = {}


def _font(size, cjk, weight=600):
    k = (size, cjk, weight)
    if k not in _FONTS:
        fam = "PingFang SC" if cjk else "IBM Plex Mono"
        _FONTS[k] = skia.Font(_FM.matchFamilyStyle(fam, skia.FontStyle(weight, 5, skia.FontStyle.kUpright_Slant)), size)
    return _FONTS[k]


def _wide(ch):
    return ord(ch) > 0x2E80 or ch in "“”"


def plain(s):
    return s.replace("{", "").replace("}", "")


def draw_rich(c, s, x, y, size, color="text", hi="yellow", a=1.0, limit=None, weight=600):
    """Draw text with {highlight} spans; CJK in PingFang, the rest in IBM Plex Mono. Returns end x."""
    blur = skia.Paint(AntiAlias=True)
    blur.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, size * 0.18))
    for glow in (True, False):
        cx, on, shown = x, False, 0
        for ch in s:
            if ch in "{}":
                on = ch == "{"
                continue
            if limit is not None and shown >= limit:
                break
            f = _font(size, _wide(ch), weight + (100 if on else 0))
            colr = C(hi if on else color, a * (0.55 if glow else 1.0))
            if glow:
                if on:
                    blur.setColor(colr)
                    c.drawString(ch, cx, y, f, blur)
            else:
                c.drawString(ch, cx, y, f, skia.Paint(AntiAlias=True, Color=colr))
            cx += f.measureText(ch)
            shown += 1
    return cx


def caption_bar(c, t):
    top = H - 104
    c.drawRect(skia.Rect.MakeXYWH(0, top, W, 104), skia.Paint(Color=C("#06100B", 0.96)))
    c.drawRect(skia.Rect.MakeXYWH(0, top, W, 2), skia.Paint(Color=C("green", 0.45)))
    draw_rich(c, ">", 60, H - 38, 44, "green")
    x_end = 104
    for t0, t1, s in CAPTIONS:
        if t0 <= t < t1:
            n = int((t - t0) * CPS)
            a = min(1.0, (t1 - t) / 0.15)
            x_end = draw_rich(c, s, 104, H - 38, 46, "text", "yellow", a, limit=n)
    if (t * 2.5) % 1 < 0.6:
        c.drawRect(skia.Rect.MakeXYWH(x_end + 8, H - 80, 22, 48), skia.Paint(Color=C("green", 0.9)))


def module_card(c, t):
    for t0, idx, title, problem, removed, added, tag in CARDS:
        if not t0 <= t < t0 + CARD_LEN:
            continue
        lt = t - t0
        a = ease_out(seg(lt, 0, 0.25)) * (1 - seg(lt, CARD_LEN - 0.2, CARD_LEN))
        c.drawRect(skia.Rect.MakeXYWH(0, 0, W, H - 104), skia.Paint(Color=C("#030507", 0.8 * a)))
        x, y, w, h = 230, 150, 1460, 640
        s = 0.94 + 0.06 * ease_out(seg(lt, 0, 0.3))
        c.save()
        c.translate(W / 2, y + h / 2)
        c.scale(s, s)
        c.translate(-W / 2, -(y + h / 2))
        c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), skia.Paint(Color=C("#09120F", 0.97 * a)))
        border = skia.Paint(AntiAlias=True, Color=C("green", 0.85 * a), Style=skia.Paint.kStroke_Style, StrokeWidth=3)
        border.setPathEffect(skia.DashPathEffect.Make([18, 10], 0))
        c.drawRect(skia.Rect.MakeXYWH(x, y, w, h), border)
        draw_rich(c, f"[ {idx} ]", x + 60, y + 78, 34, "green", a=a)
        if tag:
            tw = sum(_font(30, _wide(ch)).measureText(ch) for ch in tag) + 40
            c.drawRect(skia.Rect.MakeXYWH(x + w - 60 - tw, y + 40, tw, 52),
                       skia.Paint(Color=C("orange", 0.18 * a)))
            draw_rich(c, tag, x + w - 40 - tw, y + 78, 30, "orange", a=a)
        draw_rich(c, title, x + 60, y + 178, 76, "text", a=a, weight=700)
        draw_rich(c, problem, x + 60, y + 268, 38, "floor", "yellow", a, limit=int(seg(lt, 0.3, 1.0) * len(plain(problem))))
        draw_rich(c, "改了什么", x + 60, y + 360, 30, "dim", a=a * seg(lt, 0.8, 1.0))
        if lt >= 0.9:
            c.drawRect(skia.Rect.MakeXYWH(x + 50, y + 388, w - 100, 72), skia.Paint(Color=C("red", 0.10 * a)))
            draw_rich(c, "- " + removed, x + 70, y + 438, 40, "red", "red", a,
                      limit=int(seg(lt, 0.9, 1.25) * (len(plain(removed)) + 2)))
        if lt >= 1.2:
            c.drawRect(skia.Rect.MakeXYWH(x + 50, y + 478, w - 100, 72), skia.Paint(Color=C("green", 0.14 * a)))
            draw_rich(c, "+ " + added, x + 70, y + 528, 40, "green", "yellow", a,
                      limit=int(seg(lt, 1.2, 1.65) * (len(plain(added)) + 2)))
        c.restore()


# ----------------------------------------------------------------------------- grid widgets
def module_stack(scr, t):
    x = 3
    scr.put(x, 3, "modules:", "dim")
    x += 10
    for k, (label, t0, color) in enumerate(MODULES):
        on = t >= t0
        fresh = on and t < t0 + CARD_LEN + 2.5
        if k:
            scr.put(x, 3, "+", "text" if on else "faint", 1.0, on)
            x += 2
        width = sum(2 if _wide(ch) else 1 for ch in label) + 2
        if on:
            blink = 0.35 + 0.25 * ((t * 3) % 1 < 0.5) if fresh else 0.16
            scr.shade(x - 1, 3, width + 2, 1, "yellow" if fresh else color, blink)
        scr.put(x - 1, 3, "[", "text" if on else "faint")
        scr.text_cjk(x, 3, label, ("yellow" if fresh else color) if on else "faint", 1.0 if on else 0.6)
        scr.put(x + width - 1, 3, "]", "text" if on else "faint")
        x += width + 2


def policy(scr, t, arch, tags=()):
    scr.box(PANEL, 4, 44, 5, "policy", "dim")
    if arch == "cnn":
        scr.put(PANEL + 2, 6, "obs 7x7 -> CNN -> MLP -> PPO", "text")
    else:
        scr.put(PANEL + 2, 6, "obs 7x7 -> CNN -> ", "text")
        scr.put(PANEL + 20, 6, "LSTM", "cyan", 1.0, True)
        scr.put(PANEL + 24, 6, " -> PPO", "text")
        scr.put(PANEL + 20, 5, "(" + "|/-\\"[int(t * 8) % 4] + ")", "cyan", 1.0, True)
    x = PANEL + 2
    for label, color, t0 in tags:
        if t >= t0:
            scr.put(x, 7, ("+ " + label)[:int((t - t0) * 30)], color, 1.0, True)
            x += len(label) + 4


def bar(scr, col, row, label, value, t, t0, color, width=18, label_w=16, bold=False):
    if t < t0:
        return
    q = seg(t, t0, t0 + 0.7)
    scr.text_cjk(col, row, label, "text" if bold else "floor", 1.0)
    blocks = "█" * int(value / 100 * width * q)
    scr.put(col + label_w, row, blocks, color, 1.0, True)
    scr.put(col + label_w + len(blocks), row, "░" * (width - len(blocks)), "dim")
    scr.put(col + label_w + width + 1, row, f"{value * q:5.1f}", color if bold else "text", 1.0, bold)


def results_box(scr, title):
    scr.box(PANEL, 21, 44, 9, title, "green", 1.0, "green")


def transition(scr, t, t0, t1, old, t_old, new, t_new):
    rnd = random.Random(5)
    delays = {(i, j): rnd.random() * 0.6 for i in range(8) for j in range(8)}
    q = seg(t, t0, t1)
    if old is not None and q < 0.55:
        o = q / 0.55
        draw_map(scr, old, t_old, agent=False, trail=False,
                 scramble=lambda i, j: 1.0 if o < delays[(i, j)] * 0.8 else (0.5 if o < delays[(i, j)] * 0.8 + 0.3 else 0))
    if q > 0.4:
        n = (q - 0.4) / 0.6
        draw_map(scr, new, t_new, agent=n >= 1, trail=False,
                 scramble=lambda i, j: 0 if n < delays[(i, j)] * 0.7 else (0.5 if n < delays[(i, j)] * 0.7 + 0.25 else 1))


def typed_lines(scr, t, lines, col=4, row=5, gap=2, cps=45):
    for k, (t0, s, color) in enumerate(lines):
        if t >= t0:
            scr.text_cjk(col, row + k * gap, s[:int((t - t0) * cps) + 1], color)


DIE = {1: ["       ", "   o   ", "       "], 2: [" o     ", "       ", "     o "], 3: [" o     ", "   o   ", "     o "],
       4: [" o   o ", "       ", " o   o "], 5: [" o   o ", "   o   ", " o   o "], 6: [" o   o ", " o   o ", " o   o "]}


def die(scr, col, row, t, t0, t1):
    face = 5 if t >= t1 else random.Random(int(t * 18)).randint(1, 6)
    shake = 0 if t >= t1 or t < t0 else random.Random(int(t * 30)).choice((-1, 0, 1))
    for k, line in enumerate(DIE[face]):
        scr.put(col + shake, row + k, "[" + line + "]", "text", 1.0, True)


def plan_path(clip, t):
    u = clip.u(t)
    if u >= clip.ep.steps or not PLANNED[min(u, len(PLANNED) - 1)]:
        return []
    ep = clip.ep
    pos, _, _, _, door_state = ep.states[u]
    prev, queue = {pos: None}, deque([pos])
    while queue:
        cur = queue.popleft()
        if cur == ep.goal:
            break
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nxt = (cur[0] + dx, cur[1] + dy)
            if nxt in prev or nxt in ep.walls or (nxt == ep.door and door_state != 0):
                continue
            prev[nxt] = cur
            queue.append(nxt)
    path, cur = [], ep.goal
    while cur is not None and cur in prev:
        path.append(cur)
        cur = prev[cur]
    return [c for c in path[::-1] if c not in (pos, ep.goal)]


def front_cell(clip, t):
    ep = clip.ep
    pos, dr, _, key, door_state = ep.states[clip.u(t)]
    dx, dy = [(1, 0), (0, 1), (-1, 0), (0, -1)][dr]
    f = (pos[0] + dx, pos[1] + dy)
    if f in ep.walls:
        return "wall", (2, 5, 0)
    if f == ep.door:
        return "door", (4, 4, door_state)
    if f == key:
        return "key", (5, 4, 0)
    if f == ep.goal:
        return "goal", (8, 1, 0)
    return "empty", (1, 0, 0)


def mood(clip, t, dizzy_after=None):
    u = clip.u(t)
    if u >= clip.ep.steps and clip.ep.success:
        return "happy"
    return "dizzy" if dizzy_after is not None and u > dizzy_after else "normal"


# ----------------------------------------------------------------------------- sections
def s0_boot(scr, t):
    scr.put(2, 1, "MiniGrid :: DoorKey", "green", 1.0, True)
    scr.put(2, 2, "-" * (COLS - 4), "faint")
    typed_lines(scr, t, [(0.1, "$ python explain.py --env MiniGrid-DoorKey", "green"),
                         (0.5, "  loading 5 kinds of agents ............... ok", "text"),
                         (0.8, "  replays = real episodes from saved checkpoints", "floor")], row=6, cps=110)


def s1_task(scr, t):
    header(scr, t, "CNN+PPO baseline", "6x6 train", A)
    if t < T1 + 0.55:
        transition(scr, t, T1, T1 + 0.55, None, 0, A, A.keys[0][0])
    else:
        draw_map(scr, A, t, mood=mood(A, t))
    policy(scr, t, "cnn")
    memory_panel(scr, t, False)
    action_log(scr, A, t, LOG_ROWS)


def s2_baseline(scr, t):
    header(scr, t, "CNN+PPO baseline", "8x8 unseen", B if t >= B.keys[0][0] else None)
    if t < B.keys[0][0]:
        transition(scr, t, T2, T2 + 0.7, A, A.keys[-1][0], B, B.keys[0][0])
    else:
        draw_map(scr, B, t, mood=mood(B, t, 8))
    policy(scr, t, "cnn")
    memory_panel(scr, t, False)
    action_log(scr, B, t, LOG_ROWS)


def s3_memory(scr, t):
    wipe0, wipe1 = T3 + 3.3, T3 + 3.8
    if t < wipe0:
        header(scr, t, "CNN+LSTM", "8x8 unseen", E)
        first = seen_first(E, t)
        mem = {cell: seg(t, t0, t0 + 0.4) for cell, t0 in first.items()}
        draw_map(scr, E, t, memory=mem, mood=mood(E, t), agent=t >= T3 + 0.15)
        icons = [(k, first[c]) for k, c in (("key", E.ep.key), ("door", E.ep.door)) if c in first]
        memory_panel(scr, t, True, icons)
        action_log(scr, E, t, LOG_ROWS)
    elif t < F.keys[0][0]:
        header(scr, t, "CNN+LSTM", "8x8 unseen", None)
        end = E.keys[-1][0]
        first = seen_first(E, end)
        ox, _ = map_origin(E.ep)
        col = sweep(scr, t, wipe0, wipe1, E.ep)
        mem = {c: (0.0 if col is None or ox + c[0] * GW + 3 < col else 1.0) for c in first} if t < wipe1 else {}
        draw_map(scr, E, end, memory=mem, mood="happy", trail=False)
        sweep(scr, t, wipe0, wipe1, E.ep)
        memory_panel(scr, t, True, [("key", 0), ("door", 0)], wipe=seg(t, wipe0 + 0.05, wipe1 - 0.05))
        action_log(scr, E, end, LOG_ROWS)
    else:
        header(scr, t, "CNN+LSTM, wiped", "8x8 unseen", F)
        draw_map(scr, F, t, mood=mood(F, t, 7))
        memory_panel(scr, t, True, [])
        action_log(scr, F, t, LOG_ROWS)
    policy(scr, t, "lstm")


def s4_curriculum(scr, t):
    tags = [("curriculum", "orange", K2)]
    clip = None
    if t < T4 + 0.3:
        transition(scr, t, T4, T4 + 0.3, F, F.keys[-1][0], C6, C6.keys[0][0])
    elif t < C6.keys[-1][0] + 0.1:
        clip = C6
    elif t < C7.keys[0][0]:
        transition(scr, t, C6.keys[-1][0] + 0.1, C7.keys[0][0], C6, C6.keys[-1][0], C7, C7.keys[0][0])
    elif t < C7.keys[-1][0] + 0.1:
        clip = C7
    elif t < C8.keys[0][0]:
        transition(scr, t, C7.keys[-1][0] + 0.1, C8.keys[0][0], C7, C7.keys[-1][0], C8, C8.keys[0][0])
    else:
        clip = C8
    if clip is not None:
        draw_map(scr, clip, t, mood=mood(clip, t))
    room = {C6: "6x6 stage 1", C7: "7x7 stage 2", C8: "8x8 unseen"}.get(clip, "...")
    header(scr, t, "LSTM+curriculum", room, clip)
    policy(scr, t, "lstm", tags)
    scr.box(PANEL, 10, 44, 5, "training schedule (1M steps)", "dim")
    q = seg(t, T4 + 0.1, T4 + 1.6)
    fill = int(38 * q)
    scr.put(PANEL + 2, 11, "0" + " " * 17 + "500k" + " " * 15 + "1M", "dim")
    scr.put(PANEL + 2, 12, "[", "dim")
    for k in range(fill):
        scr.put(PANEL + 3 + k, 12, "=", "cyan" if k < 19 else "orange", 1.0, True)
    scr.put(PANEL + 41, 12, "]", "dim")
    if q > 0.2:
        scr.put(PANEL + 4, 13, "6x6 only", "cyan")
    if q > 0.7:
        scr.put(PANEL + 22, 13, "6x6 + 7x7 mixed", "orange")
    scr.box(PANEL, 16, 44, 5, "ablation", "dim")
    if t >= T4 + 1.8:
        scr.put(PANEL + 2, 17, "staged: 6x6 first, then mix", "text")
        scr.put(PANEL + 35, 17, "[ OK ]", "green", 1.0, True)
    if t >= T4 + 2.4:
        scr.put(PANEL + 2, 19, "mixed from step 0", "text")
        scr.text_cjk(PANEL + 20, 19, "6×6 → 10%", "red")
        scr.put(PANEL + 35, 19, "[FAIL]", "red", 1.0 if (t * 3) % 1 < 0.7 or t > T4 + 4 else 0.3, True)
    if t >= T4 + 4.6:
        results_box(scr, "8x8 zero-shot · same 300 eps")
        for k, (lab, v, colr, bold) in enumerate((("CNN", 42.3, "floor", False), ("CNN + 课程", 60.7, "orange", False),
                                                    ("LSTM", 55.3, "floor", False), ("LSTM + 课程", 88.7, "green", True))):
            bar(scr, PANEL + 2, 23 + k + (k >= 2), lab, v, t, T4 + 4.7 + k * 0.25, colr, width=17, label_w=13, bold=bold)


def s5_onehot(scr, t):
    tags = [("curriculum", "orange", 0), ("one-hot", "cyan", K3)]
    clip = None
    if t < T5 + 0.3:
        transition(scr, t, T5, T5 + 0.3, C8, C8.keys[-1][0], O, O.keys[0][0])
    else:
        clip = O
        draw_map(scr, O, t, mood=mood(O, t))
    header(scr, t, "LSTM+curr+one-hot", "8x8 unseen", clip)
    policy(scr, t, "lstm", tags)
    scr.box(PANEL, 10, 44, 6, "what the agent sees in front", "dim")
    if t >= T5 + 0.4:
        name, (o, c, s) = front_cell(O, t)
        scr.put(PANEL + 2, 11, f"front cell: {name:<5}  [{o}, {c}, {s}]", "text", 1.0, True)
        scr.put(PANEL + 21, 12, "(obj, color, state)", "dim")
        if t >= T5 + 1.0:
            bits = lambda n, k: "".join("1" if i == k else "0" for i in range(n))
            q = seg(t, T5 + 1.0, T5 + 1.6)
            scr.put(PANEL + 2, 13, "one-hot:", "dim")
            for col, b, colr in ((11, bits(11, o), "key"), (24, bits(6, c), "orange"), (32, bits(3, s), "cyan")):
                scr.put(PANEL + col, 13, b[:max(1, int(len(b) * q))], colr, 1.0, True)
            scr.put(PANEL + 2, 14, "IDs are labels, not sizes", "floor", seg(t, T5 + 1.6, T5 + 2.0))
    action_log(scr, O, max(t, O.keys[0][0]), LOG_ROWS)
    if t >= T5 + 2.5:
        results_box(scr, "8x8 zero-shot · same 300 eps")
        bar(scr, PANEL + 2, 23, "LSTM + 课程", 88.7, t, T5 + 2.6, "floor", width=17, label_w=14)
        bar(scr, PANEL + 2, 25, "+ one-hot", 92.0, t, T5 + 2.9, "green", width=17, label_w=14, bold=True)
        if t >= T5 + 3.4:
            scr.text_cjk(PANEL + 2, 27, "但种子 1：98% → 81%", "red", 1.0 if (t * 3) % 1 < 0.7 or t > T5 + 4.2 else 0.4)


def s6_sampling(scr, t):
    tags = [("one-hot", "cyan", 0), ("sample", "orange", K4), ("planner", "green", K4)]
    dice0, dice1 = G.keys[-1][0] + 0.1, S.keys[0][0]
    if t < T6 + 0.3:
        clip = None
        transition(scr, t, T6, T6 + 0.3, O, O.keys[-1][0], G, G.keys[0][0])
    elif t < dice0:
        clip = G
        draw_map(scr, G, t, mood=mood(G, t, 18))
    elif t < dice1:
        clip = None
        draw_map(scr, G, G.keys[-1][0], mood="dizzy", trail=False)
    elif t < P.keys[0][0]:
        clip = S
        draw_map(scr, S, t, mood=mood(S, t))
    else:
        clip = P
        draw_map(scr, P, t, mood=mood(P, t))
        ox, oy = map_origin(P.ep)
        for k, (i, j) in enumerate(plan_path(P, t)):
            scr.put(ox + i * GW + 3, oy + j * GH + 1, "*", "green", 0.6 + 0.4 * ((t * 6 + k) % 2 > 1), True)
    mode = {G: "greedy", S: "sample", P: "sample+plan"}.get(clip, "")
    header(scr, t, "one-hot LSTM", f"8x8 {mode}" if mode else "8x8 unseen", clip)
    policy(scr, t, "lstm", tags)
    scr.box(PANEL, 10, 44, 6, "action choice (test time)", "dim")
    if t < dice0:
        scr.put(PANEL + 2, 12, "greedy: always the most likely action", "text")
        scr.put(PANEL + 2, 13, "-> same state, same action, forever", "red", seg(t, T6 + 1.6, T6 + 2.0))
    else:
        die(scr, PANEL + 3, 11, t, dice0, dice1)
        scr.put(PANEL + 14, 12, "sample a ~ pi(a|s)", "orange", 1.0, True)
        if t >= P.keys[0][0]:
            scr.put(PANEL + 14, 13, "goal seen -> walk path", "green", 1.0, True)
            scr.put(PANEL + 14, 14, "(rule, weights unchanged)", "floor")
    log_clip = clip or (G if t < dice1 else S)
    action_log(scr, log_clip, t if clip else log_clip.keys[-1][0], LOG_ROWS)
    if clip is P:
        u = P.u(t)
        start = max(0, u - LOG_ROWS)
        for k in range(start, u):
            if PLANNED[k]:
                scr.put(PANEL + 17, 17 + k - start, "<< plan    ", "green", 0.9)
    if t >= dice0:
        results_box(scr, "8x8 · 5 seeds x 200 maps")
        bar(scr, PANEL + 2, 23, "greedy", 91.2, t, dice0, "floor", width=17, label_w=13)
        bar(scr, PANEL + 2, 25, "sampled", 99.1, t, S.keys[-1][0], "orange", width=17, label_w=13, bold=True)
        bar(scr, PANEL + 2, 27, "+ planner", 99.9, t, P.keys[-1][0], "green", width=17, label_w=13, bold=True)


def s7_limits(scr, t):
    scr.put(2, 1, "MiniGrid :: DoorKey", "green", 1.0, True)
    scr.put(24, 1, "|  known issues", "red", 1.0, True)
    scr.put(2, 2, "-" * (COLS - 4), "faint")
    typed_lines(scr, t, [(T7 + 0.1, "$ python known_issues.py", "green"),
                         (T7 + 0.4, "[!] 高分依赖测试时技巧    greedy 91.2%  ->  sampled 99.1%  ->  + planner 99.9%", "red"),
                         (T7 + 2.3, "[!] 对随机种子很敏感      greedy 8x8 per training seed:", "red")], row=6, gap=2)
    for k, v in enumerate((98.0, 85.0, 96.5, 80.5, 96.0)):
        bar(scr, 10, 12 + k, f"seed {k}", v, t, T7 + 2.6 + k * 0.1, "red" if v < 90 else "floor", width=40,
            label_w=9, bold=v < 90)
    typed_lines(scr, t, [(T7 + 3.3, "[!] 训练成本约 3 倍        LSTM ≈ 40 min  vs  CNN ≈ 13 min  per 1M-step run", "red"),
                         (T7 + 3.9, "[i] 只在 DoorKey 上验证，最大 8×8；LSTM 学得也更慢", "floor")], row=18, gap=2)


FONT5 = {
    "S": [" ####", "#    ", " ### ", "    #", "#### "], "E": ["#####", "#    ", "#### ", "#    ", "#####"],
    "L": ["#    ", "#    ", "#    ", "#    ", "#####"], "I": ["#####", "  #  ", "  #  ", "  #  ", "#####"],
    "D": ["#### ", "#   #", "#   #", "#   #", "#### "],
}


def s8_next(scr, t):
    scr.put(2, 1, "MiniGrid :: DoorKey", "green", 1.0, True)
    scr.put(24, 1, "|  next steps", "green", 1.0, True)
    scr.put(2, 2, "-" * (COLS - 4), "faint")
    typed_lines(scr, t, [(T8 + 0.1, "$ cat TODO", "green"),
                         (T8 + 0.4, "[ ] 训练时就屏蔽无效动作        (原型和测试已就绪)", "text"),
                         (T8 + 0.9, "[ ] 把上一步动作输入 LSTM      (让它察觉自己在打转)", "text"),
                         (T8 + 1.4, "[ ] 防打转的探索奖励            (惩罚反复回到同一状态)", "text")], row=6, gap=2)
    if t >= T8 + 2.6:
        q = seg(t, T8 + 2.6, T8 + 3.1)
        rnd = random.Random(int(t * 25))
        x = 22
        for ch in "SLIDES":
            for r, line in enumerate(FONT5[ch]):
                out = "".join(("██" if q >= 1 else rnd.choice("#%&*") * 2) if p == "#" else "  " for p in line)
                scr.put(x, 16 + r, out, "green", 1.0, True)
            x += 12
        if q >= 1:
            scr.put(x + 2, 18, "-->", "green", 1.0 if (t * 2) % 1 < 0.6 else 0.3, True)


SECTIONS = [(0.0, s0_boot), (T1, s1_task), (T2, s2_baseline), (K1, None), (T3, s3_memory), (K2, None),
            (T4, s4_curriculum), (K3, None), (T5, s5_onehot), (K4, None), (T6, s6_sampling), (T7, s7_limits),
            (T8, s8_next)]


def build(t):
    """Grid for time t; during a module card the previous section stays frozen underneath."""
    scr = Screen()
    idx = max(k for k, (t0, _) in enumerate(SECTIONS) if t >= t0)
    t_scene = t
    if SECTIONS[idx][1] is None:
        t_scene = SECTIONS[idx][0] - 0.02
        idx -= 1
    SECTIONS[idx][1](scr, t_scene)
    if T1 <= t < T7:
        scr.clear(0, 3, COLS)
        module_stack(scr, t)
    for t0, num, label, ok, t1 in STAMPS:
        if t0 <= t_scene < t1:
            big_number(scr, t_scene, t0, num, label, ok, row=22)
    return scr


# ----------------------------------------------------------------------------- audio
def sfx():
    y = np.zeros(int((END + 1) * SR))
    for clip in CLIPS:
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
        if clip.ep.success:
            for n, f in enumerate((523, 659, 784, 1047, 1319)):
                place(y, clip.keys[-1][0] + n * 0.06, sq(f, 0.14, 0.11, 12, 0.25))
    for t0, _, _, ok, _ in STAMPS:
        if ok:
            place(y, t0, sq(1047, 0.25, 0.12, 8, 0.5))
        else:
            place(y, t0, sq(330, 0.45, 0.16, 5, 0.5, sweep=-0.5))
            place(y, t0, nz(0.25, 0.15, 14, 3))
    for t0, *_ in CARDS:  # module card: swoosh + rising chord + typing
        place(y, t0, nz(0.5, 0.1, 5, int(t0)))
        for n, f in enumerate((392, 523, 659, 784)):
            place(y, t0 + 0.1 + n * 0.07, sq(f, 0.12, 0.1, 12, 0.25))
        for k in range(30):
            place(y, t0 + 0.3 + k * 0.045, nz(0.01, 0.04, 220, k))
    for t0 in (T1, T2, T4, T5, T6, C6.keys[-1][0] + 0.1, C7.keys[-1][0] + 0.1):
        place(y, t0, nz(0.5, 0.08, 5, int(t0 * 10)))
    place(y, T3 + 3.3, nz(0.55, 0.16, 4, 2))
    dice0 = G.keys[-1][0] + 0.1
    for k in range(9):
        place(y, dice0 + k * 0.065, nz(0.03, 0.12, 80, 40 + k))
    place(y, S.keys[0][0], sq(784, 0.12, 0.12, 12, 0.25))
    for t0, t1, s in CAPTIONS:
        for k in range(len(plain(s))):
            tk = t0 + k / CPS
            if tk < t1:
                place(y, tk, nz(0.012, 0.04, 200, k))
    for t0, n in ((0.1, 3), (T7 + 0.1, 5), (T8 + 0.1, 4)):
        for k in range(n * 18):
            place(y, t0 + k * 0.04, nz(0.01, 0.025, 220, k + 7))
    return y


def music():
    n = int((END + 1) * SR)
    y = np.zeros(n)
    beat = 60 / 120
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    prog = [[57, 60, 64], [53, 57, 60], [55, 59, 62], [52, 55, 59]]
    for b in range(int(END / beat) + 1):
        t0 = b * beat
        in_card = any(c0 <= t0 < c0 + CARD_LEN for c0, *_ in CARDS)
        ch = prog[(b // 4) % 4]
        place(y, t0, sq(hz(ch[0] - 24), 0.4, 0.07, 5, 0.5))
        for k in range(2 if in_card else 4):
            place(y, t0 + k * beat / (2 if in_card else 4), sq(hz(ch[k % 3] + 12), 0.1, 0.03, 18, 0.125))
        if K1 <= t0 < T7 and b % 2 == 1 and not in_card:
            place(y, t0, nz(0.05, 0.035, 60, b))
    t = np.arange(n) / SR
    return y * np.minimum(1, t / 0.5) * np.clip((END + 0.2 - t) / 1.5, 0, 1)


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
        module_card(c, t)
        caption_bar(c, t)
        overlay(c, t)

    if args.stills:
        d = OUT / "explainer_stills"
        d.mkdir(parents=True, exist_ok=True)
        for f in d.glob("*.png"):
            f.unlink()
        for t in (1.0, 3.5, 6.0, 10.5, 13.6, 16.8, 18.0, 21.5, 24.6, 27.5, 31.0, 34.4, 37.0, 39.0, 41.6, 44.5,
                  46.0, 49.0, 53.5, 58.5):
            frame(t)
            surface.makeImageSnapshot().save(str(d / f"t{t:05.2f}.png"), skia.kPNG)
        return
    video = BUILD / "explainer_video.mp4"
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
                             "-pix_fmt", "yuv420p", str(video)], stdin=subprocess.PIPE)
    for i in range(int(END * FPS)):
        frame(i / FPS)
        proc.stdin.write(surface.makeImageSnapshot().toarray(colorType=skia.ColorType.kRGBA_8888_ColorType).tobytes())
    proc.stdin.close()
    proc.wait()
    write_wav(BUILD / "explainer_audio.wav", sfx() + music())
    out = OUT / "explainer_zh.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-i", str(BUILD / "explainer_audio.wav"),
                    "-af", "volume=2.4,alimiter=limit=0.9", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-t", f"{END:.2f}", str(out)], check=True)
    print("wrote", out)


if __name__ == "__main__":
    main()
