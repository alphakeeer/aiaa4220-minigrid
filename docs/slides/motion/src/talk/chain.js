// The LSTM unrolled over real time steps of one episode (PPO-LSTM seed 0, first
// 8×8 test map): the observation it received at each step, the hidden state h
// passed along, and the action it took. Scene 5b builds it; scene 7b redraws it
// at the same place and wipes h before every action.
import { s, clamp, lerp, ease, draw } from './core.js';
import { COL } from './styles.js';
import { DATA } from './data.js';
import { simulate, at, viewCells, obsThumb } from './world.js';

const ACT = ['turn left', 'turn right', 'forward', 'pick up', 'drop', 'toggle', 'done'];
export const CH = { steps: [0, 2, 5, 8, 12, 17], x0: 250, dx: 250, yT: 360, yB: 650, c: 18 };

export function makeChain(svg, key = 'lstm_s0') {
  const sim = simulate(DATA.traces[key]);
  const { steps, x0, dx, yT, yB, c } = CH;
  const root = s('g');
  svg.append(root);
  const txt = (g, x, y, str, o = {}) => { const t = s('text', { x, y, 'text-anchor': o.anchor || 'middle', 'font-size': o.size || 20, fill: o.fill || COL.ink2, 'font-weight': o.weight || 500, 'font-family': o.mono ? 'var(--mono)' : 'var(--sans)' }); t.innerHTML = str; g.append(t); return t; };
  const cells = steps.map((st, k) => {
    const x = x0 + k * dx;
    const g = s('g', { style: 'visibility:hidden' });
    root.append(g);
    const A = at(sim, st);
    obsThumb(g, viewCells(sim.map, A), x - 3.5 * c, yT, c);
    txt(g, x, yT - 18, `t = ${st}`, { mono: true, size: 19, fill: COL.ink3 });
    const ob = s('path', { d: `M${x},${yT + 7 * c + 8} V${yB - 46}`, stroke: COL.ink3, 'stroke-width': 2, fill: 'none', 'marker-end': '' });
    g.append(ob, s('path', { d: `M${x - 6},${yB - 54} L${x},${yB - 45} L${x + 6},${yB - 54}`, stroke: COL.ink3, 'stroke-width': 2, fill: 'none' }));
    const box = s('rect', { x: x - 70, y: yB - 40, width: 140, height: 80, rx: 10, fill: COL.lstmS, stroke: COL.lstm, 'stroke-width': 2.4 });
    const hatch = s('rect', { x: x - 70, y: yB - 40, width: 140, height: 80, rx: 10, fill: `url(#chainHatch-${key})`, style: 'visibility:hidden' });
    g.append(box, hatch);
    const bl = txt(g, x, yB + 8, 'LSTM', { size: 22, fill: COL.lstmD, weight: 600 });
    const act = sim.trace.actions[st];
    g.append(s('path', { d: `M${x},${yB + 42} V${yB + 84}`, stroke: COL.ink3, 'stroke-width': 2, fill: 'none' }));
    const at_ = txt(g, x, yB + 112, ACT[act], { size: 20, fill: COL.ink });
    const zero = txt(g, x, yB + 8, 'h ← 0', { size: 22, fill: COL.note, weight: 600, mono: true });
    zero.style.visibility = 'hidden';
    return { g, x, box, hatch, bl, zero, act: at_ };
  });
  const defs = s('defs');
  defs.innerHTML = `<pattern id="chainHatch-${key}" width="10" height="10" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="10" height="10" fill="${COL.card}"/><line x1="0" y1="0" x2="0" y2="10" stroke="${COL.note}" stroke-width="2" opacity=".45"/></pattern>`;
  svg.append(defs);
  // h arrows between cells, plus one leading in from t = 0
  const hs = steps.map((st, k) => {
    const xa = k === 0 ? x0 - dx * 0.55 : x0 + (k - 1) * dx + 70, xb = x0 + k * dx - 70;
    const g = s('g', { style: 'visibility:hidden' });
    const line = s('path', { d: `M${xa},${yB} H${xb - 4}`, pathLength: 1, stroke: COL.lstm, 'stroke-width': 3.2, fill: 'none' });
    const head = s('path', { d: `M${xb - 12},${yB - 7} L${xb - 2},${yB} L${xb - 12},${yB + 7}`, stroke: COL.lstm, 'stroke-width': 3.2, fill: 'none', 'stroke-linejoin': 'round' });
    const lab = txt(g, (xa + xb) / 2, yB - 14, 'h', { size: 20, fill: COL.lstmD, weight: 600 });
    const cut = s('path', { d: `M${(xa + xb) / 2 - 9},${yB - 9} l18,18 M${(xa + xb) / 2 + 9},${yB - 9} l-18,18`, stroke: COL.note, 'stroke-width': 3.2, style: 'visibility:hidden' });
    if (k === 0) lab.innerHTML = 'h = 0';
    g.append(line, head, cut);
    root.append(g);
    return { g, line, head, lab, cut, gap: k > 0 && steps[k] - steps[k - 1] > 1 };
  });
  // episode reset at the right edge
  const rx = x0 + steps.length * dx - 70;
  const reset = s('g', { style: 'visibility:hidden' });
  reset.append(s('line', { x1: rx, y1: yT - 40, x2: rx, y2: yB + 130, stroke: COL.ink2, 'stroke-width': 2, 'stroke-dasharray': '6 7' }));
  txt(reset, rx + 16, yT - 10, 'next episode', { size: 19, anchor: 'start', fill: COL.ink2 });
  txt(reset, rx + 16, yT + 18, 'h = 0', { size: 22, anchor: 'start', fill: COL.lstmD, weight: 600, mono: true });
  root.append(reset);

  return {
    root, cells, hs, sim,
    // p: build-up 0..1 · reset: reset marker 0..1 · wipe: eraser position 0..1 across the chain
    set({ p = 1, reset: rp = 0, wipe = -1, from = null } = {}) {
      cells.forEach((cl, k) => {
        const v = clamp((p - k * 0.1) / 0.35);
        cl.g.style.visibility = v > 0.002 ? 'visible' : 'hidden';
        cl.g.style.opacity = String(v);
        const e = ease.inOut(v);
        // from: a point the cells unfold out of (the LSTM block in the network figure)
        cl.g.style.transform = from
          ? `translate(${((from[0] - cl.x) * (1 - e)).toFixed(1)}px,${((from[1] - yB) * (1 - e)).toFixed(1)}px) scale(${lerp(0.6, 1, e).toFixed(3)})`
          : `translate(0,${((1 - ease.out(v)) * 14).toFixed(1)}px)`;
        cl.g.style.transformOrigin = `${cl.x}px ${yB}px`;
        const wiped = wipe >= 0 && wipe * (steps.length + 0.5) > k + 0.3;
        cl.hatch.style.visibility = wiped ? 'visible' : 'hidden';
        cl.bl.style.visibility = wiped ? 'hidden' : 'visible';
        cl.zero.style.visibility = wiped ? 'visible' : 'hidden';
      });
      hs.forEach((h, k) => {
        const v = clamp((p - k * 0.1 - 0.15) / 0.3);
        h.g.style.visibility = v > 0.002 ? 'visible' : 'hidden';
        draw(h.line, v); h.head.style.opacity = String(clamp(v * 3 - 2));
        const wiped = k > 0 && wipe >= 0 && wipe * (steps.length + 0.5) > k;
        h.cut.style.visibility = wiped ? 'visible' : 'hidden';
        h.line.style.stroke = wiped ? COL.fail : COL.lstm;
        h.head.style.stroke = wiped ? COL.fail : COL.lstm;
        h.lab.style.fill = wiped ? COL.ink4 : COL.lstmD;
      });
      reset.style.visibility = rp > 0.002 ? 'visible' : 'hidden';
      reset.style.opacity = String(rp);
    },
    eraserX(w) { return lerp(x0 - dx * 0.6, x0 + (steps.length - 0.4) * dx, w); },
  };
}
