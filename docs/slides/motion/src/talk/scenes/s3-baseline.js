// Scene 3 · the baseline, precisely (Member 1)
import { put, io, rise, fade, vis, draw, type, clamp, lerp, ease, COL, DATA, svgIn, svgVis, s, heads, note, depth, int, count } from './kit.js';
import { makeNet } from '../net.js';

export default {
  id: 'baseline', chapter: 'a1', speaker: 'M1', budget: 51,
  src: 'Farama MiniGrid + SB3 tutorial feature extractor · <b>configs/ppo_baseline.json</b> · docs/ENVIRONMENT.md · commit 6a9e600',
  beats: [
    { id: '3a', dur: 3.8, pdf: true, note: '（视野块流进网络）基线严格复现官方 MiniGrid 加 SB3 教程。7×7×3 观测经三层 2×2 卷积（16、32、64 通道）输出 128 维特征，再分给 actor、critic 两层 64 单元 MLP，用 PPO 训练。因为输入是类别编码而非像素，我们关闭了图像归一化。' },
    { id: '3b', dur: 2.8, note: '奖励非常稀疏，仅到达终点才给正奖励，随步数线性衰减，公式在屏幕上；未到达则整局为 0。步数上限 6×6 为 360，8×8 为 640。' },
    { id: '3c', dur: 3.2, pdf: true, note: '复现跑了 3 个种子、各 100 万步，每 5 万步存档并在开发集评估，最终采用确定性贪心测试。软硬件版本与 commit 全程冻结，后续 PPO 超参不变。' },
  ],
  redline: '不要说“图像输入”；奖励公式不要逐字念。',
  mount(ctx) {
    const { front } = ctx;
    const hd = heads(front, '03 · Baseline', [
      ['3a', 'Baseline: the official MiniGrid + SB3 tutorial, <span class="hl pp">reproduced as written</span>.'],
      ['3b', 'Sparse reward: only the goal pays, and <mark>faster pays more</mark>.'],
      ['3c', 'The protocol was <mark>frozen</mark> before any comparison.'],
    ]);
    // ---- 3a network
    const NL = document.createElement('div'); NL.className = 'layer'; front.append(NL);
    const nsvg = svgIn(NL);
    const net = makeNet(nsvg);
    const chips = put(NL, 'div', { x: 1800, y: 860, anchor: 'tr', html: `<span class="chip" style="font-size:20px"><span class="mono">normalize_images=False</span>&ensp;symbolic input</span>&emsp;<span class="chip ppo" style="font-size:20px"><b class="num" style="font-weight:600">${int(DATA.params.ppo)}</b>&nbsp;parameters</span>` });
    const algo = put(NL, 'div', { x: 120, y: 860, html: `<span class="chip ink" style="font-size:20px">PPO</span>&ensp;<span class="small">actor and critic share the CNN features · trained on-policy</span>` });

    // ---- 3b reward chart
    const RL = document.createElement('div'); RL.className = 'layer'; front.append(RL);
    const rsvg = svgIn(RL);
    const X0 = 300, X1 = 1220, Y0 = 820, Y1 = 380;
    const X = (u) => X0 + u * (X1 - X0), Yr = (r) => Y0 - r * (Y0 - Y1);
    const axes = s('path', { d: `M${X0},${Y1 - 20} V${Y0} H${X1 + 40}`, pathLength: 1, fill: 'none', stroke: COL.ink, 'stroke-width': 2.2 });
    rsvg.append(axes);
    const grid = [0.1, 0.5, 1].map((r) => { const l = s('line', { x1: X0, y1: Yr(r), x2: X1, y2: Yr(r), stroke: COL.rule, 'stroke-width': 1.2, 'stroke-dasharray': '4 6' }); rsvg.append(l); return l; });
    const yt = [[0, '0'], [0.1, '0.1'], [0.5, '0.5'], [1, '1']].map(([r, t]) => put(RL, 'div.mono', { x: X0 - 16, y: Yr(r), anchor: 'cr', style: `font-size:18px;color:${COL.ink3}`, text: t }));
    const xt = [[0, '0'], [1, 'T']].map(([u, t]) => put(RL, 'div', { x: X(u), y: Y0 + 16, anchor: 'tc', style: `font:italic 500 22px var(--serif);color:${COL.ink2}`, text: t }));
    const xl = put(RL, 'div.small', { x: (X0 + X1) / 2, y: Y0 + 50, anchor: 'tc', html: 'steps used, <i style="font-family:var(--serif)">t</i>' });
    const yl = put(RL, 'div.small', { x: X0 - 70, y: (Y0 + Y1) / 2, anchor: 'cc', html: 'return', style: 'transform:translate(-50%,-50%) rotate(-90deg)' });
    yl._base = 'translate(-50%,-50%) rotate(-90deg)';
    const line = s('path', { d: `M${X(0)},${Yr(1)} L${X(1)},${Yr(0.1)}`, pathLength: 1, fill: 'none', stroke: COL.ink, 'stroke-width': 4, 'stroke-linecap': 'round' });
    const drop = s('path', { d: `M${X(1)},${Yr(0.1)} V${Yr(0)}`, pathLength: 1, fill: 'none', stroke: COL.note, 'stroke-width': 3, 'stroke-dasharray': '6 6' });
    rsvg.append(line, drop);
    const dropL = put(RL, 'div.note', { x: X(1) + 26, y: Yr(0.05), anchor: 'cl', style: 'position:absolute', html: 'timeout → 0' });
    const formula = put(RL, 'div', { x: 1330, y: 400, html: `<div style="font:500 50px/1.2 var(--serif);color:${COL.ink}"><i>r</i> = 1 − 0.9 · <i>t</i> / <i>T</i></div><div class="small" style="margin-top:14px">on reaching the goal; otherwise 0</div><div style="margin-top:34px;display:grid;grid-template-columns:auto auto;gap:10px 22px;font:500 24px/1.2 var(--sans)"><span class="mono" style="color:${COL.ink3}">6×6</span><span><i style="font-family:var(--serif)">T</i> = 360</span><span class="mono" style="color:${COL.ink3}">8×8</span><span><i style="font-family:var(--serif)">T</i> = 640</span></div>` });
    // two real episodes on the 8×8 scale
    const u1 = 18 / 640, r1 = 1 - 0.9 * u1;
    const d1 = s('circle', { cx: X(u1), cy: Yr(r1), r: 10, fill: COL.lstm, stroke: COL.card, 'stroke-width': 3 });
    const d2 = s('circle', { cx: X(1), cy: Yr(0), r: 10, fill: COL.card, stroke: COL.ppo, 'stroke-width': 3.5 });
    rsvg.append(d1, d2);
    const l1 = put(RL, 'div', { x: X(u1) + 20, y: Yr(r1) - 50, html: `<span class="lbl s" style="color:${COL.lstmD}">PPO-LSTM, 8×8: goal at step 18 → <b class="num">${r1.toFixed(3)}</b></span>` });
    const l2 = put(RL, 'div', { x: X(1) - 24, y: Yr(0) - 50, anchor: 'tr', html: `<span class="lbl s" style="color:${COL.ppoD}">Fig. 1 baseline: 640 steps → <b class="num">0</b></span>` });

    // ---- 3c protocol card
    const PL = document.createElement('div'); PL.className = 'layer'; front.append(PL);
    const ROWS = [
      ['Seeds', '0 · 1 · 2  (3 independent training runs per method)'],
      ['Budget', '1,000,000 environment steps per run'],
      ['Development', 'checkpoint every 50k → 100 dev maps (curves only)'],
      ['Final test', 'final model · greedy actions · 100 fixed maps per size'],
      ['Software', 'MiniGrid 3.1.0 · Gymnasium 1.2.2 · SB3 2.7.1 · PyTorch 2.5.1'],
      ['Hardware', 'macOS ARM64 · CPU · 1 env · 1 thread'],
      ['Code', 'commit 6a9e600 · configs/ppo_baseline.json'],
    ];
    const card = put(PL, 'div.card', { x: 960, y: 290, w: 1240, anchor: 'tc', html: `<div style="padding:38px 48px 30px"><div class="kick" style="margin-bottom:26px"><b>Protocol</b> · identical for both methods</div>${ROWS.map(([k, v]) => `<div style="display:grid;grid-template-columns:230px 1fr;padding:13px 0;border-top:1px solid ${COL.rule2}"><span class="kick" style="padding-top:5px">${k}</span><span class="mono pv" style="font-size:24px;color:${COL.ink}">${v}</span></div>`).join('')}</div>` });
    const vals = [...card.querySelectorAll('.pv')];

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      // 3a
      const np = T.L('3a', 0.05, 0.75);
      net.set(np, { pulse: T.L('3a', 0.6, 1) < 1 && T.started('3a') ? T.L('3a', 0.6, 1) : -1 });
      io(chips, T.P('3a', 0.75, 1), 0, { dy: 8 });
      io(algo, T.P('3a', 0.7, 0.95), 0, { dy: 8 });
      depth(NL, 1, T.P('3b', 0, 0.35), {});
      // 3b
      const rIn = T.P('3b', 0.15, 0.5), rOut = T.P('3c', 0, 0.35);
      depth(RL, rIn, rOut);
      svgVis(axes, 1); draw(axes, T.P('3b', 0.1, 0.4, ease.inOut));
      grid.forEach((g) => svgVis(g, T.P('3b', 0.3, 0.5)));
      yt.forEach((e) => fade(e, T.P('3b', 0.3, 0.5)));
      xt.forEach((e) => fade(e, T.P('3b', 0.3, 0.5)));
      fade(xl, T.P('3b', 0.3, 0.5)); fade(yl, T.P('3b', 0.3, 0.5));
      svgVis(line, 1); draw(line, T.P('3b', 0.35, 0.7, ease.inOut));
      svgVis(drop, 1); draw(drop, T.P('3b', 0.68, 0.78));
      io(dropL, T.P('3b', 0.72, 0.9));
      io(formula, T.P('3b', 0.3, 0.65));
      const dp1 = T.P('3b', 0.75, 0.9), dp2 = T.P('3b', 0.82, 0.97);
      svgVis(d1, dp1); svgVis(d2, dp2);
      io(l1, dp1); io(l2, dp2);
      // 3c
      depth(PL, T.P('3c', 0.1, 0.5), exit);
      io(card, T.P('3c', 0.1, 0.5));
      vals.forEach((v, i) => type(v, T.L('3c', 0.3 + i * 0.07, 0.45 + i * 0.07), false));
    };
  },
};
