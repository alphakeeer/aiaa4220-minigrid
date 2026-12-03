// The policy network as a left-to-right figure. Scenes 3 and 5 draw it at the
// same coordinates, so the LSTM is inserted into the very diagram the audience
// already knows. ins (0..1) opens the gap after the 128-D features and drops an
// LSTM into each branch.
import { s, clamp, lerp, ease } from './core.js';
import { COL } from './styles.js';

const Y = 580, YA = 455, YC = 705;
export const NET = { Y, YA, YC };

function block(g, x, y, w, h, { fill = COL.card, stroke = COL.ink2, rx = 6, sw = 1.6 } = {}) {
  const r = s('rect', { x: x - w / 2, y: y - h / 2, width: w, height: h, rx, fill, stroke, 'stroke-width': sw });
  g.append(r);
  return r;
}
function label(g, x, y, str, { size = 21, fill = COL.ink2, weight = 500, anchor = 'middle', mono = false } = {}) {
  const t = s('text', { x, y, 'text-anchor': anchor, 'font-size': size, fill, 'font-weight': weight, 'font-family': mono ? 'var(--mono)' : 'var(--sans)' });
  t.innerHTML = str;
  g.append(t);
  return t;
}

export function makeNet(svg) {
  const root = s('g', { transform: 'translate(150,560) scale(1.15) translate(-180,-580)' });
  svg.append(root);
  const parts = [];
  const part = (stage) => { const g = s('g', { style: 'visibility:hidden' }); root.append(g); parts.push([g, stage]); return g; };
  // edges sit under blocks
  const edgeG = s('g', { fill: 'none', stroke: COL.ink3, 'stroke-width': 2, 'stroke-linecap': 'round' });
  root.prepend(edgeG);

  // 0 · input: three stacked 7×7 sheets
  const inp = part(0);
  [2, 1, 0].forEach((k) => {
    const x = 180 + k * 14, y = Y - 70 - k * 14;
    inp.append(s('rect', { x, y, width: 140, height: 140, fill: COL.card, stroke: COL.ink2, 'stroke-width': 1.5 }));
    if (k === 0) for (let i = 1; i < 7; i++) inp.append(s('line', { x1: x + i * 20, y1: y, x2: x + i * 20, y2: y + 140, stroke: COL.rule, 'stroke-width': 1 }), s('line', { x1: x, y1: y + i * 20, x2: x + 140, y2: y + i * 20, stroke: COL.rule, 'stroke-width': 1 }));
  });
  label(inp, 264, Y + 108, 'obs 7×7×3', { mono: true, size: 20 });

  // 1 · three conv layers: depth = channels
  const conv = part(1);
  [[16, 470, 190], [32, 570, 160], [64, 680, 130]].forEach(([c, x, h]) => {
    const d = 10 + c * 0.45;
    conv.append(s('path', { d: `M${x - d / 2},${Y - h / 2} l${d},-${d * 0.6} v${h} l-${d},${d * 0.6}z`, fill: '#E9E4DA', stroke: COL.ink2, 'stroke-width': 1.4 }));
    block(conv, x - d / 2 - 0, Y, 2, h, { fill: COL.ink2, stroke: 'none', rx: 0 });
    label(conv, x, Y + h / 2 + 34, String(c), { mono: true, size: 20, fill: COL.ink });
  });
  label(conv, 575, Y - 150, 'Conv 2×2 + ReLU', { size: 21 });
  label(conv, 575, Y + 160, 'channels', { size: 18, fill: COL.ink3 });

  // 2 · 128-D feature vector
  const feat = part(2);
  for (let i = 0; i < 16; i++) feat.append(s('rect', { x: 795, y: Y - 128 + i * 16, width: 24, height: 14, rx: 2, fill: i % 3 === 0 ? '#CFC8BB' : '#E3DDD1' }));
  label(feat, 807, Y + 160, '128-D', { mono: true, size: 20, fill: COL.ink });
  label(feat, 807, Y - 150, 'features', { size: 21 });

  // 3 · branches (actor / critic) — positions depend on ins
  const br = part(3);
  const mlpA = block(br, 0, YA, 170, 92), mlpC = block(br, 0, YC, 170, 92);
  const mlpAt = label(br, 0, YA + 8, 'MLP 64→64', { size: 21, fill: COL.ink }), mlpCt = label(br, 0, YC + 8, 'MLP 64→64', { size: 21, fill: COL.ink });
  const actL = label(br, 0, YA - 66, 'actor', { size: 19, fill: COL.ink3, mono: true }), criL = label(br, 0, YC + 80, 'critic', { size: 19, fill: COL.ink3, mono: true });
  // outputs: 7 action probabilities, one value
  const piG = s('g');
  const probs = [0.05, 0.08, 0.52, 0.1, 0.03, 0.18, 0.04];
  probs.forEach((p, i) => piG.append(s('rect', { x: i * 16, y: -p * 110, width: 11, height: p * 110, fill: COL.ink2, rx: 1.5 })));
  piG.append(s('line', { x1: -4, y1: 0, x2: 112, y2: 0, stroke: COL.ink3, 'stroke-width': 1.5 }));
  br.append(piG);
  const piL = label(br, 0, YA + 52, '', { size: 20, anchor: 'start' });
  const PI0 = 'π(a | o<tspan dy="6" font-size="14">t</tspan><tspan dy="-6">) · 7 actions</tspan>';
  const PI1 = 'π(a | o<tspan dy="6" font-size="14">1:t</tspan><tspan dy="-6">) · 7 actions</tspan>';
  let piMode = -1;
  const vB = block(br, 0, YC, 74, 56, { fill: COL.card });
  const vT = label(br, 0, YC + 8, 'V', { size: 24, fill: COL.ink, weight: 600 });
  const vL = label(br, 0, YC + 58, 'value', { size: 20, anchor: 'start' });

  // 4 · inserted LSTMs
  const lstm = part(4);
  const mk = (y) => {
    const g = s('g');
    const r = block(g, 0, y, 150, 92, { fill: COL.lstmS, stroke: COL.lstm, sw: 2.4, rx: 10 });
    const t = label(g, 0, y + 8, 'LSTM 128', { size: 22, fill: COL.lstmD, weight: 600 });
    const loop = s('path', { d: `M-34,${y - 46} C-34,${y - 92} 34,${y - 92} 34,${y - 46}`, fill: 'none', stroke: COL.lstm, 'stroke-width': 2.6, 'stroke-linecap': 'round' });
    const hd = s('path', { d: `M26,${y - 58} L34,${y - 46} L42,${y - 59}`, fill: 'none', stroke: COL.lstm, 'stroke-width': 2.6, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
    const ht = label(g, 0, y - 96, 'h<tspan dy="6" font-size="15">t−1</tspan>', { size: 19, fill: COL.lstmD });
    const nw = s('g');
    nw.append(s('rect', { x: 46, y: y - 70, width: 56, height: 24, rx: 4, fill: COL.lstm }));
    label(nw, 74, y - 52, 'NEW', { size: 15, fill: '#fff', weight: 600, mono: true });
    g.append(loop, hd, nw);
    lstm.append(g);
    return { g, r, t, loop, hd, ht, nw };
  };
  const LA = mk(YA), LC = mk(YC);
  void LA.r; void LC.t;

  const edges = Array.from({ length: 9 }, () => { const p = s('path', { pathLength: 1 }); edgeG.append(p); return p; });
  const pulse = s('circle', { r: 8, fill: COL.ppo, style: 'visibility:hidden' });
  root.append(pulse);

  let lastIns = -1;
  function layout(ins) {
    if (Math.abs(ins - lastIns) < 1e-4) return;
    lastIns = ins;
    const sh = 230 * ease.inOut(ins);
    const xm = 1010 + sh, xo = 1210 + sh, xl = 1010;
    [mlpA, mlpC].forEach((r, i) => r.setAttribute('x', xm - 85));
    [mlpAt, mlpCt, actL, criL].forEach((t) => t.setAttribute('x', xm));
    piG.setAttribute('transform', `translate(${xo},${YA + 22})`);
    piL.setAttribute('x', xo); vL.setAttribute('x', xo - 10);
    const pm = ins > 0.5 ? 1 : 0;
    if (pm !== piMode) { piL.innerHTML = pm ? PI1 : PI0; piMode = pm; }
    vB.setAttribute('x', xo + 20 - 37); vT.setAttribute('x', xo + 20);
    const drop = 1 - ease.out(clamp(ins * 1.6 - 0.6));
    [LA, LC].forEach((L) => { L.g.setAttribute('transform', `translate(${xl},${-60 * drop})`); L.g.style.opacity = String(clamp(ins * 1.6 - 0.6)); });
    const e = (i, d) => edges[i].setAttribute('d', d);
    e(0, `M340,${Y} H${445}`);
    e(1, `M${700},${Y} H${790}`);
    const fx = 822;
    const firstA = ins > 0.01 ? xl - 75 : xm - 85;
    e(2, `M${fx},${Y} C${fx + 60},${Y} ${fx + 40},${YA} ${firstA},${YA}`);
    e(3, `M${fx},${Y} C${fx + 60},${Y} ${fx + 40},${YC} ${firstA},${YC}`);
    e(4, ins > 0.01 ? `M${xl + 75},${YA} H${xm - 85}` : '');
    e(5, ins > 0.01 ? `M${xl + 75},${YC} H${xm - 85}` : '');
    e(6, `M${xm + 85},${YA} H${xo - 14}`);
    e(7, `M${xm + 85},${YC} H${xo - 20}`);
    e(8, '');
  }
  layout(0);

  return {
    root, LA, LC,
    // reveal stages 0..3 by progress p (0..1); ins = LSTM insertion; pulse 0..1 along the actor path
    set(p, { ins = 0, pulse: pp = -1, lstmA = 1 } = {}) {
      layout(ins);
      parts.forEach(([g, st]) => {
        const v = st === 4 ? (ins > 0.001 ? lstmA : 0) : clamp((p - st * 0.2) / 0.25);
        g.style.visibility = v > 0.002 ? 'visible' : 'hidden';
        g.style.opacity = String(v);
        g.style.transform = st === 4 ? '' : `translate(${(1 - ease.out(v)) * -16}px,0)`;
      });
      edges.forEach((ed, i) => { const v = clamp((p - (i < 2 ? i * 0.2 + 0.1 : 0.55)) / 0.25); ed.style.opacity = String(v); });
      if (pp >= 0 && pp <= 1) {
        const sh = 230 * ease.inOut(ins);
        const pts = [[264, Y], [470, Y], [680, Y], [807, Y], [900, YA], [1010 + sh, YA], [1240 + sh, YA - 30]];
        const f = pp * (pts.length - 1), k = Math.min(pts.length - 2, Math.floor(f)), u = f - k;
        pulse.setAttribute('cx', lerp(pts[k][0], pts[k + 1][0], u)); pulse.setAttribute('cy', lerp(pts[k][1], pts[k + 1][1], u));
        pulse.style.visibility = 'visible';
        pulse.style.opacity = String(Math.sin(Math.PI * pp) * 0.9 + 0.1);
      } else pulse.style.visibility = 'hidden';
    },
  };
}
