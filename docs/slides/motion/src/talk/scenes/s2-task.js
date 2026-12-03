// Scene 2 · task and a testable hypothesis (Member 1)
import {
  put, io, rise, fade, vis, hls, draw, clamp, lerp, ease, COL, DATA, simulate, at, viewCells, pin, svgIn, svgVis, fig, s,
  heads, worldBox, moveBox, place, note, win, dim, rig,
} from './kit.js';

const C6 = 96, X6 = 170, Y6 = 300;          // 2a–2c: big 6×6 training map
const C8 = 60;                              // 2d–2e: 8×8 test map
const TX = 1010, TY = 360, TC = 40;         // observation tensor (front layer)
const NAMES = { 0: 'unseen', 1: 'empty', 2: 'wall', 4: 'door', 5: 'key', 8: 'goal' };

export default {
  id: 'task', chapter: 'a1', speaker: 'M1', budget: 40,
  src: '<b>Fig. 2</b> artifacts/videos/traces/task_baseline_6x6.json · <b>Fig. 3</b> first 8×8 test map — observation encoding as in MiniGrid 3.1 (Grid.encode, process_vis)',
  beats: [
    { id: '2a', dur: 2.6, note: '任务是 DoorKey：房间被墙和锁门隔开，智能体需依次拾取钥匙、开门，再走到终点。' },
    { id: '2b', dur: 3.2, note: '它只能看到面前 7×7 的局部视野且无法穿墙。每格是物体、颜色、门状态三个离散编码，不是 RGB 像素。' },
    { id: '2c', dur: 2.4, note: '共 7 个离散动作：左转、右转、前进、拾取、放下、开关门和结束。' },
    { id: '2d', dur: 2.6, note: '训练只在 6×6 上进行，训完直接放到未见过的 8×8 测试零样本迁移。' },
    { id: '2e', dur: 3.6, pdf: true, note: '门和钥匙离开视野就不可见。我们假设：同样 100 万步预算下，携带回合内历史能提高最终 6×6 成功率；若三颗种子均值未提升，则不支持该假设。' },
  ],
  redline: '观测不是像素：说“离散编码”，不要说“图像”。',
  mount(ctx) {
    const { front } = ctx;
    const sim6 = simulate(DATA.traces.ppo_s0_6);
    const sim8 = simulate(DATA.traces.lstm_s0);
    const hd = heads(front, '02 · Task & hypothesis', [
      ['2a', 'The task: pick up the <mark>key</mark>, unlock the <mark>door</mark>, reach the <mark>goal</mark>.'],
      ['2b', 'It sees a <em>7×7 window</em> — as symbols, not pixels.'],
      ['2c', ''],
      ['2d', 'Train on 6×6. Test <span class="hl pp">zero-shot</span> on unseen 8×8.'],
      ['2e', '<span style="font-style:italic">H₁</span>: carrying <em>history within an episode</em> raises final 6×6 success.'],
    ]);

    // ---- the 6×6 training map (2a–2d)
    const B6 = worldBox(front, 'm6', { x: X6, y: Y6, cell: C6, trails: [{ color: COL.ppo, width: 0.06, dash: [0.14, 0.12] }] });
    const w6 = B6.world;
    const cap6 = fig(front, X6, Y6 + 6 * C6 + 22, 2, 'First 6×6 test map · dashed: the baseline’s 12-step solution (seed 0)');
    const pins = [[DATA.maps.m6.key, '1'], [DATA.maps.m6.door, '2'], [DATA.maps.m6.goal, '3']].map(([c, l]) => pin(w6, c[0], c[1], l, { r: 21 }));
    const steps = [
      ['1', 'Pick up the key', 'action <span class="mono">pickup</span> facing the key'],
      ['2', 'Unlock the door', '<span class="mono">toggle</span> while carrying the key'],
      ['3', 'Reach the goal', 'reward 1 − 0.9 · t / T, then the episode ends'],
    ].map(([n, a, b], i) => put(front, 'div', { x: 900, y: 360 + i * 130, html: `<div style="display:flex;gap:22px;align-items:flex-start"><span style="flex:none;display:grid;place-items:center;width:44px;height:44px;border-radius:50%;background:${COL.ink};color:${COL.paper};font:600 22px/1 var(--sans)">${n}</span><div><div class="lbl l" style="color:${COL.ink}">${a}</div><div class="small" style="margin-top:6px">${b}</div></div></div>` }));

    // ---- observation tensor (2b–2c): three stacked 7×7 layers, front = OBJECT
    const tsvg = svgIn(front);
    const obsState = at(sim6, 1);                  // t = 1: facing right, key below-left
    const cells = viewCells(DATA.maps.m6, obsState);
    const LAY = [['OBJECT', 0], ['COLOR', 1], ['STATE', 2]];
    const layers = LAY.slice().reverse().map(([name, ch], r) => {
      const k = 2 - r;                              // depth index: 0 front
      const g = s('g', { style: 'visibility:hidden' });
      const ox = TX + k * 30, oy = TY - k * 30;
      g.append(s('rect', { x: 0, y: 0, width: 7 * TC, height: 7 * TC, fill: COL.card, stroke: COL.ink2, 'stroke-width': 1.5 }));
      cells.forEach((c) => {
        const x = c.i * TC, y = c.j * TC;
        const v = c.code[ch];
        if (!c.vis) g.append(s('rect', { x, y, width: TC, height: TC, fill: COL.paper2 }));
        else if (ch === 0 && v === 2) g.append(s('rect', { x, y, width: TC, height: TC, fill: '#D5D1C8' }));
        if (k === 0 || true) {
          const t = s('text', { x: x + TC / 2, y: y + TC / 2 + 6, 'text-anchor': 'middle', 'font-size': 17, 'font-family': 'var(--mono)', fill: c.vis ? COL.ink : COL.ink4 });
          t.textContent = String(v);
          g.append(t);
        }
      });
      for (let i = 1; i < 7; i++) g.append(s('line', { x1: i * TC, y1: 0, x2: i * TC, y2: 7 * TC, stroke: COL.rule, 'stroke-width': 1 }), s('line', { x1: 0, y1: i * TC, x2: 7 * TC, y2: i * TC, stroke: COL.rule, 'stroke-width': 1 }));
      // the agent's own cell (bottom centre)
      g.append(s('path', { d: `M${3.5 * TC},${6.2 * TC} l${TC * 0.22},${TC * 0.5} h${-TC * 0.44}z`, fill: COL.ink, opacity: k === 0 ? 0.0 : 0 }));
      const lab = s('text', { x: 7 * TC + (2 - k) * 30 + 22, y: 20, 'font-size': 17, 'font-family': 'var(--mono)', 'letter-spacing': '.12em', fill: COL.ink2 });
      lab.textContent = name;
      g.append(lab);
      tsvg.append(g);
      return { g, k, ox, oy };
    });
    const dims = put(front, 'div', { x: TX + 7 * TC / 2, y: TY + 7 * TC + 18, anchor: 'tc', html: `<span class="mono" style="font-size:22px;color:${COL.ink}">7 × 7 × 3</span><span class="small">&ensp;integers, not RGB</span>` });
    const legend = put(front, 'div.mono', { x: TX - 20, y: TY + 7 * TC + 66, style: `font-size:17px;color:${COL.ink3}`, html: Object.entries(NAMES).map(([k, v]) => `<b style="color:${COL.ink};font-weight:500">${k}</b> ${v}`).join('&ensp;·&ensp;') });
    const occlN = note(front, tsvg, 1580, 300, 'walls block the view:<br>the goal room is unseen', { w: 300 });

    // ---- action chips (2c)
    const ACTS = [['0', '↺', 'left'], ['1', '↻', 'right'], ['2', '↑', 'forward'], ['3', '✋', 'pick up'], ['4', '↓', 'drop'], ['5', '⇄', 'toggle'], ['6', '■', 'done']];
    const chips = ACTS.map(([i, g, n], j) => put(front, 'div.chip', { x: 900 + j * 138, y: 850, html: `<span class="mono" style="font-size:15px;color:${COL.ink4}">${i}</span><span>${n}</span>`, style: 'padding:9px 15px;font-size:21px' }));
    const actK = put(front, 'div.kick', { x: 900, y: 812, html: '<b>7 discrete actions</b> · one per step' });

    // ---- 2d: train vs test
    const D6 = [X6, Y6, 6 * C6], D6to = [250, 380, 6 * 62];
    const stack = put(front, 'div', { x: 250, y: 380, w: 6 * 62, h: 6 * 62, style: `box-shadow:14px -14px 0 -1px ${COL.card},14px -14px 0 0 ${COL.rule},28px -28px 0 -1px ${COL.card},28px -28px 0 0 ${COL.rule}` });
    const lab6 = put(front, 'div', { x: 250, y: 318, html: `<span class="tag">Train</span>&ensp;<span class="lbl">6×6 · a new random layout every episode</span>` });
    const B8 = worldBox(front, 'm8', { x: 1040, y: 330, cell: C8, trails: [{ color: COL.lstm, width: 0.08 }] });
    const w8 = B8.world;
    const lab8 = put(front, 'div', { x: 1040, y: 268, html: `<span class="tag ghost">Test</span>&ensp;<span class="lbl">8×8 · never seen in training</span>` });
    const asvg = svgIn(front);
    const arr = s('path', { d: 'M700,566 C820,520 900,520 1010,560', pathLength: 1, fill: 'none', stroke: COL.ppo, 'stroke-width': 3, 'stroke-linecap': 'round' });
    const head = s('path', { d: 'M994,546 L1012,561 L990,569', pathLength: 1, fill: 'none', stroke: COL.ppo, 'stroke-width': 3, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
    asvg.append(arr, head);
    const zs = put(front, 'div.lbl', { x: 855, y: 498, anchor: 'bc', html: '<span style="color:var(--ppo-d)">zero-shot</span>' });
    const fixed = put(front, 'div.small', { x: 1040, y: 330 + 8 * C8 + 20, html: 'evaluated on 100 fixed test layouts' });

    // ---- 2e: hypothesis
    let sStar = sim8.trace.door + 1;
    for (let k = sim8.trace.door + 1; k < sim8.n; k++) {
      const cs = viewCells(DATA.maps.m8, at(sim8, k));
      const seen = cs.some((c) => c.vis && c.wx === DATA.maps.m8.door[0] && c.wy === DATA.maps.m8.door[1]);
      if (!seen) { sStar = k; break; }
    }
    const nsvg = svgIn(front);
    const outN = note(front, nsvg, 650, 360, 'the door is behind it:<br>out of view', { w: 230, to: [150 + 2.5 * 56, 310 + 2.5 * 56] });
    const card = put(front, 'div.card', { x: 920, y: 330, w: 880, html: `<div style="display:grid;grid-template-columns:200px 1fr;row-gap:30px;column-gap:24px;padding:40px 44px;border-left:6px solid ${COL.lstm};border-radius:12px">
      <div class="kick" style="padding-top:8px">Hypothesis</div><div style="font:500 30px/1.35 var(--serif)">With the same <b>1M-step</b> budget, a recurrent policy reaches a higher <b>final 6×6 success</b> (mean of 3 seeds).</div>
      <div class="kick" style="padding-top:6px">Falsified if</div><div class="lbl">the 3-seed mean does not improve.</div>
      <div class="kick" style="padding-top:6px">Primary metric</div><div class="lbl">final 6×6 success · greedy actions · 100 fixed test maps</div></div>` });
    const prereg = put(front, 'div.kick', { x: 920, y: 300, html: 'Stated before the comparison' });
    const cap8 = fig(front, 150, 310 + 448 + 22, 3, `PPO-LSTM (seed 0), step ${sStar} on the first 8×8 test map`);

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      // ---- 6×6 map: appears in 2a, sits behind in 2b–2c, shrinks in 2d, leaves in 2e
      rise(B6.el, T.P('2a', 0, 0.35), { dy: 16, blur: 5, s0: 1 });
      const shrink = T.P('2d', 0, 0.6, ease.inOut);
      moveBox(B6.el, shrink, D6, D6to);
      const out6 = T.P('2e', 0, 0.35);
      if (out6 > 0) { B6.el.style.opacity = String(1 - out6); B6.el.style.filter = `blur(${3 * out6}px)`; }
      // agent: start pose → turns right (2b) → turns down, picks up the key (2c)
      let st = 0;
      st += T.P('2b', 0, 0.2);
      st += T.P('2c', 0.3, 0.5) + T.P('2c', 0.6, 0.8);
      const A6 = at(sim6, st);
      w6.set(A6);
      // dashed solution path (2a), then hidden
      w6.trail(0, sim6, 12 * T.P('2a', 0.35, 0.95, ease.inOut));
      w6.trailOpacity(0, 0.8 * (1 - T.P('2b', 0, 0.3)) + 0.0 * shrink);
      pins.forEach((p, i) => { const v = T.P('2a', 0.3 + i * 0.12, 0.6 + i * 0.12) * (1 - T.P('2b', 0, 0.3)); svgVis(p, v); p.style.transform = `translate(0,${((1 - v) * -8).toFixed(2)}px)`; });
      io(cap6, T.P('2a', 0.4, 0.8), T.P('2b', 0, 0.3), { dy: 6, blur: 0 });
      steps.forEach((e, i) => io(e, T.P('2a', 0.35 + i * 0.12, 0.7 + i * 0.1), T.P('2b', 0, 0.3)));
      // camera-like emphasis: the 7×7 window on the map (2b–2c)
      const vwin = T.P('2b', 0.1, 0.4) * (1 - T.P('2c', 0.2, 0.35));
      w6.view(A6, vwin);
      // tensor lift-off: the front layer leaves the map window, unrotates, lands; back layers slide out
      const lift = T.P('2b', 0.3, 0.8, ease.inOut);
      const tOut = T.P('2d', 0, 0.3);
      const xs = cells.map((c) => c.wx), ys = cells.map((c) => c.wy);
      const wx0 = X6 + Math.min(...xs) * C6, wy0 = Y6 + Math.min(...ys) * C6;
      const rot0 = ((obsState.dir + 1) % 4) * 90;
      layers.forEach(({ g, k, ox, oy }) => {
        const own = k === 0 ? lift : T.P('2b', 0.65 + (k - 1) * 0.1, 0.95 + (k - 1) * 0.05, ease.out);
        const a = (k === 0 ? clamp(lift * 3) : own) * (1 - tOut);
        svgVis(g, a);
        if (a <= 0) return;
        let x, y, sc, rot;
        if (k === 0) {
          sc = lerp(C6 / TC, 1, lift); rot = lerp(rot0, 0, lift);
          x = lerp(wx0 + 3.5 * C6, ox + 3.5 * TC, lift); y = lerp(wy0 + 3.5 * C6, oy + 3.5 * TC, lift);
        } else { sc = 1; rot = 0; x = lerp(TX + 3.5 * TC, ox + 3.5 * TC, own); y = lerp(TY + 3.5 * TC, oy + 3.5 * TC, own); }
        g.setAttribute('transform', `translate(${x.toFixed(1)},${y.toFixed(1)}) rotate(${rot.toFixed(2)}) scale(${sc.toFixed(4)}) translate(${-3.5 * TC},${-3.5 * TC})`);
      });
      io(dims, T.P('2b', 0.75, 1), tOut);
      io(legend, T.P('2b', 0.8, 1), tOut);
      occlN(T.P('2b', 0.8, 1), tOut);
      // 2c: action chips, the two used here light up in turn
      io(actK, T.P('2c', 0, 0.3), tOut, { dy: 6, blur: 0 });
      chips.forEach((c, j) => {
        io(c, T.P('2c', 0.04 + j * 0.04, 0.3 + j * 0.04), tOut, { dy: 10, blur: 2 });
        const on = j === 1 ? T.P('2c', 0.3, 0.4) * (1 - T.P('2c', 0.55, 0.62)) : j === 3 ? T.P('2c', 0.6, 0.7) * (1 - T.P('2d', 0, 0.2)) : 0;
        c.style.background = on > 0.01 ? `rgba(27,32,39,${on.toFixed(3)})` : '';
        c.style.color = on > 0.5 ? COL.paper : '';
      });
      // 2d: train vs test
      io(lab6, T.P('2d', 0.4, 0.8), out6, { dy: 6, blur: 0 });
      const stk = T.P('2d', 0.5, 0.9) * (1 - out6);
      if (vis(stack, stk)) stack.style.opacity = String(stk);
      // 8×8 test map: grows in on 2d; on 2e moves left and replays to step sStar
      const g8 = T.P('2d', 0.3, 0.75);
      rise(B8.el, g8, { dy: 0, blur: 5, s0: 1 });
      const mv = T.P('2e', 0, 0.45, ease.inOut);
      moveBox(B8.el, mv, [1040, 330, 8 * C8], [150, 310, 448]);
      B8.el.style.opacity = String(g8 * (1 - exit));
      const s8 = sStar * T.P('2e', 0.35, 0.8, ease.inOut);
      const A8 = at(sim8, s8);
      w8.set(A8);
      w8.trail(0, sim8, s8);
      w8.view(A8, T.P('2e', 0.72, 0.9) * (1 - exit));
      io(lab8, T.P('2d', 0.45, 0.85), T.P('2e', 0, 0.25), { dy: 6, blur: 0 });
      io(fixed, T.P('2d', 0.6, 0.95), T.P('2e', 0, 0.25), { dy: 6, blur: 0 });
      const ap = T.P('2d', 0.55, 0.95, ease.inOut) * (1 - T.P('2e', 0, 0.25));
      svgVis(arr, ap > 0 ? 1 - T.P('2e', 0, 0.25) : 0); draw(arr, clamp(T.P('2d', 0.55, 0.9, ease.inOut)));
      svgVis(head, ap > 0 ? 1 - T.P('2e', 0, 0.25) : 0); draw(head, T.P('2d', 0.88, 0.98));
      io(zs, T.P('2d', 0.7, 1), T.P('2e', 0, 0.25));
      // 2e: card + note
      io(prereg, T.P('2e', 0.2, 0.5), exit, { dy: 6, blur: 0 });
      io(card, T.P('2e', 0.25, 0.7), exit);
      outN(T.P('2e', 0.82, 1), exit);
      io(cap8, T.P('2e', 0.75, 1), exit, { dy: 6, blur: 0 });
    };
  },
};
