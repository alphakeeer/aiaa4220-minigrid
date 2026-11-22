"""60-second ASCII-terminal explainer for the Project 3 presentation (Chinese captions, no voice).

Story: task -> baseline fails in unseen 8x8 -> (1) LSTM memory -> (2) staged curriculum ->
(3) one-hot inputs -> (4) sampling + (5) local planner at test time -> open problems -> next steps.
Every agent move is a real replay exported by export_video_traces.py; every number is taken from
the result reports listed in README.md.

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
    BUILD, COLS, GH, GW, OUT, PANEL, ROWS, SR, W, H, FPS, Clip, Screen, action_log, background, big_number,
    draw_map, draw_screen, header, memory_panel, nz, overlay, place, seen_first, seg, sq, sweep, write_wav,
)


def centred_origin(ep):
    return base.MAP_COL + (8 - ep.n) * GW // 2, base.MAP_ROW + (8 - ep.n) * GH // 2


base.map_origin = centred_origin
map_origin = centred_origin
END = 60.0

# ----------------------------------------------------------------------------- clips (real replays)
A = Clip("task_baseline_6x6", [(3.3, 0), (6.2, 12)])
B = Clip("baseline_8x8_fail", [(9.0, 0), (10.2, 6), (12.0, 16), (12.6, 640)])
E = Clip("lstm_8x8_normal", [(14.9, 0), (16.7, 18)])
F = Clip("lstm_8x8_wiped", [(19.1, 0), (19.9, 6), (20.8, 14), (21.2, 640)])
C6 = Clip("curriculum_6x6", [(24.6, 0), (26.0, 22)])
C7 = Clip("curriculum_7x7", [(26.6, 0), (27.9, 19)])
C8 = Clip("curriculum_8x8", [(28.5, 0), (29.6, 14)])
O = Clip("onehot_8x8", [(32.6, 0), (35.2, 25)])
G = Clip("loop_greedy", [(38.5, 0), (40.1, 15), (41.0, 30), (41.5, 640)])
S = Clip("loop_sample", [(42.3, 0), (43.3, 15), (44.3, 171)])
P = Clip("loop_sample_plan", [(44.8, 0), (47.0, 26)])
PLANNED = json.loads((base.ROOT / "artifacts/videos/traces/loop_sample_plan.json").read_text())["planned"]
CLIPS = (A, B, E, F, C6, C7, C8, O, G, S, P)

CAPTIONS = [
    (0.3, 2.6, "60 秒看懂：我们怎样让智能体走出陌生的房间"),
    (2.7, 4.6, "任务：拿钥匙 → 开门 → 走到终点"),
    (4.6, 6.4, "它只能看到面前 7×7 的亮区，走到终点才有奖励"),
    (6.4, 8.0, "基线 CNN+PPO：训练房间 6×6 成功率 91%"),
    (8.1, 14.0, "换到没见过的 8×8：它在门口反复开关门，直到超时"),
    (14.0, 16.8, "改进 1：加入 LSTM 记忆"),
    (16.8, 18.4, "它记住了看过的钥匙和门，6×6 升到 99%"),
    (18.4, 21.3, "擦掉记忆 → 立刻原地打转：它真的在用记忆"),
    (21.4, 23.8, "可 8×8 只有 55%，而且很看随机种子"),
    (23.8, 26.5, "改进 2：课程学习 —— 先练小房间，再混入 7×7"),
    (26.5, 29.6, "一开始就混着练？6×6 直接掉到 10%"),
    (29.6, 32.0, "分阶段练：8×8 从 55% 升到 89%"),
    (32.0, 35.2, "改进 3：one-hot 输入 —— 编号只是类别，不是大小"),
    (35.2, 38.0, "8×8 再到 92%，但种子 1 反而掉了 17 个点"),
    (38.0, 41.5, "贪心策略（总选概率最大的动作）还会原地打转"),
    (41.5, 44.5, "改进 4：按概率采样动作，掷个骰子跳出循环 → 99.1%"),
    (44.5, 48.0, "改进 5：看见终点就规划路线 → 99.9%（测试时规则，不改权重）"),
    (48.0, 51.3, "还没解决：高分依赖测试时技巧，纯贪心只有 91%"),
    (51.3, 54.5, "结果看种子（最差 80.5%），训练成本约 3 倍"),
    (54.5, 57.8, "下一步：把这些技巧学进训练，而不是测试时打补丁"),
    (57.8, END, "详细内容 → 见答辩"),
]
STAMPS = [(6.5, "91%", "训练房间 6×6", True, 7.95), (12.7, "48%", "陌生房间 8×8", False, 13.95),
          (16.9, "99%", "6×6 · 加记忆后", True, 18.35), (21.25, "18%", "8×8 · 擦掉记忆后", False, 22.3)]
CPS = 22  # caption typing speed (chars / s)


# ----------------------------------------------------------------------------- shared widgets
def caption(scr, t):
    for t0, t1, s in CAPTIONS:
        if t0 <= t < t1:
            shown = s[:int((t - t0) * CPS)]
            scr.put(2, ROWS - 1, ">", "green", 1.0, True)
            w = scr.text_cjk(4, ROWS - 1, shown, "text")
            if (t * 2.5) % 1 < 0.6:
                scr.put(4 + w, ROWS - 1, "█", "green")


def policy(scr, t, arch, tags=(), t_ins=None):
    scr.box(PANEL, 4, 44, 5, "policy", "dim")
    if arch == "cnn":
        scr.put(PANEL + 2, 6, "obs 7x7 -> CNN -> MLP -> PPO", "text")
    else:
        scr.put(PANEL + 2, 6, "obs 7x7 -> CNN -> ", "text")
        q = 1.0 if t_ins is None else seg(t, t_ins, t_ins + 0.4)
        if q > 0:
            scr.put(PANEL + 20, 6, "LSTM"[:max(1, int(4 * q))], "cyan", 1.0, True)
        if q >= 1:
            scr.put(PANEL + 24, 6, " -> PPO", "text")
            spin = "|/-\\"[int(t * 8) % 4]
            scr.put(PANEL + 20, 5, f"({spin})", "cyan", 1.0, True)
    x = PANEL + 2
    for label, color, t0 in tags:
        if t >= t0:
            n = int((t - t0) * 30)
            scr.put(x, 7, ("+ " + label)[:n], color, 1.0, True)
            x += len(label) + 4


def box_lines(scr, row, height, title, color="dim"):
    scr.box(PANEL, row, 44, height, title, color)


def bar(scr, col, row, label, value, t, t0, color, width=18, label_w=16, suffix=None, bold=False):
    q = seg(t, t0, t0 + 0.7)
    if t < t0:
        return
    scr.text_cjk(col, row, label, "text" if bold else "floor", 1.0)
    full = value / 100 * width * q
    blocks = "█" * int(full)
    scr.put(col + label_w, row, blocks, color, 1.0, True)
    scr.put(col + label_w + len(blocks), row, "░" * (width - len(blocks)), "dim")
    scr.put(col + label_w + width + 1, row, suffix or f"{value * q:5.1f}", color if bold else "text", 1.0, bold)


def transition(scr, t, t0, t1, old, t_old, new, t_new):
    """Old map scrambles away, new map decodes in (character noise)."""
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


def typed_lines(scr, t, lines, col=4, row=5, gap=2, cps=40):
    """[(t0, text, colour)] typed one after another like terminal output."""
    for k, (t0, s, color) in enumerate(lines):
        if t >= t0:
            scr.text_cjk(col, row + k * gap, s[:int((t - t0) * cps) + 1], color)


def stamps(scr, t):
    for t0, num, label, ok, t1 in STAMPS:
        if t0 <= t < t1:
            big_number(scr, t, t0, num, label, ok)


DIE = {1: ["       ", "   o   ", "       "], 2: [" o     ", "       ", "     o "], 3: [" o     ", "   o   ", "     o "],
       4: [" o   o ", "       ", " o   o "], 5: [" o   o ", "   o   ", " o   o "], 6: [" o   o ", " o   o ", " o   o "]}


def die(scr, col, row, t, t0, t1):
    face = 5 if t >= t1 else random.Random(int(t * 18)).randint(1, 6)
    shake = 0 if t >= t1 or t < t0 else random.Random(int(t * 30)).choice((-1, 0, 1))
    for k, line in enumerate(DIE[face]):
        scr.put(col + shake, row + k, "[" + line + "]", "text", 1.0, True)


def plan_path(clip, t):
    """Shortest path to the goal on the current grid, shown while the planner is driving."""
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


ENC_OBJ = {"wall": 2, "empty": 1, "door": 4, "key": 5, "goal": 8}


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


# ----------------------------------------------------------------------------- sections
def s0_boot(scr, t):
    scr.put(2, 1, "MiniGrid :: DoorKey", "green", 1.0, True)
    scr.put(2, 2, "-" * (COLS - 4), "faint")
    typed_lines(scr, t, [(0.2, "$ python explain.py --env MiniGrid-DoorKey --agents 5", "green"),
                         (0.9, "  loading checkpoints ...................... ok", "text"),
                         (1.4, "  replays = real episodes from saved models", "floor"),
                         (1.9, "  AIAA 4220 · Project 3 · 60 s overview", "cyan")], row=6, cps=90)


def s1_task(scr, t):
    header(scr, t, "CNN+PPO baseline", "6x6 train", A)
    if t < 3.2:
        transition(scr, t, 2.6, 3.2, None, 0, A, 3.3)
    else:
        draw_map(scr, A, t, mood="happy" if A.u(t) >= A.ep.steps else "normal")
    policy(scr, t, "cnn")
    memory_panel(scr, t, False)
    action_log(scr, A, t)


def s2_baseline(scr, t):
    header(scr, t, "CNN+PPO baseline", "8x8 unseen", B if t >= 8.9 else None)
    if t < 8.9:
        transition(scr, t, 8.0, 8.9, A, 6.2, B, 9.0)
    else:
        draw_map(scr, B, t, mood="dizzy" if B.u(t) > 8 else "normal")
    policy(scr, t, "cnn")
    memory_panel(scr, t, False)
    action_log(scr, B, t)


def s3_memory(scr, t):
    if t < 18.4:
        header(scr, t, "CNN+LSTM", "8x8 unseen", E if t >= 14.8 else None)
        first = seen_first(E, t)
        mem = {cell: seg(t, t0, t0 + 0.4) for cell, t0 in first.items()}
        draw_map(scr, E, t, memory=mem, mood="happy" if E.u(t) >= E.ep.steps else "normal", agent=t >= 14.6)
        icons = [(k, first[c]) for k, c in (("key", E.ep.key), ("door", E.ep.door)) if c in first]
        memory_panel(scr, t, True, icons)
        action_log(scr, E, t)
    elif t < 19.1:
        header(scr, t, "CNN+LSTM", "8x8 unseen", None)
        first = seen_first(E, 16.7)
        ox, _ = map_origin(E.ep)
        col = sweep(scr, t, 18.4, 18.95, E.ep)
        mem = {c: (0.0 if col is None or ox + c[0] * GW + 3 < col else 1.0) for c in first} if t < 18.95 else {}
        draw_map(scr, E, 16.7, memory=mem, mood="happy", trail=False)
        sweep(scr, t, 18.4, 18.95, E.ep)
        memory_panel(scr, t, True, [("key", 0), ("door", 0)], wipe=seg(t, 18.45, 18.9))
        action_log(scr, E, 16.7)
    else:
        header(scr, t, "CNN+LSTM, wiped", "8x8 unseen", F)
        draw_map(scr, F, t, mood="dizzy" if F.u(t) > 7 else "normal")
        memory_panel(scr, t, True, [])
        if t < 22.3:
            action_log(scr, F, t)
        else:
            box_lines(scr, 16, 7, "8x8 · LSTM per seed", "dim")
            for k, (seed, v) in enumerate(((0, 76), (1, 79), (2, 9))):
                bar(scr, PANEL + 2, 17 + k, f"seed {seed}", v, t, 22.4 + k * 0.15, "cyan" if v > 50 else "red",
                    width=20, label_w=8)
            scr.put(PANEL + 2, 21, "also tried: 4-frame stack, bigger MLP -> no", "floor", seg(t, 22.9, 23.2))
    policy(scr, t, "lstm", t_ins=14.0)


def s4_curriculum(scr, t):
    tags = [("curriculum", "orange", 24.0)]
    if t < 24.5:
        clip, tc = None, None
        transition(scr, t, 23.8, 24.5, F, 21.2, C6, 24.6)
    elif t < 26.5:
        clip = C6
        draw_map(scr, C6, t, mood="happy" if C6.u(t) >= C6.ep.steps else "normal")
    elif t < 26.6:
        clip = None
        transition(scr, t, 26.1, 26.6, C6, 26.0, C7, 26.6)
    elif t < 28.4:
        clip = C7
        draw_map(scr, C7, t, mood="happy" if C7.u(t) >= C7.ep.steps else "normal")
    elif t < 28.5:
        clip = None
        transition(scr, t, 28.0, 28.5, C7, 27.9, C8, 28.5)
    else:
        clip = C8
        draw_map(scr, C8, t, mood="happy" if C8.u(t) >= C8.ep.steps else "normal")
    room = {C6: "6x6 (stage 1)", C7: "7x7 (stage 2)", C8: "8x8 unseen"}.get(clip, "...")
    header(scr, t, "LSTM+curriculum", room, clip)
    policy(scr, t, "lstm", tags)
    box_lines(scr, 10, 5, "training schedule (1M steps)")
    q = seg(t, 24.2, 26.2)
    fill = int(38 * q)
    scr.put(PANEL + 2, 11, "0" + " " * 17 + "500k" + " " * 15 + "1M", "dim")
    scr.put(PANEL + 2, 12, "[", "dim")
    for k in range(38):
        if k < fill:
            scr.put(PANEL + 3 + k, 12, "=", "cyan" if k < 19 else "orange", 1.0, True)
    scr.put(PANEL + 41, 12, "]", "dim")
    if q > 0.2:
        scr.put(PANEL + 4, 13, "6x6 only", "cyan")
    if q > 0.7:
        scr.put(PANEL + 22, 13, "6x6 + 7x7 mixed", "orange")
    box_lines(scr, 16, 6, "ablation")
    if t >= 26.6:
        scr.put(PANEL + 2, 17, "staged: 6x6 first, then mix", "text")
        scr.put(PANEL + 35, 17, "[ OK ]", "green", 1.0, True)
    if t >= 27.0:
        scr.put(PANEL + 2, 19, "mixed from step 0", "text")
        scr.text_cjk(PANEL + 20, 19, "6×6 → 10%", "red")
        scr.put(PANEL + 35, 19, "[FAIL]", "red", 1.0 if (t * 3) % 1 < 0.7 or t > 28.5 else 0.3, True)
    if t >= 29.7:
        box_lines(scr, 23, 9, "8x8 zero-shot · same 300 eps", "green")
        for k, (lab, v, colr, bold) in enumerate((("CNN", 42.3, "floor", False), ("CNN + 课程", 60.7, "orange", False),
                                                    ("LSTM", 55.3, "floor", False), ("LSTM + 课程", 88.7, "green", True))):
            bar(scr, PANEL + 2, 25 + k + (k >= 2), lab, v, t, 29.8 + k * 0.2, colr, width=17, label_w=13, bold=bold)


def s5_onehot(scr, t):
    tags = [("curriculum", "orange", 0), ("one-hot", "cyan", 32.2)]
    if t < 32.6:
        transition(scr, t, 32.0, 32.6, C8, 29.6, O, 32.6)
        clip = None
    else:
        clip = O
        draw_map(scr, O, t, mood="happy" if O.u(t) >= O.ep.steps else "normal")
    header(scr, t, "LSTM+curr+one-hot", "8x8 unseen", clip)
    policy(scr, t, "lstm", tags)
    box_lines(scr, 10, 6, "what the agent sees in front")
    if t >= 32.6:
        name, (o, c, s) = front_cell(O, t)
        scr.put(PANEL + 2, 11, f"front cell: {name:<5}  [{o}, {c}, {s}]", "text", 1.0, True)
        scr.put(PANEL + 21, 12, "(obj, color, state)", "dim")
        if t >= 33.3:
            bits = lambda n, k: "".join("1" if i == k else "0" for i in range(n))
            q = seg(t, 33.3, 33.9)
            scr.put(PANEL + 2, 13, "one-hot:", "dim")
            for col, label, b, colr in ((11, "obj", bits(11, o), "key"), (24, "col", bits(6, c), "orange"),
                                        (32, "st", bits(3, s), "cyan")):
                scr.put(PANEL + col, 13, b[:max(1, int(len(b) * q))], colr, 1.0, True)
            scr.put(PANEL + 2, 14, "IDs are labels, not sizes", "floor", seg(t, 33.9, 34.3))
    action_log(scr, O, max(t, 32.6))
    if t >= 35.3:
        box_lines(scr, 23, 9, "8x8 zero-shot · same 300 eps", "green")
        bar(scr, PANEL + 2, 25, "LSTM + 课程", 88.7, t, 35.4, "floor", width=17, label_w=14)
        bar(scr, PANEL + 2, 27, "+ one-hot", 92.0, t, 35.7, "green", width=17, label_w=14, bold=True)
        if t >= 36.4:
            scr.text_cjk(PANEL + 2, 29, "但种子 1：98% → 81%", "red", 1.0 if (t * 3) % 1 < 0.7 or t > 37.4 else 0.4)


def s6_sampling(scr, t):
    tags = [("one-hot", "cyan", 0), ("sample", "orange", 41.6), ("planner", "green", 44.6)]
    if t < 38.45:
        clip = None
        transition(scr, t, 38.0, 38.45, O, 35.2, G, 38.5)
    elif t < 41.6:
        clip = G
        draw_map(scr, G, t, mood="dizzy" if G.u(t) > 18 else "normal")
    elif t < 42.3:
        clip = None
        draw_map(scr, G, 41.5, mood="dizzy", trail=False)
    elif t < 44.7:
        clip = S
        draw_map(scr, S, t, mood="happy" if S.u(t) >= S.ep.steps else "normal")
    else:
        clip = P
        draw_map(scr, P, t, mood="happy" if P.u(t) >= P.ep.steps else "normal")
        ox, oy = map_origin(P.ep)
        for k, (i, j) in enumerate(plan_path(P, t)):
            scr.put(ox + i * GW + 3, oy + j * GH + 1, "*", "green", 0.6 + 0.4 * ((t * 6 + k) % 2 > 1), True)
    mode = {G: "greedy", S: "sample", P: "sample+plan"}.get(clip, "")
    header(scr, t, "one-hot LSTM", f"8x8 {mode}" if mode else "8x8 unseen", clip)
    policy(scr, t, "lstm", tags)
    box_lines(scr, 10, 6, "action choice")
    if t < 41.6:
        scr.put(PANEL + 2, 12, "greedy: always the most likely action", "text")
        scr.put(PANEL + 2, 13, "-> same state, same action, forever", "red", seg(t, 40.4, 40.8))
    else:
        die(scr, PANEL + 3, 11, t, 41.6, 42.3)
        scr.put(PANEL + 14, 12, "sample from pi(a|s)", "orange", 1.0, True)
        if t >= 44.6:
            scr.put(PANEL + 14, 13, "goal seen -> plan path", "green", 1.0, True)
            scr.put(PANEL + 14, 14, "(rule, weights unchanged)", "floor")
    clip_for_log = clip or (G if t < 42.3 else S)
    tl = t if clip else (41.5 if t < 42.3 else 44.3)
    action_log(scr, clip_for_log, tl)
    if clip is P:
        u = P.u(t)
        for k in range(max(0, u - 5), u):
            if PLANNED[k]:
                scr.put(PANEL + 17, 17 + k - max(0, u - 5), "<< plan    ", "green", 0.9)
    if t >= 41.7:
        box_lines(scr, 23, 9, "8x8 · 5 seeds x 200 maps", "green")
        bar(scr, PANEL + 2, 25, "greedy", 91.2, t, 41.8, "floor", width=17, label_w=13)
        bar(scr, PANEL + 2, 27, "sampled", 99.1, t, 44.2, "orange", width=17, label_w=13, bold=True)
        bar(scr, PANEL + 2, 29, "+ planner", 99.9, t, 46.4, "green", width=17, label_w=13, bold=True)


def s7_limits(scr, t):
    scr.put(2, 1, "MiniGrid :: DoorKey", "green", 1.0, True)
    scr.put(24, 1, "|  known issues", "red", 1.0, True)
    scr.put(2, 2, "-" * (COLS - 4), "faint")
    typed_lines(scr, t, [(48.1, "$ python known_issues.py", "green"),
                         (48.6, "[!] 高分依赖测试时技巧    greedy 91.2%  ->  sampled 99.1%  ->  + planner 99.9%", "red"),
                         (51.4, "[!] 对随机种子很敏感      greedy 8x8 per training seed:", "red")], row=5, gap=2)
    for k, v in enumerate((98.0, 85.0, 96.5, 80.5, 96.0)):
        bar(scr, 10, 11 + k, f"seed {k}", v, t, 51.8 + k * 0.12, "red" if v < 90 else "floor", width=40, label_w=9,
            bold=v < 90)
    typed_lines(scr, t, [(52.9, "[!] 训练成本约 3 倍        LSTM ≈ 40 min  vs  CNN ≈ 13 min  per 1M-step run", "red")],
                row=17)
    typed_lines(scr, t, [(53.4, "[i] 只在 DoorKey 上验证，最大 8×8；LSTM 学得也更慢", "floor")], row=19)


def s8_next(scr, t):
    scr.put(2, 1, "MiniGrid :: DoorKey", "green", 1.0, True)
    scr.put(24, 1, "|  next steps", "green", 1.0, True)
    scr.put(2, 2, "-" * (COLS - 4), "faint")
    typed_lines(scr, t, [(54.6, "$ cat TODO", "green"),
                         (55.1, "[ ] 训练时就屏蔽无效动作        (原型和测试已就绪)", "text"),
                         (55.9, "[ ] 把上一步动作输入 LSTM      (让它察觉自己在打转)", "text"),
                         (56.7, "[ ] 防打转的探索奖励            (惩罚反复回到同一状态)", "text")], row=5, gap=2)
    if t >= 57.8:
        q = seg(t, 57.8, 58.3)
        rnd = random.Random(int(t * 25))
        x = 22
        for ch in "SLIDES":
            for r, line in enumerate(FONT5.get(ch, FONT5["?"])):
                out = "".join(("██" if q >= 1 else rnd.choice("#%&*") * 2) if p == "#" else "  " for p in line)
                scr.put(x, 15 + r, out, "green", 1.0, True)
            x += 12
        if q >= 1:
            scr.put(x + 2, 17, "-->", "green", 1.0 if (t * 2) % 1 < 0.6 else 0.3, True)


FONT5 = {
    "S": [" ####", "#    ", " ### ", "    #", "#### "], "E": ["#####", "#    ", "#### ", "#    ", "#####"],
    "T": ["#####", "  #  ", "  #  ", "  #  ", "  #  "], "H": ["#   #", "#   #", "#####", "#   #", "#   #"],
    "A": [" ### ", "#   #", "#####", "#   #", "#   #"], "L": ["#    ", "#    ", "#    ", "#    ", "#####"],
    "K": ["#   #", "#  # ", "###  ", "#  # ", "#   #"], "?": [" ### ", "#   #", "  ## ", "     ", "  #  "],
    "I": ["#####", "  #  ", "  #  ", "  #  ", "#####"], "D": ["#### ", "#   #", "#   #", "#   #", "#### "],
}

SECTIONS = [(0.0, s0_boot), (2.6, s1_task), (8.0, s2_baseline), (14.0, s3_memory), (23.8, s4_curriculum),
            (32.0, s5_onehot), (38.0, s6_sampling), (48.0, s7_limits), (54.5, s8_next)]


def build(t):
    scr = Screen()
    fn = [f for t0, f in SECTIONS if t >= t0][-1]
    fn(scr, t)
    stamps(scr, t)
    caption(scr, t)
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
    for t0 in (2.6, 8.0, 23.8, 26.1, 28.0, 32.0, 38.0):
        place(y, t0, nz(0.6, 0.1, 4, int(t0)))
    place(y, 18.4, nz(0.55, 0.16, 4, 2))
    for k in range(10):
        place(y, 41.6 + k * 0.065, nz(0.03, 0.12, 80, 40 + k))
    place(y, 42.3, sq(784, 0.12, 0.12, 12, 0.25))
    for t0 in (14.0, 24.0, 32.2, 41.6, 44.6):
        for n, f in enumerate((392, 523, 659)):
            place(y, t0 + n * 0.08, sq(f, 0.1, 0.09, 14, 0.25))
    for t0, t1, s in CAPTIONS:
        for k in range(len(s)):
            tk = t0 + k / CPS
            if tk < t1:
                place(y, tk, nz(0.012, 0.045, 200, k))
    for t0, lines in ((0.2, 4), (48.1, 3), (52.9, 2), (54.6, 4)):
        for k in range(int(lines * 1.2 * 20)):
            place(y, t0 + k * 0.05, nz(0.01, 0.03, 220, k + 7))
    return y


def music():
    n = int((END + 1) * SR)
    y = np.zeros(n)
    beat = 60 / 120
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    prog = [[57, 60, 64], [53, 57, 60], [55, 59, 62], [52, 55, 59]]
    for b in range(int(END / beat) + 2):
        t0 = b * beat
        if t0 > END:
            break
        ch = prog[(b // 4) % 4]
        place(y, t0, sq(hz(ch[0] - 24), 0.4, 0.07, 5, 0.5))
        for k in range(4):
            place(y, t0 + k * beat / 4, sq(hz(ch[k % 3] + 12), 0.1, 0.03, 18, 0.125))
        if 14 <= t0 < 48 and b % 2 == 1:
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
        overlay(c, t)

    if args.stills:
        d = OUT / "explainer_stills"
        d.mkdir(parents=True, exist_ok=True)
        for t in (2.2, 5.0, 7.5, 11.5, 13.5, 16.0, 18.0, 18.7, 21.8, 23.5, 25.5, 27.5, 31.5, 34.5, 37.5, 40.5,
                  42.0, 43.5, 46.0, 47.8, 50.5, 54.0, 57.0, 59.5):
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
