// Scene 1 · cold open and title (Member 1)
// The first 8×8 test map: the baseline picks up the key at step 3, opens the
// door at step 6, then toggles the door until the 640-step timeout. The figure
// steps back and the title takes the left half.
import { put, io, rise, fade, vis, hls, cascade, draw, clamp, lerp, ease, smooth, COL, DATA, makeWorld, simulate, at, svgIn, svgVis, fig, s, int } from './kit.js';
import { doorwayCamera } from '../world.js';
import { TEAM } from '../team.js';

export const CELL = 80;
export const MAP_X = 640, MAP_Y = 150;
// timeline with a marked axis break: steps 0–10 spread out, 10–640 compressed
export const TLX = 560, TLW = 800;
export const tlx = (st) => TLX + (st <= 10 ? (st / 10) * 240 : 268 + ((st - 10) / 630) * (TLW - 268));

// a reusable episode timeline: ruler, break mark, key/door ticks, moving cursor
export function episodeTimeline(svg, y, { x0 = TLX, w = TLW, end = 640, color = COL.ink } = {}) {
  const X = (st) => x0 + (st <= 10 ? (st / 10) * (w * 0.3) : w * 0.335 + ((st - 10) / (end - 10)) * (w * 0.665));
  const g = s('g', { style: 'visibility:hidden' });
  svg.append(g);
  const base1 = s('line', { x1: X(0), y1: y, x2: X(10), y2: y, stroke: COL.ink3, 'stroke-width': 2 });
  const base2 = s('line', { x1: X(10) + w * 0.035, y1: y, x2: X(end), y2: y, stroke: COL.ink3, 'stroke-width': 2 });
  const brk = s('path', { d: `M${X(10) + 4},${y + 9} l8,-18 M${X(10) + 14},${y + 9} l8,-18`, stroke: COL.ink3, 'stroke-width': 1.6, fill: 'none' });
  g.append(base1, base2, brk);
  const tick = (st, lab, big) => {
    g.append(s('line', { x1: X(st), y1: y - (big ? 8 : 5), x2: X(st), y2: y + (big ? 8 : 5), stroke: COL.ink3, 'stroke-width': 1.6 }));
    const t = s('text', { x: X(st), y: y + 32, 'text-anchor': 'middle', 'font-size': 18, fill: COL.ink3, 'font-family': 'var(--mono)' });
    t.textContent = lab;
    g.append(t);
  };
  tick(0, '0', true); tick(10, '10'); tick(end, String(end), true);
  const lab = s('text', { x: X(0) - 18, y: y + 6, 'text-anchor': 'end', 'font-size': 18, fill: COL.ink3, 'font-family': 'var(--mono)', 'letter-spacing': '.12em' });
  lab.textContent = 'STEP';
  g.append(lab);
  const fill = s('line', { x1: X(0), y1: y, x2: X(0), y2: y, stroke: color, 'stroke-width': 5, 'stroke-linecap': 'round' });
  const fill2 = s('line', { x1: X(10) + w * 0.035, y1: y, x2: X(10) + w * 0.035, y2: y, stroke: color, 'stroke-width': 5, 'stroke-linecap': 'round' });
  g.append(fill, fill2);
  const cur = s('circle', { cx: X(0), cy: y, r: 9, fill: COL.card, stroke: color, 'stroke-width': 3.5 });
  g.append(cur);
  const marks = {};
  const mark = (id, st, text) => {
    const m = s('g', { style: 'visibility:hidden' });
    m.append(s('line', { x1: X(st), y1: y - 12, x2: X(st), y2: y - 40, stroke: COL.ink, 'stroke-width': 2 }));
    const tt = s('text', { x: X(st), y: y - 50, 'text-anchor': 'middle', 'font-size': 19, fill: COL.ink, 'font-weight': 600 });
    tt.textContent = text;
    m.append(tt);
    g.append(m);
    marks[id] = { m, st };
  };
  return {
    g, X, mark,
    set(a, st, markerOpacity = {}) {
      svgVis(g, a);
      const e1 = X(Math.min(st, 10)), e2 = st > 10 ? X(st) : X(10) + w * 0.035;
      fill.setAttribute('x2', e1.toFixed(1));
      fill2.setAttribute('x2', e2.toFixed(1));
      fill2.style.visibility = st > 10 ? 'visible' : 'hidden';
      cur.setAttribute('cx', X(st).toFixed(1));
      for (const k in marks) { const { m, st: ms } = marks[k]; const p = markerOpacity[k] ?? clamp((st - ms) / 0.8); m.style.visibility = p > 0 ? 'visible' : 'hidden'; m.style.opacity = String(p); m.style.transform = `translate(0,${(1 - p) * 8}px)`; }
    },
  };
}

export default {
  id: 'open', chapter: 'a1', speaker: 'M1', budget: 20, hud: false,
  src: '<b>Fig. 1</b> artifacts/videos/traces/baseline_8x8_fail.json — first 8×8 final-test failure of baseline seed 1 · episode seed 2000000 · deterministic (greedy) actions · checkpoint sha256 87f5ee93…',
  beats: [
    { id: '1a', dur: 7.5, pdf: true, note: '（暗场后先停 2 秒让观众看画面）大家看屏幕上的智能体：第 3 步拿钥匙，第 6 步开门，之后再没前进一格，在门前反复开关门，一直到 640 步超时。' },
    { id: '1b', dur: 3.2, pdf: true, note: '大家好，我们是 [成员 1]、[成员 2] 和 [成员 3]，汇报 MiniGrid 赛道。我们的研究问题是：对局部可观测的智能体，加入循环记忆能否提高任务完成率？' },
  ],
  redline: '不要说“它忘了门在哪”——只描述行为：开门后在门前反复开关门。',
  mount(ctx) {
    const { front } = ctx;
    const sim = simulate(DATA.traces.ppo_s1);
    // figure group (moves as one in 1b)
    const F = document.createElement('div');
    F.className = 'layer';
    front.append(F);
    const svg = svgIn(F);
    const world = makeWorld(svg, 'm8', { x: MAP_X, y: MAP_Y, cell: CELL, trails: [{ color: COL.ppo, width: 0.08 }] });
    const camera = doorwayCamera(svg, world);
    const cap = fig(F, 960, MAP_Y + 8 * CELL + 26, 1, 'PPO baseline (seed 1) on the first unseen 8×8 test map · greedy actions', { anchor: 'tc' });
    const tsvg = svgIn(front);
    const tl = episodeTimeline(tsvg, 925, {});
    tl.mark('key', 3, 'key');
    tl.mark('door', 6, 'door');
    const toggleL = put(F, 'div.mono', { x: MAP_X - 36, y: MAP_Y + 2.5 * CELL, anchor: 'cr', style: `font-size:26px;font-weight:500;color:${COL.ink};text-align:right` });
    const lead = s('path', { d: `M${MAP_X - 26},${MAP_Y + 2.5 * CELL} H${MAP_X - 6}`, stroke: COL.ink, "stroke-width": 2, fill: 'none' });
    svg.append(lead);
    const stepL = put(front, 'div.mono', { x: 1360, y: 878, anchor: 'br', style: `font-size:22px;color:${COL.ink2}` });
    const endL = put(front, 'div.mono', { x: 1360, y: 960, anchor: 'tr', style: `font-size:24px;font-weight:500;color:${COL.note};border-bottom:2px solid ${COL.note};padding-bottom:4px`, html: '× timeout · step 640 · reward 0' });

    // title (left half)
    const kick = put(front, 'div.kick', { x: 120, y: 250, html: 'AIAA 4220 · Project 3 · <b>MiniGrid track</b>' });
    const title = put(front, 'div.h.xl', { x: 120, y: 296, w: 980, html: 'Does <em>memory</em> help an agent that only sees <span class="hl vw" style="background-image:linear-gradient(var(--hi),var(--hi))">7×7</span>?' });
    const sub = put(front, 'div.lbl', { x: 120, y: 520, w: 860, style: `font-weight:400;color:${COL.ink2};line-height:1.42`, html: 'One controlled change to PPO — a recurrent policy — trained and tested under one fixed protocol, three seeds.' });
    const rule = put(front, 'div', { x: 120, y: 660, w: 860, h: 1, style: `background:${COL.rule};transform-origin:0 50%` });
    const mem = TEAM.map((m, i) => put(front, 'div', { x: 120 + i * 300, y: 690, html: `<div style="font:600 27px/1.2 var(--serif);color:${COL.ink}">${m.name}</div><div class="mono" style="font-size:18px;color:${COL.ink3};margin-top:8px">${m.sid}</div>` }));
    const course = put(front, 'div.small', { x: 120, y: 800, html: 'Final Simulation Project · MiniGrid DoorKey · PPO vs PPO-LSTM' });

    return (T) => {
      // 1a ---------------------------------------------------------------
      const appear = T.P('1a', 0, 0.1);
      const unlock = sim.trace.door;
      const last = sim.n - 1;
      const st = unlock * T.L('1a', 0.08, 0.40)
        + 2 * T.L('1a', 0.56, 0.68)
        + (last - unlock - 2) * T.P('1a', 0.68, 0.89, ease.in);
      const closeUp = T.P('1a', 0.46, 0.59, ease.inOut) * (1 - T.P('1b', 0, 0.5, ease.inOut));
      camera.set(closeUp);
      // The doorway lands at the centre of this crop; keep its margin label level.
      const labelShift = (sim.map.size / 2 - sim.map.door[1] - 0.5) * CELL * closeUp;
      toggleL.style.top = (MAP_Y + 2.5 * CELL + labelShift) + 'px';
      lead.setAttribute('transform', `translate(0,${labelShift})`);
      const ff = st > 6.01;
      const A = at(sim, st);
      // decimated door flicker while fast-forwarding (≤ 2.5 changes per second)
      if (st > unlock + 2 && st < last - 0.5) A.door = Math.floor(T.t * 2.5) % 2 ? 'open' : 'closed';
      world.set(A);
      world.trail(0, sim, st);
      // 1b: the figure steps back to the right half
      const back = T.P('1b', 0, 0.5, ease.inOut);
      const sc = lerp(1, 0.66, back);
      rise(F, appear, { dy: 20, blur: 6, s0: 1 });
      F.style.transformOrigin = '0 0';
      F.style.transform = `translate(${lerp(0, 1420 - 960 * sc, back).toFixed(1)}px,${(lerp(0, 560 - 470 * sc, back) + 20 * (1 - appear)).toFixed(1)}px) scale(${sc.toFixed(4)})`;
      // the 7×7 window appears with the word "7×7" in the title
      const vw = T.P('1b', 0.55, 0.95);
      world.view(A, vw);
      fade(cap, appear * (1 - T.P('1b', 0, 0.3)));
      // timeline and labels
      const tlOut = T.P('1b', 0, 0.3);
      tl.set(T.P('1a', 0.04, 0.16) * (1 - tlOut), st, { door: T.P('1a', 0.40, 0.44) });
      stepL.textContent = `step ${String(Math.round(st)).padStart(3, ' ')} / 640`;
      fade(stepL, T.P('1a', 0.04, 0.16) * (1 - tlOut));
      const tg = sim.trace.actions.slice(6, Math.floor(st)).filter((a) => a === 5).length;
      toggleL.textContent = `toggle door × ${tg}`;
      const tgA = (ff ? clamp((st - 6) / 6) : 0) * (1 - T.P('1b', 0, 0.3));
      fade(toggleL, tgA);
      svgVis(lead, tgA * 0.7);
      io(endL, T.P('1a', 0.89, 0.95), tlOut, { dy: 6, blur: 0 });
      // 1b title --------------------------------------------------------
      io(kick, T.P('1b', 0.3, 0.6), 0, { dy: 8, blur: 0 });
      cascade(title, T.L('1b', 0.32, 0.8));
      hls(title, T.P('1b', 0.6, 0.95));
      io(sub, T.P('1b', 0.45, 0.8));
      const rp = T.P('1b', 0.55, 0.9, ease.inOut);
      if (vis(rule, rp)) { rule.style.opacity = '1'; rule.style.transform = `scaleX(${rp})`; }
      mem.forEach((m, i) => io(m, T.P('1b', 0.6 + i * 0.07, 0.9 + i * 0.03)));
      io(course, T.P('1b', 0.8, 1));
    };
  },
};
