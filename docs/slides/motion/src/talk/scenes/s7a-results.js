// Scene 7a · main results (Member 2)
import { put, io, fade, draw, count, clamp, lerp, ease, COL, DATA, svgIn, svgVis, s, heads, note, depth, dim, rig, css, fig, fmt2 } from './kit.js';
import { makeBoard, ROWY, BW, blockX, successes, COLX, GAP } from '../dots.js';
import { rowLabels, seedHeads, counts } from './s4-repro.js';

// learning-curve frame
const X0 = 300, X1 = 1480, Y0 = 840, Y1 = 330;
const X = (st) => X0 + (st / 1e6) * (X1 - X0), Y = (v) => Y0 - (v / 100) * (Y0 - Y1);
const SUM = DATA.summary;

function linePath(pts) { return pts.map(([x, y], i) => `${i ? 'L' : 'M'}${X(x).toFixed(1)},${Y(y).toFixed(1)}`).join(' '); }
function bandPath(curve) {
  const up = curve.map(([x, m, sd]) => [x, Math.min(100, m + sd)]), lo = curve.map(([x, m, sd]) => [x, Math.max(0, m - sd)]).reverse();
  return linePath(up) + ' ' + lo.map(([x, y]) => `L${X(x).toFixed(1)},${Y(y).toFixed(1)}`).join(' ') + 'Z';
}
const groupMid = (m) => blockX(m, 0) + (3 * BW + 2 * GAP) / 2;

export default {
  id: 'results', chapter: 'a2', speaker: 'M2', budget: 56,
  src: '<b>Fig. 7</b> docs/results/raw/memory_primary/*/evaluation.csv · dev curves: 100 dev maps per point, mean ± sample SD over 3 seeds (thin lines: single seeds) · final test: 100 fixed maps per size, greedy',
  beats: [
    { id: '7a1', dur: 3.8, pdf: true, note: '先看 6×6 开发曲线，阴影为正负一个样本标准差。蓝线基线前期上升更快，后期持续波动；橙线 LSTM 起步慢，后半程更高更稳。' },
    { id: '7a2', dur: 2.2, note: '均值曲线首次到 80%，基线在 35 万步，LSTM 推迟到 45 万步。' },
    { id: '7a3', dur: 3.6, pdf: true, note: '最终 6×6 测试，LSTM 三个种子为 100%、98%、100%，较同种子基线提高 2、6、18 个百分点，均值约 91% 升至 99%。三颗种子一致提升，支持主假设；但 n 等于 3，不做显著性宣称。' },
    { id: '7a4', dur: 2.8, pdf: true, note: '但在零样本 8×8 上极不稳定：76%、79% 和 9%，标准差近 40，不能认为迁移得到稳定改善。' },
    { id: '7a5', dur: 3.0, pdf: true, strap: 'M3', note: '代价同样明确：LSTM 开发 AUC 更低，单次训练约 39 分钟，是基线的 3 倍，8×8 成功步数也略长。（交棒）下面由 [成员 3] 汇报机制消融与失败分析。' },
  ],
  redline: '不要说“显著提升”，也不要说“迁移提升了 6 个点”。',
  mount(ctx) {
    const { front, over } = ctx;
    const hd = heads(front, '07 · Results', [
      ['7a1', 'On 6×6, the LSTM ends <em>higher and steadier</em>.'],
      ['7a2', ''],
      ['7a3', 'Final 6×6 test: <mark>all three seeds improve</mark>.'],
      ['7a4', 'On unseen 8×8, the gain <span class="hl nt">does not hold</span> across seeds.'],
      ['7a5', 'The price: slower early learning and <span class="hl nt">~3× training time</span>.'],
    ]);

    // ---- 7a-1 / 7a-2: learning curves
    const CL = document.createElement('div'); CL.className = 'layer'; front.append(CL);
    const csvg = svgIn(CL);
    const grid = [0, 20, 40, 60, 80, 100].map((v) => { const l = s('line', { x1: X0, y1: Y(v), x2: X1, y2: Y(v), stroke: v === 0 ? COL.ink : COL.rule2, 'stroke-width': v === 0 ? 2.2 : 1.2 }); csvg.append(l); return l; });
    const yAx = s('path', { d: `M${X0},${Y0} V${Y1 - 20}`, pathLength: 1, stroke: COL.ink, 'stroke-width': 2.2, fill: 'none' });
    csvg.append(yAx);
    const yt = [0, 20, 40, 60, 80, 100].map((v) => put(CL, 'div.mono', { x: X0 - 14, y: Y(v), anchor: 'cr', style: `font-size:18px;color:${COL.ink3}`, text: String(v) }));
    const xt = [0, 250000, 500000, 750000, 1000000].map((v) => put(CL, 'div.mono', { x: X(v), y: Y0 + 14, anchor: 'tc', style: `font-size:18px;color:${COL.ink3}`, text: v === 0 ? '0' : v === 1e6 ? '1M' : v / 1000 + 'k' }));
    const xl = put(CL, 'div.small', { x: (X0 + X1) / 2, y: Y0 + 46, anchor: 'tc', text: 'training steps' });
    const yl = put(CL, 'div.small', { x: X0 - 74, y: (Y0 + Y1) / 2, anchor: 'cc', text: '6×6 dev success (%)', style: 'transform:translate(-50%,-50%) rotate(-90deg)' });
    yl._base = 'translate(-50%,-50%) rotate(-90deg)';
    const M = ['ppo', 'lstm'];
    const colr = (m) => (m === 'ppo' ? COL.ppo : COL.lstm);
    const clip = s('clipPath', { id: 'curveClip' }); const clipR = s('rect', { x: X0 - 10, y: Y1 - 40, width: 0, height: Y0 - Y1 + 60 }); clip.append(clipR);
    const defs = s('defs'); defs.append(clip); csvg.append(defs);
    const bands = M.map((m) => { const p = s('path', { d: bandPath(SUM[m].curve), fill: colr(m), opacity: 0, 'clip-path': 'url(#curveClip)' }); csvg.append(p); return p; });
    const seedL = M.flatMap((m) => DATA.curves[m].map((c) => { const p = s('path', { d: linePath(c), pathLength: 1, stroke: colr(m), 'stroke-width': 1.4, fill: 'none', opacity: 0 }); csvg.append(p); return { m, p }; }));
    const means = M.map((m) => { const p = s('path', { d: linePath(SUM[m].curve.map(([x, v]) => [x, v])), pathLength: 1, stroke: colr(m), 'stroke-width': 4, fill: 'none', 'stroke-linejoin': 'round', 'stroke-linecap': 'round' }); csvg.append(p); return p; });
    const endL = M.map((m) => { const c = SUM[m].curve.at(-1); return put(CL, 'div', { x: X1 + 18, y: Y(c[1]) + (m === 'ppo' ? 14 : -14), anchor: 'cl', html: `<span class="lbl s" style="color:${m === 'ppo' ? COL.ppoD : COL.lstmD};font-weight:600">${m === 'ppo' ? 'PPO' : 'PPO-LSTM'}</span>` }); });
    const legend = put(CL, 'div.small', { x: X1 - 10, y: Y0 - 50, anchor: 'br', style: 'text-align:right', html: 'thick: mean of 3 seeds · band: ±1 sample SD<br>thin: single seeds' });
    // 7a-2: 80% line and the first crossings of the mean curves
    const l80 = s('path', { d: `M${X0},${Y(80)} H${X1}`, pathLength: 1, stroke: COL.ink2, 'stroke-width': 1.8, 'stroke-dasharray': '', fill: 'none' });
    csvg.append(l80);
    const l80t = put(CL, 'div.mono', { x: X0 + 10, y: Y(80) - 8, anchor: 'bl', style: `font-size:18px;color:${COL.ink2}`, text: '80%' });
    const drops = M.map((m) => { const st = SUM[m].first80, v = SUM[m].curve.find((c) => c[0] === st)[1]; const p = s('path', { d: `M${X(st)},${Y(v)} V${Y0}`, pathLength: 1, stroke: colr(m), 'stroke-width': 2.6, fill: 'none', 'stroke-dasharray': '' }); const dot = s('circle', { cx: X(st), cy: Y(v), r: 7, fill: colr(m), stroke: COL.card, 'stroke-width': 2.5 }); csvg.append(p, dot); return { p, dot, st }; });
    const dropT = M.map((m, i) => put(CL, 'div', { x: X(SUM[m].first80) + (i ? 12 : -12), y: Y0 - 34, anchor: i ? 'bl' : 'br', html: `<span class="num" style="font-size:30px;color:${colr(m)}">${SUM[m].first80 / 1000}k</span>` }));
    const dropN = put(CL, 'div.small', { x: X1 - 10, y: Y(80) + 40, anchor: 'tr', style: 'text-align:right', html: 'mean curve first reaches 80%<br>(per-seed values in backup B4)' });

    // ---- 7a-3 / 7a-4: the dot board (same coordinates as scene 4)
    const BL = document.createElement('div'); BL.className = 'layer'; front.append(BL);
    const BC = document.createElement('div'); BC.className = 'layer'; BC.style.transformOrigin = '0 0'; BL.append(BC);   // camera
    const bsvg = svgIn(BC);
    const rows = rowLabels(BC, bsvg);
    const tags = M.map((m) => put(BC, 'div', { x: COLX[m], y: 248, html: `<span class="tag ${m}">${m === 'ppo' ? 'PPO' : 'PPO-LSTM'}</span>&ensp;<span class="lbl s">final test</span>` }));
    const sh = [...seedHeads(BC, 'ppo'), ...seedHeads(BC, 'lstm')];
    const keys = [6, 8].flatMap((sz) => M.flatMap((m) => [0, 1, 2].map((sd) => [m, sz, sd])));
    const board = makeBoard(bsvg, keys);
    const cn = { ppo: counts(BC, 'ppo'), lstm: counts(BC, 'lstm') };
    const deltas = [6, 8].flatMap((sz) => [0, 1, 2].map((sd) => {
      const d = successes('lstm', sz, sd) - successes('ppo', sz, sd);
      return { sz, sd, el: put(BC, 'div.num', { x: blockX('lstm', sd) + BW / 2 + 36, y: ROWY[sz] + BW + 22, anchor: 'tl', style: `font-size:20px;color:${COL.ink2}`, text: (d > 0 ? '+' : '−') + Math.abs(d) }) };
    }));
    const mean = (sz) => [['ppo', SUM.ppo[`s${sz}`]], ['lstm', SUM.lstm[`s${sz}`]]].map(([m, v]) => put(BC, 'div', { x: groupMid(m), y: ROWY[sz] + BW + 62, anchor: 'tc', html: `<span class="num" style="font-size:36px;color:${m === 'ppo' ? COL.ppoD : COL.lstmD}">${fmt2(v[0])}</span><span class="num" style="font-size:24px;color:${COL.ink3}"> ± ${fmt2(v[1])}</span>` }));
    const m6 = mean(6);
    const arr6 = put(BC, 'div', { x: (groupMid('ppo') + groupMid('lstm')) / 2, y: ROWY[6] + BW + 62, anchor: 'tc', html: `<span style="font:500 36px/1 var(--sans);color:${COL.ink3}">→</span>` });
    const n3 = note(BC, bsvg, 1140, 690, 'mean ± sample SD over n = 3 seeds:<br>no significance claim', { w: 420 });
    // 7a-4: 8×8 focus (over layer: stays sharp while the board is pushed in)
    const ring = s('rect', { x: blockX('lstm', 2) - 12, y: ROWY[8] - 12, width: BW + 24, height: BW + 24, rx: 14, fill: 'none', stroke: COL.note, 'stroke-width': 2.6, pathLength: 1 });
    bsvg.append(ring);
    const osvg = svgIn(over);
    const n8 = put(over, 'div', { x: 1500, y: 430, w: 320, html: `<div class="note">one seed: <b>9%</b><br>→ no stable transfer gain</div><div style="margin-top:34px" class="kick">8×8 zero-shot · mean ± SD</div><div style="margin-top:12px"><span class="num" style="font-size:34px;color:${COL.ppoD}">${fmt2(SUM.ppo.s8[0])}</span><span class="num" style="font-size:22px;color:${COL.ink3}"> ± ${fmt2(SUM.ppo.s8[1])}</span></div><div style="margin-top:6px"><span style="font:500 26px/1 var(--sans);color:${COL.ink3}">→ </span><span class="num" style="font-size:34px;color:${COL.lstmD}">${fmt2(SUM.lstm.s8[0])}</span><span class="num" style="font-size:22px;color:${COL.note}"> ± ${fmt2(SUM.lstm.s8[1])}</span></div>` });
    void osvg;

    // ---- 7a-5: costs as dumbbells, each row on its own labelled scale
    const DL = document.createElement('div'); DL.className = 'layer'; front.append(DL);
    const dsvg = svgIn(DL);
    const DX0 = 760, DX1 = 1460;
    const ROWS = [
      ['dev AUC (6×6)', 'higher is better', SUM.ppo.auc, SUM.lstm.auc, 0.5, 0.8, (v) => v.toFixed(3)],
      ['mean curve first reaches 80%', 'earlier is better', SUM.ppo.first80, SUM.lstm.first80, 200000, 600000, (v) => v / 1000 + 'k'],
      ['training time per run', 'minutes, same CPU', SUM.ppo.minutes, SUM.lstm.minutes, 0, 45, (v) => v.toFixed(1)],
      ['median steps to goal, 8×8', 'successes only; mean of 3 seed medians', SUM.ppo.median8, SUM.lstm.median8, 10, 25, (v) => v.toFixed(1)],
    ];
    const COST = [`−${(SUM.ppo.auc - SUM.lstm.auc).toFixed(3)}`, `+${(SUM.lstm.first80 - SUM.ppo.first80) / 1000}k steps`, `${(SUM.lstm.minutes / SUM.ppo.minutes).toFixed(1)}× longer`, `+${(SUM.lstm.median8 - SUM.ppo.median8).toFixed(1)} steps`];
    const dumb = ROWS.map(([a, b, vp, vl, lo, hi, f], i) => {
      const y = 340 + i * 140, x = (v) => DX0 + ((v - lo) / (hi - lo)) * (DX1 - DX0);
      const lab = put(DL, 'div', { x: 120, y: y - 30, w: 600, html: `<div class="lbl" style="color:${COL.ink}">${a}</div><div class="small" style="font-size:19px;margin-top:2px">${b}</div>` });
      const track = s('line', { x1: DX0, y1: y, x2: DX1, y2: y, stroke: COL.rule, 'stroke-width': 2 });
      const tl = [lo, hi].map((v, k) => put(DL, 'div.mono', { x: k ? DX1 : DX0, y: y + 16, anchor: 'tc', style: `font-size:16px;color:${COL.ink4}`, text: f(v) }));
      const bar = s('line', { x1: x(vp), y1: y, x2: x(vp), y2: y, stroke: COL.ink3, 'stroke-width': 5, 'stroke-linecap': 'round' });
      const dp = s('circle', { cx: x(vp), cy: y, r: 12, fill: COL.ppo, stroke: COL.card, 'stroke-width': 3 });
      const dl = s('circle', { cx: x(vp), cy: y, r: 12, fill: COL.lstm, stroke: COL.card, 'stroke-width': 3 });
      dsvg.append(track, bar, dp, dl);
      const left = vp < vl;
      const tp = put(DL, 'div.num', { x: x(vp) + (left ? -22 : 22), y: y - 4, anchor: left ? 'cr' : 'cl', style: `font-size:26px;color:${COL.ppoD}`, text: f(vp) });
      const tlv = put(DL, 'div.num', { x: x(vl) + (left ? 22 : -22), y: y - 4, anchor: left ? 'cl' : 'cr', style: `font-size:26px;color:${COL.lstmD}`, text: f(vl) });
      const cost = put(DL, 'div', { x: 1560, y, anchor: 'cl', html: `<span class="chip red" style="font-size:19px">${COST[i]}</span>` });
      return { lab, track, tl, bar, dp, dl, tp, tlv, cost, x0: x(vp), x1: x(vl) };
    });
    const key = put(DL, 'div', { x: DX0, y: 250, html: `<span class="tag ppo">PPO</span>&ensp;→&ensp;<span class="tag lstm">PPO-LSTM</span>` });

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      // 7a-1: axes → mean lines → bands → labels
      depth(CL, T.P('7a1', 0, 0.2), T.P('7a3', 0, 0.3), { k: 0.02 });
      svgVis(yAx, 1); draw(yAx, T.P('7a1', 0.02, 0.2, ease.inOut));
      grid.forEach((g, i) => svgVis(g, T.P('7a1', 0.05 + i * 0.02, 0.2 + i * 0.02)));
      yt.forEach((e) => fade(e, T.P('7a1', 0.1, 0.25))); xt.forEach((e) => fade(e, T.P('7a1', 0.1, 0.25)));
      fade(xl, T.P('7a1', 0.15, 0.3)); fade(yl, T.P('7a1', 0.15, 0.3));
      means.forEach((p, i) => { svgVis(p, 1); draw(p, T.P('7a1', 0.22 + i * 0.06, 0.62 + i * 0.06, ease.inOut)); });
      const bp = T.P('7a1', 0.6, 0.9, ease.inOut);
      clipR.setAttribute('width', ((X1 - X0 + 20) * bp).toFixed(1));
      bands.forEach((b) => b.setAttribute('opacity', (0.14 * clamp(bp * 3)).toFixed(3)));
      seedL.forEach(({ p }) => { svgVis(p, 0.3 * T.P('7a1', 0.7, 0.95)); draw(p, 1); });
      endL.forEach((e, i) => io(e, T.P('7a1', 0.62 + i * 0.06, 0.8 + i * 0.06), 0, { dx: -8, dy: 0, blur: 0 }));
      io(legend, T.P('7a1', 0.85, 1), 0, { dy: 6, blur: 0 });
      // 7a-2
      svgVis(l80, 1); draw(l80, T.P('7a2', 0.0, 0.35, ease.inOut)); fade(l80t, T.P('7a2', 0.2, 0.4));
      drops.forEach((d, i) => { svgVis(d.p, 1); draw(d.p, T.P('7a2', 0.3 + i * 0.15, 0.6 + i * 0.15)); svgVis(d.dot, T.P('7a2', 0.28 + i * 0.15, 0.4 + i * 0.15)); });
      dropT.forEach((e, i) => io(e, T.P('7a2', 0.5 + i * 0.15, 0.8 + i * 0.15), 0, { dy: 8, blur: 0 }));
      io(dropN, T.P('7a2', 0.7, 1), 0, { dy: 6, blur: 0 });
      dim([legend], T.P('7a2', 0, 0.3));
      // 7a-3: the board — PPO blocks are already known; LSTM blocks fly in
      const bIn = T.P('7a3', 0.05, 0.3), bOut = T.P('7a5', 0, 0.3);
      depth(BL, bIn, bOut, { k: 0.02 });
      // 7a-4 camera: push in on LSTM seed 2, 8×8
      const cam = rig(T, [['7a4', 0.35, 0.85, [2885, 1179], 1.35], ['7a5', 0, 0.35, [960, 540], 1]]);
      BC.style.transform = css(cam);
      [6, 8].forEach((sz) => { svgVis(rows[sz].w.g, sz === 6 ? T.P('7a3', 0.05, 0.25) : T.P('7a4', 0.05, 0.25)); io(rows[sz].t, sz === 6 ? T.P('7a3', 0.05, 0.3) : T.P('7a4', 0.05, 0.3)); });
      tags.forEach((e, i) => io(e, T.P('7a3', 0.05 + i * 0.15, 0.3 + i * 0.15), 0, { dy: 6, blur: 0 }));
      sh.forEach((e, i) => io(e, T.P('7a3', 0.08 + (i >= 3 ? 0.15 : 0), 0.3 + (i >= 3 ? 0.15 : 0)), 0, { dy: 6, blur: 0 }));
      board.draw({
        p: (b) => b.size === 6
          ? (b.m === 'ppo' ? T.L('7a3', 0.05, 0.25) : T.L('7a3', 0.2 + b.seed * 0.06, 0.6 + b.seed * 0.06))
          : T.L('7a4', 0.08 + b.seed * 0.04 + (b.m === 'lstm' ? 0.1 : 0), 0.4 + b.seed * 0.04 + (b.m === 'lstm' ? 0.1 : 0)),
        src: (b) => (b.size === 6 && b.m === 'ppo' ? null : rows[b.size].src),
        alpha: (b) => (b.size === 6 ? 1 - 0.96 * T.P('7a4', 0.1, 0.4) : b.m === 'lstm' && b.seed === 2 ? 1 : 1 - 0.65 * T.P('7a4', 0.4, 0.7)),
      });
      M.forEach((m) => cn[m].forEach((c) => {
        const p = c.sz === 6 ? (m === 'ppo' ? T.P('7a3', 0.1, 0.3) : T.P('7a3', 0.5 + c.sd * 0.06, 0.8 + c.sd * 0.04)) : T.P('7a4', 0.3 + (m === 'lstm' ? 0.1 : 0) + c.sd * 0.04, 0.6 + (m === 'lstm' ? 0.1 : 0));
        io(c.el, clamp(p * 3), 0, { dy: 6, blur: 0 });
        if (m === 'ppo') c.el.textContent = String(c.v); else count(c.el, p, 0, c.v);
        if (c.sz === 6) dim([c.el], T.P('7a4', 0.1, 0.4), { o: 0.04, blur: 0 }); else if (!(m === 'lstm' && c.sd === 2)) dim([c.el], T.P('7a4', 0.4, 0.7), { o: 0.35, blur: 0 });
      }));
      deltas.forEach((d) => {
        io(d.el, d.sz === 6 ? T.P('7a3', 0.72 + d.sd * 0.05, 0.9 + d.sd * 0.03) : T.P('7a4', 0.6, 0.8), 0, { dy: 6, blur: 0 });
        if (d.sz === 6) dim([d.el], T.P('7a4', 0.1, 0.4), { o: 0.04, blur: 0 }); else if (d.sd !== 2) dim([d.el], T.P('7a4', 0.4, 0.7), { o: 0.35, blur: 0 });
      });
      m6.forEach((e, i) => { io(e, T.P('7a3', 0.75 + i * 0.08, 0.95)); dim([e], T.P('7a4', 0.1, 0.4), { o: 0.04, blur: 0 }); });
      io(arr6, T.P('7a3', 0.8, 0.95), 0, { dy: 0, dx: -8, blur: 0 }); dim([arr6], T.P('7a4', 0.1, 0.4), { o: 0.04, blur: 0 });
      n3(T.P('7a3', 0.85, 1), T.P('7a4', 0, 0.3));
      [...tags, ...sh].forEach((e) => dim([e], T.P('7a4', 0.1, 0.4), { o: 0.04, blur: 0 }));
      svgVis(ring, T.P('7a4', 0.62, 0.7) * (1 - T.P('7a5', 0, 0.3))); draw(ring, T.P('7a4', 0.62, 0.9, ease.inOut));
      io(n8, T.P('7a4', 0.72, 1), T.P('7a5', 0, 0.3));
      // 7a-5: dumbbells
      depth(DL, T.P('7a5', 0.15, 0.4), exit, { k: 0.02 });
      io(key, T.P('7a5', 0.2, 0.4), 0, { dy: 6, blur: 0 });
      dumb.forEach((d, i) => {
        const a = 0.25 + i * 0.1;
        io(d.lab, T.P('7a5', a, a + 0.2), 0, { dy: 6, blur: 0 });
        svgVis(d.track, T.P('7a5', a, a + 0.15)); d.tl.forEach((e) => fade(e, T.P('7a5', a, a + 0.15)));
        svgVis(d.dp, T.P('7a5', a + 0.05, a + 0.15));
        const g = T.P('7a5', a + 0.1, a + 0.35, ease.inOut), xx = lerp(d.x0, d.x1, g);
        svgVis(d.bar, g > 0 ? 1 : 0); d.bar.setAttribute('x2', xx.toFixed(1));
        svgVis(d.dl, g > 0 ? 1 : 0); d.dl.setAttribute('cx', xx.toFixed(1));
        io(d.tp, T.P('7a5', a + 0.05, a + 0.2), 0, { dy: 4, blur: 0 });
        io(d.tlv, T.P('7a5', a + 0.3, a + 0.45), 0, { dy: 4, blur: 0 });
        io(d.cost, T.P('7a5', a + 0.35, a + 0.5), 0, { dy: 0, dx: -6, blur: 0 });
      });
    };
  },
};
