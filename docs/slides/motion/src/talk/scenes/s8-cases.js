// Scene 8 · successes and failures (Member 3).
import { put, io, fade, draw, clamp, lerp, ease, COL, DATA, simulate, at, svgIn, svgVis, s, heads, note, depth, worldBox, moveBox, dotField, blockXY, hash } from './kit.js';
import { episodeTimeline } from './s1-open.js';

const CELL = 40, MW = 8 * CELL, MY = 300;
const MX = [140, 560, 980, 1400];
// translate + scale (origin 0 0) moving a box (x0, y0, w0) to (x1, y1, w1)
const boxT = (p, [x0, y0, w0], [x1, y1, w1]) => { const k = lerp(1, w1 / w0, p); return `translate(${(lerp(x0, x1, p) - x0 * k).toFixed(1)}px,${(lerp(y0, y1, p) - y0 * k).toFixed(1)}px) scale(${k.toFixed(4)})`; };
const SMALL = { y: 300, w: 256, xs: [120, 410, 700, 990] };   // 8c: the row shrinks to make room
const turns = (k) => DATA.traces[k].actions.slice(6).filter((a) => a === 0 || a === 1).length;
const CASES = [
  { key: 'lstm_s0', tag: 'lstm', name: 'PPO-LSTM', seed: 0, color: COL.lstm },
  { key: 'ppo_s1', tag: 'ppo', name: 'PPO', seed: 1, color: COL.ppo },
  { key: 'lstm_s2', tag: 'lstm', name: 'PPO-LSTM', seed: 2, color: COL.lstm },
  { key: 'lstm_s0_wiped', tag: 'lstm', name: 'PPO-LSTM', seed: 0, color: COL.lstm, wiped: true },
];

export default {
  id: 'cases', chapter: 'a3', speaker: 'M3', budget: 75,
  src: '<b>Fig. 10</b> artifacts/videos/traces/*.json — first 8×8 final-test map (episode seed 2,000,000) · greedy actions · cases picked by the pre-registered rule (docs/EXPERIMENT_PROTOCOL.md § Trajectories) · <b>Fig. 11</b> all 300 8×8 test episodes per method, by stage',
  beats: [
    { id: '8a', dur: 6.0, note: '（四宫格同步回放，先停 3 秒）回到 8×8 首张测试图。四个智能体都在第 3 步拾取钥匙，第 6 步开门。' },
    { id: '8b', dur: 14.0, note: '差异全在开门之后。只有正常 LSTM 种子 0 第 18 步到达终点；基线种子 1 停在门前反复开关门，LSTM 种子 2 停在门前原地左右转向，清空记忆的种子 0 站在门口左右转向，三者都没有穿过门，均超时。' },
    { id: '8c', dur: 4.6, pdf: true, note: '加上 6×6 首张图上基线 12 步成功，覆盖赛道要求的两成功两失败。案例均按“首张测试图或首个失败”的预设规则选取，未做筛选。' },
    { id: '8d', dur: 3.6, pdf: true, note: '把 8×8 全部 300 局按阶段拆开看：加记忆后，走到开门的局从 222 增至 266；但开门后失败反从 77 增至 102，其中 74 局集中在种子 2。我们直接观察到原地反复开关门与左右交替转向，隐状态为何锁死尚待进一步探针检验。' },
  ],
  redline: '只描述行为（反复开关门、左右转向），不要说“失败是因为忘了门”。',
  mount(ctx) {
    const { front } = ctx;
    const hd = heads(front, '08 · Successes and failures', [
      ['8a', 'Same map: all four take the <mark>key at step 3</mark> and open the <mark>door at step 6</mark>.'],
      ['8b', 'Only one agent goes <em>through</em> the door.'],
      ['8c', 'Two successes, two failures, <mark>picked by rule</mark>.'],
      ['8d', 'Memory gets more agents to the door. Failures <span class="hl nt">move to after it</span>.'],
    ]);

    // ---- 8a–8c: four replays on the same map
    const cases = CASES.map((c, i) => {
      const B = worldBox(front, 'm8', { x: MX[i], y: MY, cell: CELL, trails: [{ color: c.color, width: 0.09, dash: c.wiped ? [0.16, 0.12] : null }] });
      const sim = simulate(DATA.traces[c.key]);
      const lab = put(B.el, 'div', { x: MX[i], y: MY - 16, anchor: 'bl', html: `<span class="tag ${c.tag}" style="font-size:17px">${c.name}</span>&ensp;<span class="lbl" style="font-size:25px;color:${COL.ink}">seed ${c.seed}</span>${c.wiped ? `&ensp;<span class="lbl" style="font-size:24px;color:${COL.note}">memory wiped</span>` : ''}` });
      const ok = DATA.traces[c.key].success;
      const ev = put(B.el, 'div', { x: MX[i], y: MY + MW + 22, w: MW + 20, html: ok
        ? `<div style="font:600 26px/1.25 var(--sans);color:${COL.goal}">✓ goal at step ${sim.n - 1}</div><div class="small" style="font-size:24px">return ${(1 - 0.9 * (sim.n - 1) / 640).toFixed(3)}</div>`
        : `<div style="font:600 26px/1.25 var(--sans);color:${COL.ink2}">× timeout at step 640</div><div class="small" style="font-size:24px">${c.key === 'ppo_s1' ? `toggled the door ${sim.toggles}×` : `${c.wiped ? 'turned in the doorway' : 'turned left / right'} ${turns(c.key)}×`}</div>` });
      // frame: solid for the success, hollow dashed for failures (hollow = failure)
      const fr = s('rect', { x: MX[i] - 7, y: MY - 7, width: MW + 14, height: MW + 14, rx: 9, fill: 'none', stroke: ok ? COL.goal : COL.fail, 'stroke-width': 3, 'stroke-dasharray': ok ? '' : '10 8', style: 'visibility:hidden' });
      B.svg.append(fr);
      // A fixed viewport lets the camera examine the doorway without moving the labels.
      const viewport = s('svg', { x: MX[i], y: MY, width: MW, height: MW, style: 'overflow:hidden' });
      B.svg.insertBefore(viewport, fr);
      viewport.append(B.world.g);
      B.world.g.removeAttribute('transform');
      const [doorX, doorY] = sim.map.door;
      const crop = 3.5 * CELL;
      const cropX = clamp((doorX + 0.5) * CELL - crop / 2, 0, MW - crop);
      const cropY = clamp((doorY + 0.5) * CELL - crop / 2, 0, MW - crop);
      return { ...c, B, sim, lab, ev, fr, ok, viewport, crop, cropX, cropY };
    });
    const tsvg = svgIn(front);
    const tl = episodeTimeline(tsvg, 860, { x0: 330, w: 1260 });
    tl.mark('key', 3, 'key'); tl.mark('door', 6, 'door'); tl.mark('goal', 18, 'goal · seed 0');
    const stepL = put(front, 'div.mono', { x: 1590, y: 812, anchor: 'br', style: `font-size:22px;color:${COL.ink2}` });
    // 8c: the 6×6 success on the right
    const B6 = worldBox(front, 'm6', { x: 1380, y: SMALL.y, cell: 42, trails: [{ color: COL.ppo, width: 0.09 }] });
    const sim6 = simulate(DATA.traces.ppo_s0_6);
    const lab6 = put(B6.el, 'div', { x: 1380, y: SMALL.y - 14, anchor: 'bl', html: `<span class="tag ppo" style="font-size:16px">PPO</span>&ensp;<span class="lbl s" style="color:${COL.ink}">seed 0 · 6×6</span>` });
    const ev6 = put(B6.el, 'div', { x: 1380, y: SMALL.y + 252 + 18, html: `<div style="font:600 22px/1.25 var(--sans);color:${COL.goal}">✓ goal at step 12</div>` });
    const div6 = put(front, 'div', { x: 1312, y: SMALL.y - 40, w: 2, h: 340, style: `background:${COL.rule}` });
    const rule = put(front, 'div', { x: 120, y: 720, w: 1680, html: `<div class="kick">Selection rule · fixed per run, not chosen by outcome</div><div class="lbl" style="margin-top:12px;color:${COL.ink}">Each case is the <b>first test map</b> or the <b>first failure</b> of its run.</div><div class="small" style="margin-top:8px">Successes: PPO-LSTM s0 and PPO s0 (6×6) on their first test map · Failures: first 8×8 failure of PPO s1; first 8×8 failure after the door of PPO-LSTM s2 · The wiped run is a diagnostic on the same map, not one of the four.</div>` });

    // ---- 8d: 300 episodes per method, sorted by stage
    const DL = document.createElement('div'); DL.className = 'layer'; front.append(DL);
    const dsvg = svgIn(DL);
    const PIT = 11, BX = 420, BY = { ppo: 520, lstm: 740 };
    const field = dotField(dsvg, 600);
    const eps = [];
    ['ppo', 'lstm'].forEach((m, mi) => {
      const list = [];
      [0, 1, 2].forEach((sd) => { const st = DATA.episodes[`${m}8_${sd}`]; for (let j = 0; j < 100; j++) list.push({ m, sd, j, stg: +st[j], i: mi * 300 + sd * 100 + j }); });
      const sorted = [...list].sort((a, b) => a.stg - b.stg || a.sd - b.sd || a.j - b.j);
      sorted.forEach((e, q) => { e.q = q; });
      eps.push(...list);
    });
    const seg = (m) => [0, 1, 2].map((k) => eps.filter((e) => e.m === m && e.stg === k).length);
    const col = (q) => BX + Math.floor(q / 3) * PIT + PIT / 2;
    const row = (m, q) => BY[m] + (q % 3) * PIT + PIT / 2;
    const startXY = (e) => blockXY(e.m === 'ppo' ? 420 + e.sd * 130 : 1040 + e.sd * 130, 300, e.j, PIT);
    const LBL = ['before the door', 'after the door', 'success'];
    const bars = ['ppo', 'lstm'].map((m) => {
      const n = seg(m); let acc = 0;
      const tag = put(DL, 'div', { x: BX - 24, y: BY[m] + 16, anchor: 'cr', html: `<span class="tag ${m}">${m === 'ppo' ? 'PPO' : 'PPO-LSTM'}</span>` });
      const parts = n.map((v, k) => {
        const x0 = BX + (acc / 3) * PIT - 3, x1 = BX + ((acc + v) / 3) * PIT + 3; acc += v;
        const r = s('rect', { x: x0, y: BY[m] - 6, width: x1 - x0, height: 3 * PIT + 12, rx: 6, fill: 'none', stroke: k === 2 ? (m === 'ppo' ? COL.ppo : COL.lstm) : k === 1 ? COL.note : COL.fail, 'stroke-width': 2, style: 'visibility:hidden' });
        dsvg.append(r);
        const t = put(DL, 'div', { x: (x0 + x1) / 2, y: BY[m] - 14, anchor: 'bc', style: 'text-align:center;white-space:nowrap', html: `<span class="num" style="font-size:30px;color:${k === 2 ? (m === 'ppo' ? COL.ppoD : COL.lstmD) : k === 1 ? COL.note : COL.ink3}">${v}</span>` });
        return { r, t };
      });
      return { m, n, tag, parts };
    });
    const keyRow = put(DL, 'div', { x: BX, y: 860, html: LBL.map((l, k) => `<span style="display:inline-flex;align-items:center;gap:10px;margin-right:34px"><svg width="20" height="20"><circle cx="10" cy="10" r="7" fill="${k === 2 ? COL.ink2 : 'none'}" stroke="${k === 0 ? COL.fail : k === 1 ? COL.note : 'none'}" stroke-width="2.2"/></svg><span class="lbl s">${k === 2 ? 'success (filled)' : `failed ${l}`}</span></span>`).join('') });
    const s2 = eps.filter((e) => e.m === 'lstm' && e.stg === 1);
    const s2q = s2.filter((e) => e.sd === 2).map((e) => e.q);
    const hx0 = col(Math.min(...s2q)) - PIT / 2, hx1 = col(Math.max(...s2q)) + PIT / 2;
    const hdef = s('defs'); hdef.innerHTML = `<pattern id="s2Hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="8" stroke="${COL.note}" stroke-width="2" opacity=".5"/></pattern>`;
    dsvg.append(hdef);
    const hatch = s('rect', { x: hx0, y: BY.lstm - 2, width: hx1 - hx0, height: 3 * PIT + 4, fill: 'url(#s2Hatch)', style: 'visibility:hidden' });
    dsvg.append(hatch);
    const hl = put(DL, 'div', { x: (hx0 + hx1) / 2, y: BY.lstm + 3 * PIT + 16, anchor: 'tc', html: `<span class="small" style="color:${COL.note}">${s2q.length} of them from seed 2</span>` });
    const opened = put(DL, 'div', { x: 1480, y: 290, w: 400, html: `<div class="kick">Door opened</div><div style="margin-top:10px"><span class="num" style="font-size:48px;color:${COL.ppoD}">${bars[0].n[1] + bars[0].n[2]}</span><span style="font:500 30px/1 var(--sans);color:${COL.ink3}"> → </span><span class="num" style="font-size:48px;color:${COL.lstmD}">${bars[1].n[1] + bars[1].n[2]}</span></div><div class="small" style="margin-top:4px">of 300 test episodes (3 seeds × 100)</div>` });
    const obs = note(DL, dsvg, 1300, 860, 'observed: door toggling, left–right turns<br>cause not yet tested', { w: 520 });
    const blockLab = ['ppo', 'lstm'].map((m) => put(DL, 'div.small', { x: m === 'ppo' ? 420 : 1040, y: 262, html: `${m === 'ppo' ? 'PPO' : 'PPO-LSTM'} · 8×8 · seeds 0–2` }));

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      // Hold on pickup and unlocking before the four traces diverge.
      const shared = 3 * T.L('8a', 0.15, 0.44) + 3 * T.L('8a', 0.54, 0.86);
      const successEnd = cases[0].sim.n - 1;
      const successStep = shared + (successEnd - 6) * T.L('8b', 0.04, 0.33);
      const focusIn = T.P('8b', 0, 0.05);
      const restore = T.P('8b', 0.91, 0.98);
      const shrink = T.P('8c', 0, 0.35, ease.inOut);
      const out = T.P('8d', 0, 0.3);
      cases.forEach((c, i) => {
        const appear = T.P('8a', 0.02 + i * 0.03, 0.15 + i * 0.03);
        // Each failure shows the first few actual actions after unlocking,
        // then cuts to its recorded terminal state as the timeout label arrives.
        const start = 0.37 + (i - 1) * 0.18;
        const focus = c.ok
          ? focusIn * (1 - T.P('8b', 0.35, 0.40))
          : T.P('8b', start, start + 0.035) * (1 - T.P('8b', start + 0.15, start + 0.19));
        const excerpt = T.L('8b', start + 0.025, start + 0.14);
        const finalStep = c.sim.n - 1;
        const st = c.ok ? successStep : excerpt < 1 ? shared + 4 * excerpt : finalStep;
        const zoom = c.ok ? 0 : focus;
        const span = lerp(MW, c.crop, zoom);
        c.viewport.setAttribute('viewBox', [zoom * c.cropX, zoom * c.cropY, span, span].join(' '));
        c.B.world.set(at(c.sim, st));
        c.B.world.trail(0, c.sim, st);
        if (!c.ok) {
          const [hx, hy] = c.sim.trace.states.at(-1);
          c.B.world.heat([[hx, hy, clamp((st - 8) / 260)]], COL.ink2);
        }
        c.B.el._base = boxT(shrink, [MX[i], MY, MW], [SMALL.xs[i], SMALL.y, SMALL.w]);
        io(c.B.el, appear, out, { dy: 12, blur: 4, s0: 1 });
        const dim = 0.62 * focusIn * (1 - focus) * (1 - restore);
        c.viewport.style.opacity = String(1 - dim);
        const done = c.ok ? T.P('8b', 0.33, 0.37) : T.P('8b', start + 0.14, start + 0.17);
        io(c.ev, done, 0, { dy: 8, blur: 0 });
        io(c.lab, T.P('8a', 0.08 + i * 0.03, 0.25 + i * 0.03), 0, { dy: 6, blur: 0 });
        svgVis(c.fr, done); if (!c.ok) c.fr.style.strokeDashoffset = '0';
      });
      // Once the edit moves to individual excerpts, a shared clock would mislabel them.
      const clockVisible = T.P('8a', 0.05, 0.2) * (1 - T.P('8b', 0.35, 0.40));
      tl.set(clockVisible, successStep, {
        key: T.P('8a', 0.44, 0.49),
        door: T.P('8a', 0.86, 0.91),
        goal: T.P('8b', 0.33, 0.35),
      });
      stepL.textContent = `step ${Math.round(successStep)}`;
      fade(stepL, clockVisible);
      // 8c: 6×6 success, divider, rule
      const in6 = T.P('8c', 0.25, 0.5);
      io(B6.el, in6, out, { dy: 12, blur: 4, s0: 1 });
      const s6 = 12 * T.L('8c', 0.35, 0.8);
      B6.world.set(at(sim6, s6)); B6.world.trail(0, sim6, s6);
      io(ev6, T.P('8c', 0.8, 0.95), 0, { dy: 6, blur: 0 });
      io(lab6, T.P('8c', 0.3, 0.5), 0, { dy: 6, blur: 0 });
      io(div6, T.P('8c', 0.3, 0.5) * (1 - out), 0, { dy: 0, blur: 0 });
      io(rule, T.P('8c', 0.5, 0.85), out, { dy: 8 });
      // 8d: all episodes, sorted by stage
      depth(DL, T.P('8d', 0.05, 0.2), exit, { k: 0.02 });
      blockLab.forEach((e) => io(e, T.P('8d', 0.05, 0.2), T.P('8d', 0.3, 0.45), { dy: 6, blur: 0 }));
      const fly = T.L('8d', 0.28, 0.7);
      eps.forEach((e) => {
        const pop = clamp((T.L('8d', 0.05, 0.28) - hash(e.i) * 0.5) / 0.5);
        if (pop <= 0) { field.hide(e.i); return; }
        const u = ease.inOut(clamp((fly - hash(e.i + 7) * 0.35 - (e.q / 300) * 0.2) / 0.45));
        const [sx, sy] = startXY(e);
        const x = lerp(sx, col(e.q), u), y = lerp(sy, row(e.m, e.q), u);
        const look = e.stg === 2 ? 'succ' : e.stg === 1 ? 'wiped' : 'fail';
        field.place(e.i, x, y, lerp(1.5, PIT * 0.36, ease.out(pop)), look, e.m === 'ppo' ? COL.ppo : COL.lstm);
      });
      bars.forEach((b, bi) => {
        io(b.tag, T.P('8d', 0.55 + bi * 0.05, 0.75), 0, { dx: 8, dy: 0, blur: 0 });
        b.parts.forEach((p, k) => { svgVis(p.r, T.P('8d', 0.65 + k * 0.04, 0.78 + k * 0.04)); io(p.t, T.P('8d', 0.68 + k * 0.04, 0.82 + k * 0.04), 0, { dy: 6, blur: 0 }); });
      });
      io(keyRow, T.P('8d', 0.7, 0.9), 0, { dy: 6, blur: 0 });
      svgVis(hatch, T.P('8d', 0.82, 0.92)); io(hl, T.P('8d', 0.84, 0.95), 0, { dy: 6, blur: 0 });
      io(opened, T.P('8d', 0.75, 0.95));
      obs(T.P('8d', 0.88, 1));
    };
  },
};
