// Scene 4 · baseline reproduction evidence (Member 1)
import { put, io, fade, vis, draw, count, clamp, lerp, ease, COL, DATA, svgIn, svgVis, s, heads, fig, makeWorld, dim, pct2, fmt2 } from './kit.js';
import { makeBoard, ROWY, BW, PITCH, GAP, blockX, successes } from '../dots.js';

// row furniture shared with scene 7a: size label + a thumbnail map that emits the dots
export function rowLabels(parent, svg) {
  const out = {};
  [6, 8].forEach((sz) => {
    const y = ROWY[sz];
    const w = makeWorld(svg, sz === 6 ? 'm6' : 'm8', { x: 120, y: y + 4, cell: sz === 6 ? 13 : 10 });
    w.set({ x: 1, y: 1, ang: 270, dir: 3, carry: false, door: 'locked', keyOn: true });
    w.g.style.visibility = 'hidden';
    const t = put(parent, 'div', { x: 120, y: y + 104, html: `<div style="font:600 40px/1 var(--serif)">${sz}×${sz}</div><div class="small" style="margin-top:8px">${sz === 6 ? 'training size' : 'zero-shot'}</div>` });
    out[sz] = { w, t, src: [120 + 40, y + 44] };
  });
  return out;
}
export function seedHeads(parent, m, y = 286) {
  return [0, 1, 2].map((sd) => put(parent, 'div.mono', { x: blockX(m, sd) + BW / 2, y, anchor: 'tc', style: `font-size:18px;color:${COL.ink3}`, text: `seed ${sd}` }));
}
export function counts(parent, m, sizes = [6, 8]) {
  const out = [];
  sizes.forEach((sz) => [0, 1, 2].forEach((sd) => out.push({ sz, sd, v: successes(m, sz, sd), el: put(parent, 'div.num', { x: blockX(m, sd) + BW / 2, y: ROWY[sz] + BW + 14, anchor: 'tc', style: `font-size:30px;color:${m === 'ppo' ? COL.ppo : COL.lstm}` }) })));
  return out;
}

export default {
  id: 'repro', chapter: 'a1', speaker: 'M1', budget: 40,
  src: '<b>Fig. 4</b> docs/results/raw/memory_primary/baseline_seed{0,1,2}_1000000/evaluation.csv — final split · greedy · 100 fixed maps per size (episode seeds 2,000,000–2,000,099) · mean ± sample SD over 3 training seeds',
  beats: [
    { id: '4a', dur: 3.4, note: '（测试局化成点飞入点阵）结果用点阵呈现：一点代表一局，一块 100 局，实心是成功，空心是失败。' },
    { id: '4b', dur: 2.4, pdf: true, note: '基线 6×6 三个种子为 98%、92%、82%，均值约 91%，标准差 8；换到零样本 8×8 降到约 48%，大尺寸迁移明显不足。' },
    { id: '4c', dur: 2.4, note: '基础核查全过：训练步数精确 100 万，末尾 576 步短 rollout 也完成了更新；权重有限无 NaN，重载检查点一致。' },
    { id: '4d', dur: 2.2, strap: 'M2', note: '另外，团队早期在 Windows 上跑过一组基线，种子 1 未能学会。为控制平台差异，该批单独保留不混用，今天对比全部同机完成。（交棒）下面由 [成员 2] 介绍改动和协议。' },
  ],
  redline: '数字读法：屏上 90.67 ± 8.08，口播读“约 91%，标准差 8”。',
  mount(ctx) {
    const { front } = ctx;
    const hd = heads(front, '04 · Baseline reproduced', [
      ['4a', 'Baseline reproduced: <span class="hl pp">strong on 6×6</span>, weak on unseen 8×8.'],
    ]);
    const svg = svgIn(front);
    const rows = rowLabels(front, svg);
    const grp = put(front, 'div', { x: 300, y: 248, html: `<span class="tag ppo">PPO</span>&ensp;<span class="lbl s">baseline · final test</span>` });
    const sh = seedHeads(front, 'ppo');
    const board = makeBoard(svg, [6, 8].flatMap((sz) => [0, 1, 2].map((sd) => ['ppo', sz, sd])));
    const cn = counts(front, 'ppo');
    const cap = fig(front, 300, 940, 4, 'One dot = one test episode · 100 fixed maps per block · <b>filled</b> = success, <b>hollow</b> = failure');
    // 4b: braces and means
    const bx = blockX('ppo', 2) + BW + 34;
    const braces = [6, 8].map((sz) => { const y0 = ROWY[sz], y1 = y0 + BW; const p = s('path', { d: `M${bx},${y0} q14,0 14,14 V${(y0 + y1) / 2 - 14} q0,14 14,14 q-14,0 -14,14 V${y1 - 14} q0,14 -14,14`, pathLength: 1, fill: 'none', stroke: COL.ink2, 'stroke-width': 2 }); svg.append(p); return p; });
    const S = DATA.summary.ppo;
    const means = [[6, S.s6], [8, S.s8]].map(([sz, v]) => ({ v, el: put(front, 'div', { x: bx + 56, y: ROWY[sz] + BW / 2, anchor: 'cl', html: `<div class="big ppo" style="font-size:92px"><span class="m">0.00</span><span style="font-size:52px">%</span></div><div class="lbl" style="margin-top:10px;color:${COL.ppoD}">± <span class="sd num">0.00</span></div>` }) }));
    const unit = put(front, 'div.small', { x: bx + 60, y: ROWY[8] + BW - 14, html: 'mean ± sample SD · <b>n = 3 seeds</b>' });
    // 4c: sanity checks (margin column)
    const CH = [['exactly 1,000,000 steps', '488 rollouts × 2,048 + a final 576'], ['final weights finite', 'no NaN or Inf in any parameter'], ['checkpoint reload', 'reloaded model reproduces the test score']];
    const checks = CH.map(([a, b], i) => put(front, 'div', { x: 1440, y: 330 + i * 116, w: 380, html: `<div style="display:flex;gap:16px"><svg width="34" height="34" viewBox="0 0 34 34" style="flex:none;margin-top:2px"><circle cx="17" cy="17" r="16" fill="${COL.ink}"/><path class="ck" d="M10 17.5 L15 22.5 L24.5 12" pathLength="1" fill="none" stroke="${COL.paper}" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/></svg><div><div class="lbl" style="color:${COL.ink}">${a}</div><div class="small" style="font-size:20px;margin-top:4px">${b}</div></div></div>` }));
    const ckK = put(front, 'div.kick', { x: 1440, y: 290, html: '<b>Sanity checks</b> · all 6 runs' });
    // 4d: Windows cohort
    const win = put(front, 'div.card.dash', { x: 1440, y: 672, w: 380, html: `<div style="padding:20px 22px"><div class="kick">Not in the comparison</div><div class="lbl s" style="margin-top:12px;color:${COL.ink2};line-height:1.4">Earlier Windows cohort: <b class="num">${DATA.windows.s6}%</b> / <b class="num">${DATA.windows.s8}%</b>; seed 1 never learned. Kept separate, never mixed.</div></div>` });

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      io(grp, T.P('4a', 0, 0.3), 0, { dy: 6, blur: 0 });
      sh.forEach((e, i) => io(e, T.P('4a', 0.05 + i * 0.05, 0.3 + i * 0.05), 0, { dy: 6, blur: 0 }));
      [6, 8].forEach((sz, r) => { svgVis(rows[sz].w.g, T.P('4a', 0.02 + r * 0.1, 0.2 + r * 0.1)); io(rows[sz].t, T.P('4a', 0.04 + r * 0.1, 0.25 + r * 0.1)); });
      board.draw({
        p: (b) => T.L('4a', 0.12 + (b.size === 8 ? 0.18 : 0) + b.seed * 0.06, 0.62 + (b.size === 8 ? 0.18 : 0) + b.seed * 0.06),
        src: (b) => rows[b.size].src,
      });
      cn.forEach((c, i) => { const p = T.P('4a', 0.55 + (c.sz === 8 ? 0.18 : 0) + c.sd * 0.06, 0.95 + (c.sz === 8 ? 0.05 : 0)); io(c.el, clamp(p * 3), 0, { dy: 6, blur: 0 }); count(c.el, p, 0, c.v); });
      io(cap, T.P('4a', 0.8, 1), 0, { dy: 6, blur: 0 });
      // 4b
      braces.forEach((b, i) => { svgVis(b, 1); draw(b, T.P('4b', 0.05 + i * 0.1, 0.4 + i * 0.1, ease.inOut)); });
      means.forEach((m, i) => {
        const p = T.P('4b', 0.2 + i * 0.12, 0.8 + i * 0.1, ease.expo);
        io(m.el, T.P('4b', 0.15 + i * 0.12, 0.45 + i * 0.12));
        m.el.querySelector('.m').textContent = (m.v[0] * p).toFixed(2);
        m.el.querySelector('.sd').textContent = (m.v[1] * p).toFixed(2);
      });
      io(unit, T.P('4b', 0.6, 0.95), 0, { dy: 6, blur: 0 });
      // 4c: checks; the evidence steps back a little
      io(ckK, T.P('4c', 0, 0.3), 0, { dy: 6, blur: 0 });
      checks.forEach((c, i) => {
        io(c, T.P('4c', 0.05 + i * 0.15, 0.4 + i * 0.15));
        const ck = c.querySelector('.ck');
        draw(ck, T.P('4c', 0.25 + i * 0.15, 0.5 + i * 0.15));
      });
      io(win, T.P('4d', 0.1, 0.55));
    };
  },
};
