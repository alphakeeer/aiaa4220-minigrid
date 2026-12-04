// Scene 7a · main results (Member 2)
import { put, io, fade, draw, clamp, lerp, ease, COL, DATA, svgIn, svgVis, s, heads, depth, dim, blockXY, fmt2 } from './kit.js';
import { makeBoard, PITCH, BW, successes } from '../dots.js';

// learning-curve frame
const X0 = 300, X1 = 1480, Y0 = 840, Y1 = 330;
const X = (st) => X0 + (st / 1e6) * (X1 - X0), Y = (v) => Y0 - (v / 100) * (Y0 - Y1);
const SUM = DATA.summary;

function linePath(pts) { return pts.map(([x, y], i) => `${i ? 'L' : 'M'}${X(x).toFixed(1)},${Y(y).toFixed(1)}`).join(' '); }
function bandPath(curve) {
  const up = curve.map(([x, m, sd]) => [x, Math.min(100, m + sd)]), lo = curve.map(([x, m, sd]) => [x, Math.max(0, m - sd)]).reverse();
  return linePath(up) + ' ' + lo.map(([x, y]) => `L${X(x).toFixed(1)},${Y(y).toFixed(1)}`).join(' ') + 'Z';
}
export default {
  id: 'results', chapter: 'a2', speaker: 'M2', budget: 56,
  src: '<b>Fig. 7</b> docs/results/raw/memory_primary/*/evaluation.csv · dev curves: 100 dev maps per point, mean ± sample SD over 3 seeds (thin lines: single seeds) · final test: 100 fixed maps per size, greedy',
  beats: [
    { id: '7a1', dur: 3.8, pdf: true, note: '按这套协议，先看训练期的 6×6 开发曲线。蓝色基线涨得快，但后期一直在晃；橙色 LSTM 起步慢，后半程更高也更稳，阴影是三个种子间的标准差。' },
    { id: '7a2', dur: 2.2, note: '慢多少呢？均值线首次过 80%，基线在 35 万步，LSTM 晚 10 万步到 45 万步。' },
    { id: '7a3', dur: 3.6, pdf: true, note: '那最终测试怎么样？主指标 6×6 上，LSTM 拿了 100%、98%、100%，比对应基线高 2、6、18 个点，均值约 91% 升到 99%。三颗种子全涨，支持假设，但仅 3 个种子不做显著性结论。' },
    { id: '7a4', dur: 2.8, pdf: true, note: '可一换到未见过的 8×8，情况就变了：前两个种子到 76% 和 79%，看第三列，种子 2 却从 58% 掉到 9%，标准差近 40，不能说迁移变稳定了。' },
    { id: '7a5', dur: 3.0, pdf: true, strap: 'M3', note: '而且 6×6 的提升也有代价：开发 AUC 更低，单次训练近 39 分钟是基线 3 倍，8×8 路径也略长。那提升到底靠记忆还是靠参数多？（交棒）下面请 Zishen 做机制检验和失败分析。' },
  ],
  redline: '不要说“显著提升”，也不要说“迁移提升了 6 个点”。',
  mount(ctx) {
    const { front } = ctx;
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

    // Each seed keeps its column as the test switches from 6×6 to unseen 8×8.
    const paired = document.createElement('div');
    paired.className = 'layer';
    front.append(paired);
    const columns = [0, 1, 2].map(seed => {
      const left = 130 + 566 * seed;
      const heading = put(paired, 'div.lbl', { x: left, y: 270, text: `Seed ${seed}` });
      const panels = [6, 8].map(size => {
        const panel = document.createElement('div');
        panel.className = 'layer';
        paired.append(panel);
        const svg = svgIn(panel);
        const board = makeBoard(svg, M.map(method => [method, size, seed]));
        board.draw({ pos: (block, j) => blockXY(left + (block.m === 'ppo' ? 0 : 238), 398, j, PITCH) });
        M.forEach((method, index) => {
          const x = left + index * 238;
          const label = put(panel, 'div.lbl.s', { x, y: 347, text: method === 'ppo' ? 'PPO' : 'PPO-LSTM' });
          const value = put(panel, 'div.num', { x, y: 625, style: `font-size:48px;color:${method === 'ppo' ? COL.ppoD : COL.lstmD}`, text: successes(method, size, seed) + '%' });
          fade(label, 1);
          fade(value, 1);
        });
        const delta = successes('lstm', size, seed) - successes('ppo', size, seed);
        const difference = put(panel, 'div.mono', { x: left + 448, y: 291, anchor: 'cr',
          style: `font-size:23px;color:${delta < 0 ? COL.note : COL.ink2}`,
          text: (delta < 0 ? '−' : '+') + Math.abs(delta) + ' pp' });
        fade(difference, 1);
        if (delta < 0) svg.append(s('rect', { x: left + 231, y: 391, width: BW + 14, height: BW + 14, rx: 6, fill: 'none', stroke: COL.note, 'stroke-width': 2 }));
        return panel;
      });
      return { heading, panels };
    });
    const summary = [6, 8].map(size => {
      const [p, ps] = SUM.ppo['s' + size], [l, ls] = SUM.lstm['s' + size];
      return put(paired, 'div', { x: 130, y: 740, w: 1650, style: `border-top:2px solid ${COL.rule};padding-top:18px`,
        html: `<div class="small">Mean success across three seeds · ${size}×${size} final test</div>
          <div class="num" style="font-size:56px"><span style="color:${COL.ppoD}">${fmt2(p)}%</span> → <span style="color:${COL.lstmD}">${fmt2(l)}%</span></div>
          <div class="small">Sample SD: ${fmt2(ps)} pp (PPO) · ${fmt2(ls)} pp (PPO-LSTM). Each dot is one of 100 test episodes per seed. Filled dots reached the goal.</div>` });
    });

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
      const boardIn = T.P('7a3', 0.14, 0.25);
      fade(paired, boardIn * (1 - T.P('7a5', 0, 0.2)));
      columns.forEach(({ heading, panels }, seed) => {
        const offset = 0.14 * seed;
        const show = T.P('7a3', 0.18 + offset, 0.34 + offset);
        const swap = T.P('7a4', 0.12 + offset, 0.30 + offset, ease.inOut);
        fade(heading, show);
        fade(panels[0], show * (1 - swap));
        fade(panels[1], swap);
      });
      fade(summary[0], T.P('7a3', 0.68, 0.9) * (1 - T.P('7a4', 0, 0.16)));
      fade(summary[1], T.P('7a4', 0.65, 0.9));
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
