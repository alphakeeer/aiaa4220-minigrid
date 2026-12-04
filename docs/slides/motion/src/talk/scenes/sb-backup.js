// Backup pages B1–B4 (Q&A only, not timed). Reached from the presenter view.
import { put, io, COL, DATA, heads, fmt2 } from './kit.js';

const SUM = DATA.summary;
// four-frame stack, per seed (docs/EXPERIMENT_HISTORY.md, primary test pool)
const STACK = { s6: [0, 97, 96], s8: [0, 61, 29] };
const per = (m, sz) => [0, 1, 2].map((sd) => DATA.perSeed[`${m}${sz}_${sd}`]);
const first80 = (curve) => { const c = curve.find(([, v]) => v >= 80); return c ? `${c[0] / 1000}k` : 'not reached'; };

// a plain academic table: header row + body rows; col widths in px
function table(parent, x, y, cols, head, rows, { size = 23, note } = {}) {
  const tpl = cols.map((w) => `${w}px`).join(' ');
  const cell = (v, i, h) => `<div style="padding:12px 14px;${i ? 'text-align:right;' : ''}${h ? `font:500 16px/1.2 var(--mono);letter-spacing:.1em;text-transform:uppercase;color:${COL.ink3}` : `font:400 ${size}px/1.3 var(--sans);color:${COL.ink}`}">${v}</div>`;
  const html = `<div style="display:grid;grid-template-columns:${tpl};border-top:2px solid ${COL.ink};border-bottom:2px solid ${COL.ink}">`
    + head.map((h, i) => cell(h, i, true)).join('')
    + rows.map((r) => r.map((v, i) => `<div style="border-top:1px solid ${COL.rule2}">${cell(v, i, false)}</div>`).join('')).join('')
    + `</div>${note ? `<div class="small" style="margin-top:14px">${note}</div>` : ''}`;
  return put(parent, 'div', { x, y, html });
}
const tag = (m) => `<span class="tag ${m === 'stack' ? 'ghost' : m}">${{ ppo: 'PPO', lstm: 'PPO-LSTM', stack: '4-frame stack' }[m]}</span>`;
const mk = (id, title, src, note, build) => ({
  id, chapter: 'bk', speaker: 'M3', src,
  beats: [{ id, dur: 0.8, pdf: true, note }],
  mount(ctx) {
    const { front } = ctx;
    const hd = heads(front, `Backup ${id.toUpperCase()}`, [[id, title]]);
    const els = build(front);
    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      els.forEach((e, i) => io(e, T.P(id, 0.1 + i * 0.1, 0.6 + i * 0.1), exit, { dy: 8 }));
    };
  },
});

export const B1 = mk('b1', 'Frame stacking: one of three seeds <span class="hl nt">never learned</span>.',
  'docs/results/raw/memory_primary/aggregate.csv · docs/EXPERIMENT_HISTORY.md — same primary test maps (2,000,000–2,000,099), greedy, 3 seeds',
  'Q3：做过四帧堆叠对照，64.33% ± 55.72，种子 0 完全失败（6×6 与 8×8 都是 0%）；四帧窗口之外的历史它看不到。',
  (f) => [
    table(f, 120, 270, [330, 250, 290, 250, 290], ['method', '6×6 per seed', '6×6 mean ± SD', '8×8 per seed', '8×8 mean ± SD'], [
      [tag('ppo'), per('ppo', 6).map((p) => p.success).join(' · '), `${fmt2(SUM.ppo.s6[0])} ± ${fmt2(SUM.ppo.s6[1])}`, per('ppo', 8).map((p) => p.success).join(' · '), `${fmt2(SUM.ppo.s8[0])} ± ${fmt2(SUM.ppo.s8[1])}`],
      [tag('stack'), STACK.s6.join(' · '), `${fmt2(DATA.frameStack[0][0] * 100)} ± ${fmt2(DATA.frameStack[0][1] * 100)}`, STACK.s8.join(' · '), `${fmt2(DATA.frameStack[1][0] * 100)} ± ${fmt2(DATA.frameStack[1][1] * 100)}`],
      [tag('lstm'), per('lstm', 6).map((p) => p.success).join(' · '), `${fmt2(SUM.lstm.s6[0])} ± ${fmt2(SUM.lstm.s6[1])}`, per('lstm', 8).map((p) => p.success).join(' · '), `${fmt2(SUM.lstm.s8[0])} ± ${fmt2(SUM.lstm.s8[1])}`],
    ], { size: 25, note: 'Success rate (%) on the final test · per seed: seeds 0 · 1 · 2 · four stacked observations, zero frames at the start of an episode' }),
    put(f, 'div.note', { x: 120, y: 700, w: 900, html: 'a 4-frame window cannot see further back than 4 steps; the LSTM state has no fixed horizon' }),
  ]);

export const B2 = mk('b2', 'The follow-up chain: <mark>sampling</mark> removes most of the stall.',
  'docs/FOLLOWUP_PROTOCOL.md · runs/next_experiments_20261119 — curriculum + one-hot PPO-LSTM, 5 seeds, 200 new 8×8 maps; a different recipe and different maps from the primary test',
  'Q8：课程 + one-hot，5 种子、200 张新 8×8 图：贪心 91.20% → 纯策略采样 99.13% ± 0.63。99.90% 是再叠加局部规划器的混合结果，规划器不是学出来的，所以不作主线结论。',
  (f) => {
    const FU = DATA.followup;
    const step = (x, k, a, b, v, c, dash) => put(f, 'div', { x, y: 330, w: 470, html: `<div style="padding:26px 30px;border-radius:12px;${dash ? `border:2px dashed ${COL.fail}` : `background:${COL.card};border:1px solid ${COL.rule2}`}"><div class="kick">${k}</div><div class="lbl l" style="color:${COL.ink};margin-top:10px">${a}</div><div class="small" style="margin-top:4px">${b}</div><div style="margin-top:22px"><span class="num" style="font-size:56px;color:${c}">${fmt2(v[0])}%</span><span class="num" style="font-size:26px;color:${COL.ink3}"> ± ${fmt2(v[1])}</span></div></div>` });
    return [
      step(120, 'Step 1', 'greedy actions', 'frozen weights, argmax', FU.greedy, COL.ink2),
      step(700, 'Step 2', 'sampled actions', 'same weights, sample from π', FU.sample, COL.lstmD),
      step(1280, 'Step 3 · hybrid', '+ a hand-written local planner', 'not learned → not a main claim', FU.plan, COL.ink3, true),
      put(f, 'div', { x: 120, y: 720, html: ['curriculum + one-hot', `${FU.seeds} seeds`, `${FU.maps} new 8×8 maps`, 'not comparable with the primary test'].map((t, i) => `<span class="chip${i === 3 ? ' red' : ''}" style="font-size:20px">${t}</span>`).join('&ensp;') }),
    ];
  });

export const B3 = mk('b3', 'Environment and platform: <mark>one machine</mark> for every compared run.',
  'docs/ENVIRONMENT.md · docs/ENVIRONMENT_VALIDATION.md · docs/REPRODUCIBILITY.md',
  'Q6：Windows 上的早期批次是另一平台的独立批次，种子 1 从未学会（6×6 65.33%、8×8 28.33%）。方法比较只用同机批次，避免跨平台挑种子。',
  (f) => [
    table(f, 120, 270, [300, 640], ['component', 'version / setting'], [
      ['MiniGrid', '3.1.0'], ['Gymnasium', '1.2.2'], ['Stable-Baselines3', '2.7.1'], ['SB3-Contrib', '2.7.0 (RecurrentPPO)'], ['PyTorch', '2.5.1, CPU'], ['Hardware', 'macOS ARM64 · 1 env · 1 thread'], ['Code', 'commit 6a9e600'],
    ], { size: 23 }),
    put(f, 'div.card.dash', { x: 1200, y: 270, w: 600, html: `<div style="padding:26px 30px"><div class="kick">Earlier Windows cohort · kept apart</div><div style="margin-top:16px"><span class="num" style="font-size:44px;color:${COL.ppoD}">${DATA.windows.s6}%</span><span class="small"> 6×6</span>&emsp;<span class="num" style="font-size:44px;color:${COL.ppoD}">${DATA.windows.s8}%</span><span class="small"> 8×8</span></div><div class="lbl s" style="margin-top:14px;color:${COL.ink2}">Baseline, 3 seeds; seed 1 never learned. A different platform, so it is never mixed with the compared runs.</div></div>` }),
  ]);

export const B4 = mk('b4', 'Final tests and learning speed, by training seed.',
  'docs/results/raw/memory_primary/*/evaluation.csv · steps to 80%: first scheduled dev evaluation ≥ 80% (50k resolution)',
  'Q1 / Q4 备查：逐种子次要指标。注意 LSTM 种子 2 在 8×8 开门 83 局但只成功 9 局。',
  (f) => {
    const rows = [];
    ['ppo', 'lstm'].forEach((m) => [0, 1, 2].forEach((sd) => {
      const a = DATA.perSeed[`${m}6_${sd}`], b = DATA.perSeed[`${m}8_${sd}`];
      rows.push([`${tag(m)}&ensp;seed ${sd}`, a.success, a.mean_return.toFixed(3), first80(DATA.curves[m][sd]), b.success, b.mean_return.toFixed(3), b.door, b.median_steps == null ? 'N/A' : b.median_steps]);
    }));
    return [table(f, 120, 260, [225, 180, 210, 220, 180, 210, 225, 240], ['run', '6×6 success', '6×6 return', 'dev: first ≥ 80%', '8×8 success', '8×8 return', '8×8 door opened', '8×8 median steps'], rows, { size: 23, note: 'Per seed and size: 100 final episodes. Return is the mean across all 100. Median steps uses successful episodes only.' })];
  });

export const BACKUPS = [B1, B2, B3, B4];
