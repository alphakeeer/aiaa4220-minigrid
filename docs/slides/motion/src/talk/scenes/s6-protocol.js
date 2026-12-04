// Scene 6 · the controlled protocol (Member 2)
import { put, io, fade, draw, clamp, lerp, ease, COL, DATA, svgIn, svgVis, s, heads, note, depth, dotField, blockXY } from './kit.js';

const LANE = { ppo: 450, lstm: 610 }, LX0 = 360, LX1 = 1720;
const GATES = [[640, '1M steps', 'same budget'], [920, 'seeds 0 · 1 · 2', 'same training seeds'], [1200, '100 fixed maps', 'same test maps'], [1480, 'one evaluator', 'same code, greedy']];

const lockSvg = (sz = 64) => `<svg width="${sz}" height="${sz * 1.2}" viewBox="0 0 30 36" style="overflow:visible"><path class="sh" d="M8 16 V10 a7 7 0 0 1 14 0 V16" fill="none" stroke="${COL.ink}" stroke-width="3" stroke-linecap="round"/><rect x="3" y="15" width="24" height="19" rx="3.5" fill="${COL.ink}"/><circle cx="15" cy="24" r="2.6" fill="${COL.paper}"/></svg>`;

export default {
  id: 'protocol', chapter: 'a2', speaker: 'M2', budget: 42,
  src: '<b>Fig. 6</b> docs/EXPERIMENT_PROTOCOL.md — development maps 1,000,000–1,000,099 (6×6) · final test maps 2,000,000–2,000,099 (6×6 and 8×8) · mean ± sample SD (ddof = 1) over training seeds',
  beats: [
    { id: '6a', dur: 2.8, note: '改完怎么比得公平？两边走完全一样的流程：同 100 万步、同三个种子、同批固定地图，和同一套评测代码。' },
    { id: '6b', dur: 3.2, note: '为防止“看答案挑模型”，开发集只画曲线、绝不调参；测试集全程锁定，训完只测一次，一律评第 100 万步最终模型，不挑最高存档。' },
    { id: '6c', dur: 3.2, pdf: true, note: '主指标看 6×6 成功率，同时报 8×8 零样本和次要指标。关键一点：同一模型跑 100 局共享权重，不算 100 个独立样本，误差按 3 个训练种子算标准差。' },
  ],
  redline: '不要把 300 局当作 300 个独立样本。',
  mount(ctx) {
    const { front } = ctx;
    const hd = heads(front, '06 · Protocol', [
      ['6a', 'Both methods run through the <mark>identical pipeline</mark>.'],
      ['6b', 'Dev maps only draw curves. Test maps are <mark>opened once</mark>.'],
      ['6c', 'The unit of uncertainty is the <mark>training seed</mark> (n = 3).'],
    ]);

    // ---- 6a: two lanes through four gates
    const AL = document.createElement('div'); AL.className = 'layer'; front.append(AL);
    const asvg = svgIn(AL);
    const lanes = Object.entries(LANE).map(([m, y]) => {
      const l = s('path', { d: `M${LX0},${y} H${LX1}`, pathLength: 1, stroke: m === 'ppo' ? COL.ppo : COL.lstm, 'stroke-width': 2.4, fill: 'none', opacity: 0.55 });
      asvg.append(l);
      const tag = put(AL, 'div', { x: LX0 - 24, y, anchor: 'cr', html: `<span class="tag ${m}">${m === 'ppo' ? 'PPO' : 'PPO-LSTM'}</span>` });
      return { m, y, l, tag };
    });
    const gates = GATES.map(([x, a, b]) => {
      const g = s('g', { style: 'visibility:hidden' });
      const bar = s('rect', { x: x - 7, y: LANE.ppo - 70, width: 14, height: LANE.lstm - LANE.ppo + 140, rx: 7, fill: COL.paper2, stroke: COL.ink2, 'stroke-width': 1.6 });
      const glow = s('rect', { x: x - 7, y: LANE.ppo - 70, width: 14, height: LANE.lstm - LANE.ppo + 140, rx: 7, fill: COL.hi, opacity: 0 });
      g.append(bar, glow);
      asvg.append(g);
      const lab = put(AL, 'div', { x, y: LANE.ppo - 92, anchor: 'bc', style: 'text-align:center', html: `<div class="lbl s" style="color:${COL.ink}">${a}</div><div class="small" style="font-size:19px;margin-top:2px">${b}</div>` });
      return { x, g, glow, lab };
    });
    // three runs per lane (seed 0, 1, 2) travel together
    const runs = [];
    Object.entries(LANE).forEach(([m, y]) => [0, 1, 2].forEach((sd) => {
      const r = s('rect', { width: 26, height: 26, rx: 5, fill: m === 'ppo' ? COL.ppo : COL.lstm, stroke: COL.card, 'stroke-width': 2, style: 'visibility:hidden' });
      asvg.append(r);
      runs.push({ m, y, sd, r });
    }));
    const endL = put(AL, 'div', { x: LX1 + 20, y: (LANE.ppo + LANE.lstm) / 2, anchor: 'cl', html: `<div class="lbl s" style="color:${COL.ink}">results</div><div class="small" style="font-size:19px">per seed</div>` });
    const arrive = put(AL, 'div.small', { x: 960, y: 800, anchor: 'tc', html: 'each square is one training run · the two methods differ only inside the policy' });

    // ---- 6b: dev box, test box, and the training timeline
    const BL = document.createElement('div'); BL.className = 'layer'; front.append(BL);
    const bsvg = svgIn(BL);
    const box = (x, kind, title, sub, w = 700) => put(BL, 'div.card' + (kind === 'test' ? '' : '.dash'), { x, y: 270, w, html: `<div style="padding:26px 30px;min-height:250px;box-sizing:border-box"><div class="kick" style="color:${COL.ink}"><b>${kind.toUpperCase()}</b> · ${title}</div><div class="small" style="margin-top:8px">${sub}</div><div class="mp" style="display:flex;gap:8px;margin-top:22px"></div></div>` });
    const dev = box(160, 'dev', 'maps 1,000,000–1,000,099', '6×6 · evaluated at step 0 and every 50,000 steps');
    const test = box(1060, 'test', 'maps 2,000,000–2,000,099', '6×6 and 8×8 · final model only · greedy actions');
    // a row of map tiles inside each box
    [[dev, 6], [test, 8]].forEach(([b, n]) => {
      const mp = b.querySelector('.mp');
      for (let i = 0; i < 12; i++) mp.insertAdjacentHTML('beforeend', `<span style="width:38px;height:38px;border:1.5px solid ${COL.ink3};border-radius:3px;background:${i % 3 === 1 ? COL.paper2 : COL.card};position:relative">${i === 11 ? '' : ''}</span>`);
      mp.insertAdjacentHTML('beforeend', `<span class="small" style="align-self:center;margin-left:6px">… 100</span>`);
    });
    const lk = put(BL, 'div', { x: 1060 + 700 - 54, y: 290, anchor: 'tc', html: lockSvg(46) });
    const lkSh = lk.querySelector('.sh');
    // timeline
    const TY = 700, TX0 = 260, TX1 = 1660;
    const tX = (k) => lerp(TX0, TX1, k / 20);
    const axis = s('path', { d: `M${TX0},${TY} H${TX1}`, pathLength: 1, stroke: COL.ink, 'stroke-width': 2.2, fill: 'none' });
    bsvg.append(axis);
    const ticks = Array.from({ length: 21 }, (_, k) => { const t = s('line', { x1: tX(k), y1: TY - (k % 10 === 0 ? 12 : 7), x2: tX(k), y2: TY + (k % 10 === 0 ? 12 : 7), stroke: COL.ink2, 'stroke-width': k % 10 === 0 ? 2.2 : 1.4 }); bsvg.append(t); return t; });
    const tl = [[0, '0'], [10, '500k'], [20, '1M']].map(([k, str]) => put(BL, 'div.mono', { x: tX(k), y: TY + 24, anchor: 'tc', style: `font-size:18px;color:${COL.ink3}`, text: str }));
    const tlab = put(BL, 'div.small', { x: TX0, y: TY - 40, html: 'training steps' });
    // dev evaluations: a dot per checkpoint rises to the dev box
    const devDots = Array.from({ length: 21 }, (_, k) => { const c = s('circle', { cx: tX(k), cy: TY, r: 5.5, fill: COL.ink2, style: 'visibility:hidden' }); bsvg.append(c); return c; });
    const devLink = s('path', { d: `M${tX(6)},${TY - 16} C${tX(6)},${600} ${510},${600} ${510},${528}`, pathLength: 1, stroke: COL.ink3, 'stroke-width': 1.8, fill: 'none', 'stroke-dasharray': '' });
    bsvg.append(devLink);
    const devUse = put(BL, 'div', { x: 560, y: 560, html: `<span class="lbl s" style="color:${COL.ink}">curves only</span><span class="small">&ensp;no tuning, no model selection</span>` });
    const head = s('path', { d: `M0,-14 L9,0 L0,14 L-9,0z`, fill: COL.ink, style: 'visibility:hidden' });
    bsvg.append(head);
    const finL = s('path', { d: `M${tX(20)},${TY - 16} V${540}`, pathLength: 1, stroke: COL.ink, 'stroke-width': 2.4, fill: 'none' });
    bsvg.append(finL);
    const finT = put(BL, 'div', { x: tX(20) + 18, y: 590, html: `<div class="lbl s" style="color:${COL.ink}">final model</div><div class="small" style="font-size:19px">opened once</div>` });
    const noPick = note(BL, bsvg, 900, 800, 'no best-checkpoint picking:<br>always the 1,000,000-step model', { w: 420 });

    // ---- 6c: primary vs secondary, and the unit of uncertainty
    const CL = document.createElement('div'); CL.className = 'layer'; front.append(CL);
    const csvg = svgIn(CL);
    const prim = put(CL, 'div', { x: 120, y: 260, html: `<div class="kick">Primary</div><div style="font:600 46px/1.15 var(--serif);color:${COL.ink};margin-top:12px">Final 6×6 success</div><div class="kick" style="margin-top:34px">Also reported</div><div style="font:500 32px/1.2 var(--serif);color:${COL.ink2};margin-top:10px">8×8 zero-shot success</div>` });
    const SEC = ['mean return', 'median steps (successes)', 'dev AUC', 'steps to 80%', 'wall-clock time'];
    const secK = put(CL, 'div.kick', { x: 120, y: 520, html: 'Secondary' });
    const secs = SEC.map((t) => put(CL, 'div', { x: 0, y: 0, html: `<span class="chip">${t}</span>` }));
    // two rows of chips under the primary block
    [[0, 1], [2, 3, 4]].forEach((row, r) => { let cx = 120; row.forEach((i) => { secs[i].style.left = cx + 'px'; secs[i].style.top = 560 + r * 56 + 'px'; cx += SEC[i].length * 11.5 + 52; }); });
    // seeds with their 100-episode blocks
    const SX = [1000, 1260, 1520], SY = 330, P = 14;
    const field = dotField(csvg, 300);
    const st = DATA.episodes;
    const seedH = SX.map((x, k) => put(CL, 'div', { x: x + 5 * P, y: SY - 50, anchor: 'tc', html: `<span class="chip ink" style="font-size:19px">seed ${k}</span>` }));
    const blkCap = put(CL, 'div.small', { x: SX[0], y: 226, html: 'e.g. PPO-LSTM, final 6×6 test · one dot = one episode' });
    const braceX0 = SX[0], braceX1 = SX[2] + 10 * P, BY = SY + 10 * P + 26;
    const brace = s('path', { d: `M${braceX0},${BY} q0,16 16,16 H${(braceX0 + braceX1) / 2 - 16} q16,0 16,16 q0,-16 16,-16 H${braceX1 - 16} q16,0 16,-16`, pathLength: 1, stroke: COL.ink2, 'stroke-width': 2, fill: 'none' });
    csvg.append(brace);
    const nGood = put(CL, 'div', { x: (braceX0 + braceX1) / 2, y: BY + 50, anchor: 'tc', html: `<span style="font:600 46px/1 var(--serif);color:${COL.ink}">n = 3</span><span class="lbl s">&ensp;independent training runs</span>` });
    const nBad = put(CL, 'div', { x: (braceX0 + braceX1) / 2, y: BY + 128, anchor: 'tc', html: `<span class="bad" style="font:500 34px/1 var(--serif);color:${COL.ink3}">n = 300 episodes</span>` });
    const strike = s('path', { d: `M${(braceX0 + braceX1) / 2 - 140},${BY + 147} L${(braceX0 + braceX1) / 2 + 140},${BY + 143}`, pathLength: 1, stroke: COL.note, 'stroke-width': 3.5, fill: 'none', 'stroke-linecap': 'round' });
    csvg.append(strike);
    const why = note(CL, csvg, 1060, 720, 'episodes from one model share its weights:<br>they are not independent samples', { w: 560 });
    const sdl = put(CL, 'div.small', { x: 120, y: 730, w: 680, html: 'Every number reported as <b>mean ± sample SD</b> across the three seeds, with each seed shown.' });

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      // 6a
      depth(AL, T.P('6a', 0, 0.2), T.P('6b', 0, 0.3), { k: 0.02 });
      lanes.forEach((L, i) => { svgVis(L.l, 1); draw(L.l, T.P('6a', 0.02 + i * 0.05, 0.3 + i * 0.05, ease.inOut)); io(L.tag, T.P('6a', 0.05 + i * 0.05, 0.3), 0, { dy: 0, dx: -8, blur: 0 }); });
      gates.forEach((G, i) => { svgVis(G.g, T.P('6a', 0.1 + i * 0.05, 0.3 + i * 0.05)); io(G.lab, T.P('6a', 0.12 + i * 0.05, 0.35 + i * 0.05), 0, { dy: 6, blur: 0 }); });
      const mv = T.P('6a', 0.3, 0.95, ease.inOut);
      const xr = lerp(LX0 + 20, LX1 - 30, mv);
      runs.forEach((R) => {
        const x = xr - R.sd * 34 - (R.m === 'lstm' ? 0 : 0);
        R.r.setAttribute('x', (x - 13).toFixed(1)); R.r.setAttribute('y', R.y - 13);
        svgVis(R.r, T.P('6a', 0.25, 0.35));
      });
      gates.forEach((G) => { const d = Math.abs(xr - 34 - G.x); G.glow.setAttribute('opacity', (clamp(1 - d / 90) * 0.9).toFixed(3)); });
      io(endL, T.P('6a', 0.85, 1), 0, { dy: 0, dx: -6, blur: 0 });
      io(arrive, T.P('6a', 0.7, 1), 0, { dy: 6, blur: 0 });
      // 6b
      depth(BL, T.P('6b', 0, 0.2), T.P('6c', 0, 0.3), { k: 0.02 });
      io(dev, T.P('6b', 0.02, 0.25)); io(test, T.P('6b', 0.06, 0.3));
      io(lk, T.P('6b', 0.15, 0.3), 0, { dy: -10, blur: 0 });
      svgVis(axis, 1); draw(axis, T.P('6b', 0.15, 0.4, ease.inOut));
      ticks.forEach((t, k) => svgVis(t, T.P('6b', 0.2 + k * 0.008, 0.3 + k * 0.008)));
      tl.forEach((e) => fade(e, T.P('6b', 0.3, 0.45))); fade(tlab, T.P('6b', 0.3, 0.45));
      const play = T.L('6b', 0.35, 0.8);                 // playhead 0..1 over training
      const kk = play * 20;
      devDots.forEach((d, k) => svgVis(d, clamp((kk - k + 0.3) * 3)));
      svgVis(head, play > 0 && play < 1 ? 1 : 0);
      head.setAttribute('transform', `translate(${lerp(TX0, TX1, play).toFixed(1)},${TY})`);
      svgVis(devLink, 1); draw(devLink, T.P('6b', 0.45, 0.6));
      io(devUse, T.P('6b', 0.5, 0.7), 0, { dy: 6, blur: 0 });
      const op = T.P('6b', 0.8, 0.9, ease.inOut);
      svgVis(finL, 1); draw(finL, op);
      io(finT, T.P('6b', 0.82, 0.95), 0, { dy: 6, blur: 0 });
      lkSh.style.transform = `translate(0,${(-7 * T.P('6b', 0.88, 0.98, ease.back)).toFixed(2)}px)`;
      noPick(T.P('6b', 0.85, 1));
      // 6c
      depth(CL, T.P('6c', 0, 0.2), exit, { k: 0.02 });
      io(prim, T.P('6c', 0.02, 0.3));
      io(secK, T.P('6c', 0.12, 0.3), 0, { dy: 6, blur: 0 });
      secs.forEach((e, i) => io(e, T.P('6c', 0.15 + i * 0.04, 0.35 + i * 0.04), 0, { dy: 6, blur: 0 }));
      io(sdl, T.P('6c', 0.75, 0.95), 0, { dy: 6, blur: 0 });
      io(blkCap, T.P('6c', 0.2, 0.4), 0, { dy: 6, blur: 0 });
      seedH.forEach((e, k) => io(e, T.P('6c', 0.2 + k * 0.06, 0.4 + k * 0.06), 0, { dy: 6, blur: 0 }));
      SX.forEach((x0, k) => {
        const p = T.L('6c', 0.25 + k * 0.06, 0.55 + k * 0.06);
        const stg = st[`lstm6_${k}`];
        for (let j = 0; j < 100; j++) {
          const i = k * 100 + j, u = clamp((p - (j / 100) * 0.6) / 0.4);
          if (u <= 0) { field.hide(i); continue; }
          const [x, y] = blockXY(x0, SY, j, P);
          field.place(i, x, y, lerp(1.5, P * 0.36, ease.out(u)), u < 0.85 ? 'ghost' : stg[j] === '2' ? 'succ' : 'fail', COL.lstm);
        }
      });
      svgVis(brace, 1); draw(brace, T.P('6c', 0.5, 0.7, ease.inOut));
      io(nGood, T.P('6c', 0.55, 0.75));
      io(nBad, T.P('6c', 0.65, 0.8), 0, { dy: 6, blur: 0 });
      svgVis(strike, 1); draw(strike, T.P('6c', 0.78, 0.88));
      why(T.P('6c', 0.8, 1));
    };
  },
};
