// Scene 9 · what we can claim, and questions (Member 3)
import { put, io, fade, draw, clamp, lerp, ease, COL, DATA, simulate, at, svgIn, svgVis, s, heads, depth, worldBox, fmt2 } from './kit.js';
import { TEAM } from '../team.js';

const SUM = DATA.summary, FU = DATA.followup;
const strength = (n) => `<span style="display:inline-flex;gap:7px">${[0, 1, 2].map((k) => `<span style="width:18px;height:18px;border-radius:50%;box-sizing:border-box;${k < n ? `background:${COL.ink}` : `border:2px solid ${COL.ink4}`}"></span>`).join('')}</span>`;

export default {
  id: 'close', chapter: 'a3', speaker: 'M3', budget: 44,
  src: 'Claims: Figs. 7–11 · Follow-up diagnostic: docs/FOLLOWUP_PROTOCOL.md, runs/next_experiments_20261119 — curriculum + one-hot recipe, 5 seeds, 200 new 8×8 maps; not comparable with the primary test',
  beats: [
    { id: '9a', dur: 3.2, pdf: true, note: '最后总结三点。第一，PPO-LSTM 把 6×6 的平均成功率从约 91% 提高到 99%，三个种子都有提升。第二，每步重置记忆后，两种地图尺寸上的成功率都下降了。第三，主要局限是只测了三个种子，PPO-LSTM 在 8×8 上的成功率波动很大，从 9% 到 79%。它的训练时间也约是基线的三倍。' },
    { id: '9b', dur: 3.2, pdf: true, note: '我们还做了一组独立的后续实验，结合课程训练和 one-hot 编码，并把贪心选动作改为动作采样。在新的 8×8 地图上，迁移成功率达到 99.1%。' },
    { id: '9c', dur: 3.0, pdf: true, note: '以上就是我们的 DoorKey 项目。谢谢大家，欢迎提问。' },
  ],
  redline: '不要说“最终 99.9%”：那是叠加了规划器的结果，只在备用页。',
  mount(ctx) {
    const { front } = ctx;
    const hd = heads(front, '09 · Conclusions', [
      ['9a', 'What we can claim, <mark>ordered by strength of evidence</mark>.'],
      ['9b', ''],
      ['9c', 'Thank you. <em>Questions welcome.</em>', { y: 185 }],
    ]);

    // ---- 9a: three claims
    const CG = document.createElement('div'); CG.className = 'layer'; CG.style.transformOrigin = '120px 260px'; front.append(CG);
    const CLAIMS = [
      [3, 'PPO-LSTM improved 6×6 success across all three seeds.',
        `Mean final success &ensp; ${fmt2(SUM.ppo.s6[0])}% → ${fmt2(SUM.lstm.s6[0])}%`],
      [2, 'Memory helps the recurrent policy complete the task.',
        'Resetting memory before every action cut mean success by 28.0 pp on 6×6 and 36.3 pp on 8×8.'],
      [1, 'Limited seeds · 8×8 results varied widely · Longer training time',
        `PPO-LSTM scored ${[0, 1, 2].map(seed => DATA.perSeed[`lstm8_${seed}`].success + '%').join(', ')} (SD ${SUM.lstm.s8[1].toFixed(1)} pp). Mean training time rose from ${SUM.ppo.minutes.toFixed(1)} to ${SUM.lstm.minutes.toFixed(1)} min.`],
    ];
    const rows = CLAIMS.map(([n, claim, evidence], i) => put(CG, 'div', { x: 120, y: 278 + i * 160, w: 1680, html: `
      <div style="display:grid;grid-template-columns:108px 1fr;align-items:center;gap:24px;min-height:146px;padding:22px 30px;border-radius:10px;${n === 1 ? `border:2px dashed ${COL.fail}` : `background:${COL.card};border:1px solid ${COL.rule2}`}">
        ${strength(n)}
        <div>
          <div class="lbl" style="font-size:36px;font-weight:600;color:${COL.ink}">${claim}</div>
          <div class="small" style="font-size:25px;margin-top:8px">${evidence}</div>
        </div>
      </div>
    ` }));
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
    const meaning = put(FL, 'div.note', { x: 1208, y: 865, w: 420, html: 'much of the stall comes from greedy actions locking into a loop' });

    // ---- 9c: back to Fig. 1 — the LSTM's successful path, then the team
    const EL = document.createElement('div'); EL.className = 'layer'; front.append(EL);
    const W = worldBox(EL, 'm8', { x: 1160, y: 250, cell: 72, trails: [{ color: COL.lstm, width: 0.1 }] });
    const sim = simulate(DATA.traces.lstm_s0);
    const cap = put(EL, 'div.cap', { x: 1160, y: 250 + 576 + 20, html: '<b>Fig. 1’s map, again</b>&ensp;PPO-LSTM (seed 0) reaches the goal in 18 steps' });
    const team = TEAM.map((m, i) => put(EL, 'div', { x: 120, y: 372 + i * 145, w: 900, html: `
      <div style="display:flex;gap:20px;align-items:baseline">
        <span style="display:inline-grid;place-items:center;width:40px;height:40px;border-radius:50%;background:${COL.ink};color:${COL.paper};font:600 19px/1 var(--sans);flex:none;transform:translateY(8px)">${m.no}</span>
        <div>
          <div style="font:600 36px/1.2 var(--serif);color:${COL.ink}">${m.name} <span class="mono" style="font-size:18px;color:${COL.ink3};font-weight:400">${m.sid}</span></div>
          <div class="small" style="font-size:23px;margin-top:4px">${m.part}</div>
        </div>
      </div>
    ` }));

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      // 9a
      const up = T.P('9b', 0, 0.24, ease.inOut);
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
      io(meaning, T.P('9b', 0.88, 1), cOut, { dy: 6 });
      // 9c
      const eIn = T.P('9c', 0.1, 0.4);
      io(W.el, eIn, 0, { dy: 12, blur: 4, s0: 1 });
      const st = 18 * T.L('9c', 0.25, 0.85);
      W.world.set(at(sim, st)); W.world.trail(0, sim, st);
      io(cap, T.P('9c', 0.3, 0.5), 0, { dy: 6, blur: 0 });
      team.forEach((m, i) => io(m, T.P('9c', 0.35 + i * 0.1, 0.6 + i * 0.1)));
    };
  },
};
