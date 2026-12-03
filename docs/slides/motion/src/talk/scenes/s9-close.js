// Scene 9 · what we can claim, and questions (Member 3)
import { put, io, fade, draw, clamp, lerp, ease, COL, DATA, simulate, at, svgIn, svgVis, s, heads, depth, worldBox, fmt2 } from './kit.js';
import { TEAM } from '../team.js';

const SUM = DATA.summary, FU = DATA.followup;
const strength = (n) => `<span style="display:inline-flex;gap:7px">${[0, 1, 2].map((k) => `<span style="width:18px;height:18px;border-radius:50%;box-sizing:border-box;${k < n ? `background:${COL.ink}` : `border:2px solid ${COL.ink4}`}"></span>`).join('')}</span>`;

export default {
  id: 'close', chapter: 'a3', speaker: 'M3', budget: 44,
  src: 'Claims: Figs. 7–11 · Follow-up diagnostic: docs/FOLLOWUP_PROTOCOL.md, runs/next_experiments_20261119 — curriculum + one-hot recipe, 5 seeds, 200 new 8×8 maps; not comparable with the primary test',
  beats: [
    { id: '9a', dur: 3.2, pdf: true, note: '总结三点。第一，6×6 从约 91% 升至 99%，三颗种子一致提高，支持主假设。第二，重置隐状态大幅掉分，支持策略依赖历史。第三，8×8 迁移跨种子方差极大，且训练耗时约 3 倍。' },
    { id: '9b', dur: 3.2, pdf: true, note: '顺着开门后的停滞，我们后续做过独立诊断：在课程加 one-hot 训练的 5 种子和 200 张新 8×8 图上，冻结权重、仅把贪心改为概率采样，成功率从 91% 升至 99%。说明停滞很大一部分源于确定性贪心将动作锁死在局部循环。该诊断协议与地图不同，不计入主对照，细节在备用页。' },
    { id: '9c', dur: 3.0, pdf: true, note: '下一步我们会回主实验权重做同样解码对照。三人分工在屏幕上，谢谢各位老师和同学，欢迎提问。' },
  ],
  redline: '不要说“最终 99.9%”：那是叠加了规划器的结果，只在备用页。',
  mount(ctx) {
    const { front } = ctx;
    const hd = heads(front, '09 · Conclusions', [
      ['9a', 'What we can claim, <mark>ordered by strength of evidence</mark>.'],
      ['9b', ''],
      ['9c', 'Thank you. <em>Questions welcome.</em>'],
    ]);

    // ---- 9a: three claims
    const CG = document.createElement('div'); CG.className = 'layer'; CG.style.transformOrigin = '120px 260px'; front.append(CG);
    const CLAIMS = [
      [3, `6×6: <b class="num">${fmt2(SUM.ppo.s6[0])} → ${fmt2(SUM.lstm.s6[0])}%</b>, all 3 seeds up`, 'hypothesis supported', false],
      [2, `Memory wiped: <b class="num">−28.0 / −36.3 pp</b> on every seed`, 'the policy uses history within an episode', false],
      [1, `8×8 transfer unstable across seeds (<b class="num">SD ≈ 40</b>) · <b class="num">~3×</b> training time`, 'limits of the result', true],
    ];
    const rows = CLAIMS.map(([n, a, b, lim], i) => put(CG, 'div', { x: 120, y: 270 + i * 118, w: 1500, html: `<div style="display:grid;grid-template-columns:110px 1fr;align-items:center;gap:24px;padding:18px 26px;border-radius:10px;${lim ? `border:2px dashed ${COL.fail}` : `background:${COL.card};border:1px solid ${COL.rule2}`}">${strength(n)}<div><div class="lbl l" style="color:${COL.ink}">${a}</div><div class="small" style="margin-top:4px;${lim ? `color:${COL.note}` : ''}">→ ${b}</div></div></div>` }));
    const sk = put(CG, 'div.small', { x: 120, y: 236, html: `${strength(3)}&ensp;strong&emsp;${strength(2)}&ensp;supported, with a caveat&emsp;${strength(1)}&ensp;a limit` });

    // ---- 9b: follow-up diagnostic zone
    const FL = document.createElement('div'); FL.className = 'layer'; front.append(FL);
    const zone = put(FL, 'div', { x: 100, y: 640, w: 1720, h: 330, style: `background:${COL.paper2};border-radius:12px;border-top:2px solid ${COL.rule}` });
    const zk = put(FL, 'div.kick', { x: 140, y: 668, html: `<b>Follow-up diagnostic</b> · different recipe &amp; maps · <span style="color:${COL.note}">not the primary comparison</span>` });
    const BX0 = 520, BX1 = 1520, BYb = 790;
    const bx = (v) => BX0 + (v / 100) * (BX1 - BX0);
    const fsvg = svgIn(FL);
    const track = s('rect', { x: BX0, y: BYb - 22, width: BX1 - BX0, height: 44, rx: 4, fill: COL.card, stroke: COL.rule, 'stroke-width': 1.2 });
    const g1 = s('rect', { x: BX0, y: BYb - 22, width: 0, height: 44, rx: 4, fill: COL.ink3 });
    const g2 = s('rect', { x: bx(FU.greedy[0]), y: BYb - 22, width: 0, height: 44, fill: COL.lstm });
    const tick = s('line', { x1: bx(FU.greedy[0]), y1: BYb - 34, x2: bx(FU.greedy[0]), y2: BYb + 34, stroke: COL.ink, 'stroke-width': 2 });
    fsvg.append(track, g1, g2, tick);
    const lab = put(FL, 'div', { x: 140, y: BYb, anchor: 'cl', html: `<div class="lbl" style="color:${COL.ink}">same frozen weights</div><div class="small">greedy → sampled actions</div>` });
    const vG = put(FL, 'div', { x: bx(FU.greedy[0]) - 12, y: BYb - 44, anchor: 'br', html: `<span class="small">greedy&ensp;</span><span class="num" style="font-size:30px;color:${COL.ink2}">${FU.greedy[0].toFixed(1)}%</span>` });
    const vS = put(FL, 'div', { x: BX1 + 18, y: BYb, anchor: 'cl', html: `<span class="num" style="font-size:40px;color:${COL.lstmD}">${FU.sample[0].toFixed(1)}%</span><div class="small">sampled</div>` });
    const chips = ['curriculum + one-hot', `${FU.seeds} seeds`, `${FU.maps} new 8×8 maps`].map((t, i) => put(FL, 'div', { x: 520 + i * 0, y: 880, html: `<span class="chip">${t}</span>` }));
    let cx = 520; chips.forEach((c, i) => { c.style.left = cx + 'px'; cx += [252, 120, 210][i]; });
    const bkp = put(FL, 'div.small', { x: 1790, y: 932, anchor: 'tr', html: 'planner and the full chain → backup B2' });
    const meaning = put(FL, 'div.note', { x: 1130, y: 860, w: 420, html: 'much of the stall comes from greedy actions locking into a loop' });

    // ---- 9c: back to Fig. 1 — the LSTM's successful path, then the team
    const EL = document.createElement('div'); EL.className = 'layer'; front.append(EL);
    const W = worldBox(EL, 'm8', { x: 1160, y: 250, cell: 72, trails: [{ color: COL.lstm, width: 0.1 }] });
    const sim = simulate(DATA.traces.lstm_s0);
    const cap = put(EL, 'div.cap', { x: 1160, y: 250 + 576 + 20, html: '<b>Fig. 1’s map, again</b>&ensp;PPO-LSTM (seed 0) reaches the goal in 18 steps' });
    const next = put(EL, 'div', { x: 120, y: 290, w: 900, html: `<div class="kick">Next</div><div class="lbl l" style="color:${COL.ink};margin-top:10px">The same decoding test (greedy vs sampled) on the primary weights.</div>` });
    const team = TEAM.map((m, i) => put(EL, 'div', { x: 120, y: 470 + i * 96, w: 900, html: `<div style="display:flex;gap:20px;align-items:baseline"><span style="display:inline-grid;place-items:center;width:40px;height:40px;border-radius:50%;background:${COL.ink};color:${COL.paper};font:600 19px/1 var(--sans);flex:none;transform:translateY(8px)">${m.no}</span><div><div style="font:600 28px/1.2 var(--serif);color:${COL.ink}">${m.name} <span class="mono" style="font-size:18px;color:${COL.ink3};font-weight:400">${m.sid}</span></div><div class="small" style="margin-top:2px">${m.part}</div></div></div>` }));

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      // 9a
      const up = T.P('9b', 0, 0.35, ease.inOut);
      const cOut = T.P('9c', 0, 0.3);
      if (CG.style.display !== 'none') { CG.style.transform = `translate(0,${(-40 * up).toFixed(1)}px) scale(${lerp(1, 0.82, up).toFixed(4)})`; }
      io(sk, T.P('9a', 0.05, 0.25), Math.max(cOut, T.P('9b', 0, 0.2)), { dy: 6, blur: 0 });
      rows.forEach((r, i) => io(r, T.P('9a', 0.12 + i * 0.18, 0.45 + i * 0.18), cOut));
      // 9b
      io(zone, T.P('9b', 0.15, 0.4), cOut, { dy: 20, blur: 0, s0: 1 });
      io(zk, T.P('9b', 0.2, 0.4), cOut, { dy: 6, blur: 0 });
      io(lab, T.P('9b', 0.25, 0.45), cOut, { dy: 6, blur: 0 });
      const fIn = T.P('9b', 0.25, 0.4) * (1 - cOut);
      svgVis(track, fIn); svgVis(tick, T.P('9b', 0.5, 0.6) * (1 - cOut));
      const p1 = T.P('9b', 0.3, 0.55, ease.inOut), p2 = T.P('9b', 0.6, 0.85, ease.inOut);
      svgVis(g1, fIn); g1.setAttribute('width', ((bx(FU.greedy[0]) - BX0) * p1).toFixed(1));
      svgVis(g2, p2 > 0 ? 1 - cOut : 0); g2.setAttribute('width', ((bx(FU.sample[0]) - bx(FU.greedy[0])) * p2).toFixed(1));
      io(vG, T.P('9b', 0.5, 0.65), cOut, { dy: 6, blur: 0 });
      io(vS, T.P('9b', 0.8, 0.95), cOut, { dy: 0, dx: -6, blur: 0 });
      chips.forEach((c, i) => io(c, T.P('9b', 0.6 + i * 0.08, 0.8 + i * 0.06), cOut, { dy: 6, blur: 0 }));
      io(bkp, T.P('9b', 0.85, 1), cOut, { dy: 6, blur: 0 });
      io(meaning, T.P('9b', 0.88, 1), cOut, { dy: 6 });
      // 9c
      const eIn = T.P('9c', 0.1, 0.4);
      io(W.el, eIn, 0, { dy: 12, blur: 4, s0: 1 });
      const st = 18 * T.L('9c', 0.25, 0.85);
      W.world.set(at(sim, st)); W.world.trail(0, sim, st);
      io(cap, T.P('9c', 0.3, 0.5), 0, { dy: 6, blur: 0 });
      io(next, T.P('9c', 0.2, 0.45));
      team.forEach((m, i) => io(m, T.P('9c', 0.35 + i * 0.1, 0.6 + i * 0.1)));
    };
  },
};
