// Scene 7b · is it the memory? (Member 3)
import { put, io, fade, draw, count, clamp, lerp, ease, COL, DATA, svgIn, svgVis, s, heads, note, depth, int } from './kit.js';
import { makeChain, CH } from '../chain.js';
import { successes } from '../dots.js';

// slope charts
const SY0 = 800, SY1 = 340;
const SYv = (v) => SY0 - (v / 100) * (SY0 - SY1);
const PANELS = [[6, 250], [8, 1010]], PW = 330;

// spread labels so that none are closer than gap px (keeps order)
function spread(ys, gap = 28) {
  const idx = ys.map((y, i) => [y, i]).sort((a, b) => a[0] - b[0]);
  for (let k = 1; k < idx.length; k++) if (idx[k][0] - idx[k - 1][0] < gap) idx[k][0] = idx[k - 1][0] + gap;
  const out = []; idx.forEach(([y, i]) => { out[i] = y; }); return out;
}

export default {
  id: 'mechanism', chapter: 'a3', speaker: 'M3', budget: 41,
  src: '<b>Fig. 8</b> docs/results/raw/memory_primary/*_reset/ — same final weights, same 100 test maps, greedy; LSTM state set to zero before every action · <b>Fig. 9</b> common test pool, maps 5,000,000–5,000,099, 3 seeds per model',
  beats: [
    { id: '7b1', dur: 2.8, note: '提升是否真来自记忆？我们做了每步重置隐状态的消融：权重、地图和贪心策略不变，只在每步决策前清零 LSTM 状态。' },
    { id: '7b2', dur: 3.2, pdf: true, note: '结果三个种子在两尺寸全线下降：6×6 从 99% 降至 71%，8×8 从 55% 降至 18%。清零本身会引入隐状态分布偏移，因此我们只给“策略依赖历史”的保守结论，不宣称它学到了显式地图。' },
    { id: '7b3', dur: 3.0, pdf: true, note: '针对参数翻倍的疑问，我们在独立共同测试集上训了 43 万参数匹配的前馈网络，它 6×6 仅 83%，8×8 仅 16%，均明显低于 LSTM。这不支持“纯粹参数多”的解释，当然两者结构仍有差异。' },
  ],
  redline: '只说“策略依赖历史”；不要说“学到了地图”或“记住了门”。',
  mount(ctx) {
    const { front } = ctx;
    const hd = heads(front, '07b · Mechanism checks', [
      ['7b1', 'Is it the memory? <span class="hl nt">Wipe it</span> before every action.'],
      ['7b2', 'Without memory, success falls on <mark>every seed and both sizes</mark>.'],
      ['7b3', 'More parameters alone <mark>do not close the gap</mark>.'],
    ]);

    // ---- 7b-1: the chain from 5b, wiped step by step (the wiped run's own observations)
    const WL = document.createElement('div'); WL.className = 'layer'; front.append(WL);
    const wsvg = svgIn(WL);
    const chain = makeChain(wsvg, 'lstm_s0_wiped');
    const same = put(WL, 'div', { x: 120, y: 232, html: ['same weights', 'same maps', 'same greedy rule'].map((t) => `<span class="chip" style="font-size:19px">${t}</span>`).join('&ensp;') + `&ensp;<span class="small">only change: h ← 0 before each action</span>` });
    const eraser = s('g', { style: 'visibility:hidden' });
    eraser.append(s('rect', { x: -3, y: CH.yB - 70, width: 6, height: 140, rx: 3, fill: COL.note }), s('rect', { x: -22, y: CH.yB - 70, width: 19, height: 140, fill: COL.note, opacity: 0.12 }));
    wsvg.append(eraser);
    const wcap = put(WL, 'div.small', { x: 120, y: 890, html: 'observations and actions here are from the wiped run (PPO-LSTM seed 0, first 8×8 map): identical until the door, then it turns in the doorway' });

    // ---- 7b-2: slope charts, normal → wiped, per seed
    const SL = document.createElement('div'); SL.className = 'layer'; front.append(SL);
    const ssvg = svgIn(SL);
    const slopes = PANELS.map(([sz, x0]) => {
      const x1 = x0 + PW;
      const g = s('g', { style: 'visibility:hidden' });
      [0, 50, 100].forEach((v) => g.append(s('line', { x1: x0 - 30, y1: SYv(v), x2: x1 + 30, y2: SYv(v), stroke: v === 0 ? COL.ink2 : COL.rule2, 'stroke-width': v === 0 ? 1.8 : 1.2 })));
      g.append(s('line', { x1: x0, y1: SY0, x2: x0, y2: SY1 - 10, stroke: COL.rule, 'stroke-width': 1.2 }), s('line', { x1: x1, y1: SY0, x2: x1, y2: SY1 - 10, stroke: COL.rule, 'stroke-width': 1.2 }));
      ssvg.append(g);
      const ticks = [];
      const heads_ = [['normal', x0, COL.lstmD], ['wiped', x1, COL.note]].map(([t, x, c]) => put(SL, 'div', { x, y: SY0 + 18, anchor: 'tc', html: `<span class="lbl s" style="color:${c}">${t}</span>` }));
      const title = put(SL, 'div', { x: x0 - 30, y: 260, html: `<span style="font:600 36px/1 var(--serif);color:${COL.ink}">${sz}×${sz}</span><span class="small">&ensp;${sz === 6 ? 'training size' : 'zero-shot'} · success (%)</span>` });
      const a = [0, 1, 2].map((sd) => successes('lstm', sz, sd)), b = DATA.reset[sz];
      const ya = spread(a.map(SYv)), yb = spread(b.map(SYv));
      const lines = [0, 1, 2].map((sd) => {
        const l = s('path', { d: `M${x0},${SYv(a[sd])} L${x1},${SYv(b[sd])}`, pathLength: 1, stroke: COL.ink3, 'stroke-width': 2.4, fill: 'none' });
        const d0 = s('circle', { cx: x0, cy: SYv(a[sd]), r: 9, fill: COL.lstm, stroke: COL.card, 'stroke-width': 2.5 });
        const d1 = s('circle', { cx: x1, cy: SYv(b[sd]), r: 9, fill: COL.card, stroke: COL.note, 'stroke-width': 3 });
        ssvg.append(l, d0, d1);
        const la = put(SL, 'div', { x: x0 - 18, y: ya[sd], anchor: 'cr', html: `<span class="mono" style="font-size:18px;color:${COL.ink4}">s${sd}</span>&nbsp;<span class="num" style="font-size:23px;color:${COL.lstmD}">${a[sd]}</span>` });
        const lb = put(SL, 'div', { x: x1 + 18, y: yb[sd], anchor: 'cl', html: `<span class="num" style="font-size:23px;color:${COL.note}">${b[sd]}</span>&nbsp;<span class="mono" style="font-size:18px;color:${COL.ink4}">s${sd}</span>` });
        return { l, d0, d1, la, lb };
      });
      const dm = b.reduce((u, v) => u + v, 0) / 3 - a.reduce((u, v) => u + v, 0) / 3;
      const big = put(SL, 'div', { x: x1 + 90, y: (SY0 + SY1) / 2 + 20, anchor: 'cl', html: `<div class="num" style="font-size:64px;color:${COL.note}">−${Math.abs(dm).toFixed(1)}<span style="font-size:32px"> pp</span></div><div class="small" style="margin-top:6px">mean change</div>` });
      return { g, ticks, heads: heads_, title, lines, big };
    });
    const shift = put(SL, 'div.note', { x: 1500, y: 770, w: 380, html: 'wiping also shifts the hidden-state distribution → we claim “the policy uses history”, not “it learned a map”' });

    // ---- 7b-3: capacity control
    const KL = document.createElement('div'); KL.className = 'layer'; front.append(KL);
    const ksvg = svgIn(KL);
    const BX0 = 720, BX1 = 1520, BH = 40;
    const BXv = (v) => BX0 + (v / 100) * (BX1 - BX0);
    const MODELS = [
      ['ppo', 'PPO', `${Math.round(DATA.params.ppo / 1000)}k`, COL.ppo],
      ['mlp', 'MLP 2×319', `${Math.round(DATA.params.mlp / 1000)}k`, COL.ink2],
      ['lstm', 'PPO-LSTM', `${Math.round(DATA.params.lstm / 1000)}k`, COL.lstm],
    ];
    const defs = s('defs');
    defs.innerHTML = `<pattern id="mlpHatch" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="9" height="9" fill="${COL.paper2}"/><line x1="0" y1="0" x2="0" y2="9" stroke="${COL.ink2}" stroke-width="2.4"/></pattern>`;
    ksvg.append(defs);
    const pool = put(KL, 'div', { x: 120, y: 236, html: `<span class="chip ink" style="font-size:19px">separate common test pool</span>&ensp;<span class="small">maps 5,000,000–5,000,099 · mean of 3 training seeds per model</span>` });
    const groups = [6, 8].map((sz, gi) => {
      const y0 = 330 + gi * 290;
      const gl = put(KL, 'div', { x: 120, y: y0 + 60, html: `<div style="font:600 36px/1 var(--serif);color:${COL.ink}">${sz}×${sz}</div><div class="small" style="margin-top:6px">${sz === 6 ? 'training size' : 'zero-shot'}</div>` });
      const bars = MODELS.map(([k, name, sub, c], i) => {
        const y = y0 + i * (BH + 32);
        const v = DATA.capacity[k][gi];
        const r = s('rect', { x: BX0, y, width: 0, height: BH, rx: 3, fill: k === 'mlp' ? 'url(#mlpHatch)' : c, stroke: k === 'mlp' ? COL.ink2 : 'none', 'stroke-width': 1.5 });
        ksvg.append(r);
        const lab = put(KL, 'div', { x: BX0 - 20, y: y + BH / 2, anchor: 'cr', style: 'text-align:right', html: `<span class="lbl s" style="color:${k === 'ppo' ? COL.ppoD : k === 'lstm' ? COL.lstmD : COL.ink}">${name}</span><span class="mono" style="font-size:20px;color:${COL.ink3}">&ensp;${sub}</span>` });
        const val = put(KL, 'div.num', { x: BX0, y: y + BH / 2, anchor: 'cl', style: `font-size:26px;color:${COL.ink}` });
        return { r, lab, val, v };
      });
      const base = s('line', { x1: BX0, y1: y0 - 10, x2: BX0, y2: y0 + 3 * (BH + 32) - 22, stroke: COL.ink, 'stroke-width': 2 });
      ksvg.append(base);
      return { gl, bars, base };
    });
    const axT = [0, 50, 100].map((v) => put(KL, 'div.mono', { x: BXv(v), y: 330 + 290 + 3 * (BH + 32) - 8, anchor: 'tc', style: `font-size:16px;color:${COL.ink4}`, text: v + '%' }));
    const differ = put(KL, 'div.note', { x: 1300, y: 560, w: 420, html: 'similar size, but the architectures still differ' });

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      // 7b-1
      depth(WL, T.P('7b1', 0, 0.2), T.P('7b2', 0, 0.3), { k: 0.02 });
      io(same, T.P('7b1', 0.08, 0.3), 0, { dy: 6, blur: 0 });
      const wp = T.L('7b1', 0.35, 0.95);
      chain.set({ p: T.L('7b1', 0, 0.35), wipe: T.started('7b1') && T.L('7b1', 0.35, 1) > 0 ? wp : -1 });
      svgVis(eraser, wp > 0 && wp < 1 ? 1 : wp >= 1 ? 1 - T.P('7b1', 0.95, 1) : 0);
      eraser.setAttribute('transform', `translate(${chain.eraserX(wp).toFixed(1)},0)`);
      io(wcap, T.P('7b1', 0.6, 0.9), 0, { dy: 6, blur: 0 });
      // 7b-2
      depth(SL, T.P('7b2', 0, 0.2), T.P('7b3', 0, 0.3), { k: 0.02 });
      slopes.forEach((P, pi) => {
        const o = pi * 0.12;
        svgVis(P.g, T.P('7b2', 0.02 + o, 0.2 + o));
        P.ticks.forEach((e) => fade(e, T.P('7b2', 0.05 + o, 0.2 + o)));
        P.heads.forEach((e) => io(e, T.P('7b2', 0.05 + o, 0.25 + o), 0, { dy: 6, blur: 0 }));
        io(P.title, T.P('7b2', 0.02 + o, 0.25 + o), 0, { dy: 6, blur: 0 });
        P.lines.forEach((L, i) => {
          const a = 0.2 + o + i * 0.07;
          svgVis(L.d0, T.P('7b2', a, a + 0.08)); io(L.la, T.P('7b2', a, a + 0.12), 0, { dy: 0, dx: 6, blur: 0 });
          svgVis(L.l, 1); draw(L.l, T.P('7b2', a + 0.06, a + 0.3, ease.inOut));
          svgVis(L.d1, T.P('7b2', a + 0.28, a + 0.34)); io(L.lb, T.P('7b2', a + 0.3, a + 0.42), 0, { dy: 0, dx: -6, blur: 0 });
        });
        io(P.big, T.P('7b2', 0.62 + o, 0.85 + o));
      });
      io(shift, T.P('7b2', 0.85, 1), 0, { dy: 6 });
      // 7b-3
      depth(KL, T.P('7b3', 0, 0.2), exit, { k: 0.02 });
      io(pool, T.P('7b3', 0.05, 0.25), 0, { dy: 6, blur: 0 });
      groups.forEach((G, gi) => {
        io(G.gl, T.P('7b3', 0.08 + gi * 0.1, 0.3 + gi * 0.1), 0, { dy: 6, blur: 0 });
        svgVis(G.base, T.P('7b3', 0.08 + gi * 0.1, 0.2 + gi * 0.1));
        G.bars.forEach((B, i) => {
          const a = 0.15 + gi * 0.12 + i * 0.07;
          io(B.lab, T.P('7b3', a, a + 0.15), 0, { dy: 0, dx: 8, blur: 0 });
          const g = T.P('7b3', a + 0.05, a + 0.4, ease.inOut);
          svgVis(B.r, g > 0 ? 1 : 0); B.r.setAttribute('width', ((BXv(B.v) - BX0) * g).toFixed(1));
          B.val.style.left = (BXv(B.v * g) + 14).toFixed(1) + 'px';
          io(B.val, clamp(g * 4)); B.val.textContent = (B.v * g).toFixed(2);
        });
      });
      axT.forEach((e) => fade(e, T.P('7b3', 0.4, 0.6)));
      io(differ, T.P('7b3', 0.85, 1), 0, { dy: 6 });
    };
  },
};
