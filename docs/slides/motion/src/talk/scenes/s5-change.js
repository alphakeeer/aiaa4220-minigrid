// Scene 5 · one controlled change (Member 2)
import { put, io, fade, draw, count, clamp, lerp, ease, COL, DATA, svgIn, svgVis, s, heads, note, depth, int } from './kit.js';
import { makeNet } from '../net.js';
import { makeChain, CH } from '../chain.js';

const LSTM_AT = [1105, 416];      // screen position of the actor-side LSTM in the network figure

const lock = (c = COL.ink) => `<svg width="30" height="36" viewBox="0 0 30 36" style="flex:none;overflow:visible"><path class="sh" d="M8 16 V10 a7 7 0 0 1 14 0 V16" fill="none" stroke="${c}" stroke-width="3" stroke-linecap="round"/><rect x="3" y="15" width="24" height="19" rx="3.5" fill="${c}"/><circle cx="15" cy="24" r="2.6" fill="${COL.paper}"/></svg>`;

export default {
  id: 'change', chapter: 'a2', speaker: 'M2', budget: 46,
  src: '<b>Fig. 5</b> configs/ppo_lstm.json · SB3-Contrib RecurrentPPO, lstm_hidden_size = 128, one layer, separate actor / critic LSTMs · observations: PPO-LSTM seed 0, first 8×8 test map',
  beats: [
    { id: '5a', dur: 3.2, note: '谢谢 Zilang。基线在 6×6 基本学会了，但只看 7×7 视野在更大图上受限。按手册里的记忆选项，我们只改一处：保留原来的 CNN，在 actor 和 critic 后面各加一层 128 单元的 LSTM。' },
    { id: '5b', dur: 3.4, pdf: true, note: '它怎么起作用？一局里，隐状态一步步往后传，新开一局再清零。像第 8 步门已经出了视野，前面看过的信息还有机会留在状态里。' },
    { id: '5c', dur: 3.4, pdf: true, note: '为了确定变化来自记忆，观测、CNN、奖励、PPO 超参、100 万步和贪心测试全都锁死。只有两点跟着变：按时间顺序训练改用 RecurrentPPO，参数从 17 万涨到 43 万，这点待会儿在 7b 会专门做对照。' },
  ],
  redline: '不要说“LSTM 记住了门的位置”：只说“信息有机会保留”。',
  mount(ctx) {
    const { front } = ctx;
    const hd = heads(front, '05 · One controlled change', [
      ['5a', 'Add an <em>LSTM inside each branch</em>.'],
      ['5b', 'Its hidden state <em>h</em> carries across steps, and resets each episode.'],
      ['5c', 'The model grows. The <mark>training budget</mark> stays fixed.'],
    ]);

    // ---- 5a: the network from scene 3, with the LSTMs dropped in
    const NL = document.createElement('div'); NL.className = 'layer'; front.append(NL);
    const net = makeNet(svgIn(NL));
    const pc = put(NL, 'div', { x: 1800, y: 860, anchor: 'tr', html: `<span class="chip" style="font-size:20px"><span class="mono">RecurrentPPO</span>&ensp;SB3-Contrib</span>&emsp;<span class="chip lstm" style="font-size:20px"><b class="num pn" style="font-weight:600">${int(DATA.params.ppo)}</b>&nbsp;parameters</span>` });
    const pn = pc.querySelector('.pn');
    const where = put(NL, 'div', { x: 120, y: 860, html: `<span class="chip ink" style="font-size:20px">+ LSTM 128</span>&ensp;<span class="small">one layer · after the CNN features · actor and critic each get their own</span>` });

    // ---- 5b: the actor LSTM unrolled over real steps of one episode
    const CL = document.createElement('div'); CL.className = 'layer'; front.append(CL);
    const csvg = svgIn(CL);
    const chain = makeChain(csvg);
    const k8 = CH.steps.indexOf(8);
    const tx = CH.x0 + k8 * CH.dx + 3.5 * CH.c + 2;
    const doorN = note(CL, csvg, 1100, 238, 'the door is now behind it:<br>out of view', { w: 340, to: [tx, CH.yT + 60] });
    const leg = put(CL, 'div.small', { x: 120, y: 890, html: `above each cell: the 7×7 observation it received &ensp;·&ensp; below: the action it took` });

    // ---- 5c: held fixed vs changed
    const TL5 = document.createElement('div'); TL5.className = 'layer'; front.append(TL5);
    const FIX = [
      ['observation', '7×7×3 symbolic encoding'],
      ['CNN encoder', '3 conv layers → 128-D features'],
      ['reward', 'sparse, 1 − 0.9 · t / T'],
      ['PPO hyper-parameters', 'unchanged from the baseline config'],
      ['training budget', '1,000,000 environment steps'],
      ['seeds', '0 · 1 · 2'],
      ['final test', 'greedy actions · same 100 maps per size'],
    ];
    const fixK = put(TL5, 'div.kick', { x: 160, y: 270, html: '<b>Held fixed</b>' });
    const rows = FIX.map(([a, b], i) => put(TL5, 'div', { x: 160, y: 318 + i * 74, w: 860, html: `<div style="display:flex;align-items:center;gap:22px;border-top:1px solid ${COL.rule2};padding-top:16px"><span class="lk" style="display:inline-block">${lock(COL.ink2)}</span><span class="lbl" style="color:${COL.ink};width:300px">${a}</span><span class="small" style="font-size:21px">${b}</span></div>` }));
    const locks = rows.map((r) => [r.querySelector('.lk'), r.querySelector('.sh')]);
    const chK = put(TL5, 'div.kick', { x: 1140, y: 270, html: `<b style="color:${COL.lstmD}">Changed</b>` });
    const CHG = [
      [`<span class="num">${int(DATA.params.ppo)}</span> → <span class="num">${int(DATA.params.lstm)}</span>`, 'parameters (about 2.6×)'],
      ['sequence minibatches', 'RecurrentPPO trains on ordered chunks of each episode'],
    ];
    const chg = CHG.map(([a, b], i) => put(TL5, 'div.card', { x: 1140, y: 318 + i * 150, w: 660, html: `<div style="padding:20px 26px;border-left:6px solid ${COL.lstm};border-radius:inherit"><div style="font:600 30px/1.2 var(--serif);color:${COL.lstmD}">${a}</div><div class="small" style="margin-top:8px;font-size:21px">${b}</div></div>` }));
    const fwd = put(TL5, 'div.note', { x: 1160, y: 640, w: 560, html: '→ parameter count is controlled in Scene 7b<br>(a 431k-parameter MLP)' });
    const hb = put(TL5, 'div.small', { x: 1140, y: 790, html: `<span class="chip" style="font-size:19px">Project handbook, p. 3</span>&ensp;primary improvement option 2: “Memory”` });

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      // 5a
      const ins = T.L('5a', 0.25, 0.8);
      net.set(1, { ins, lstmA: 1, pulse: T.started('5a') && !T.done('5a') ? T.L('5a', 0.8, 1) : -1 });
      depth(NL, T.P('5a', 0.12, 0.4), T.P('5b', 0, 0.3), { k: 0.02 });
      io(pc, T.P('5a', 0.1, 0.35), 0, { dy: 6, blur: 0 });
      io(where, T.P('5a', 0.6, 0.9), 0, { dy: 6, blur: 0 });
      const pp = T.P('5a', 0.55, 0.95, ease.inOut);
      pn.textContent = int(lerp(DATA.params.ppo, DATA.params.lstm, pp));
      pn.parentElement.style.color = pp > 0 ? COL.lstmD : '';
      // 5b: the chain unfolds out of the actor LSTM
      depth(CL, T.P('5b', 0, 0.15), T.P('5c', 0, 0.3), { k: 0.02 });
      chain.set({ p: T.L('5b', 0.05, 0.75), from: LSTM_AT, reset: T.P('5b', 0.78, 1) });
      doorN(T.P('5b', 0.6, 0.95));
      io(leg, T.P('5b', 0.7, 1), 0, { dy: 6, blur: 0 });
      // 5c
      depth(TL5, T.P('5c', 0, 0.25), exit, { k: 0.02 });
      io(fixK, T.P('5c', 0.05, 0.3), 0, { dy: 6, blur: 0 });
      rows.forEach((r, i) => {
        io(r, T.P('5c', 0.05 + i * 0.05, 0.3 + i * 0.05), 0, { dy: 8, blur: 0 });
        const lp = T.P('5c', 0.2 + i * 0.07, 0.38 + i * 0.07, ease.inOut);
        locks[i][0].style.transform = `translate(0,${((1 - lp) * -14).toFixed(1)}px)`;
        locks[i][0].style.opacity = String(clamp(lp * 2));
        locks[i][1].style.transform = `translate(0,${((1 - T.P('5c', 0.34 + i * 0.07, 0.42 + i * 0.07)) * -5).toFixed(1)}px)`;
      });
      io(chK, T.P('5c', 0.5, 0.7), 0, { dy: 6, blur: 0 });
      chg.forEach((c, i) => io(c, T.P('5c', 0.55 + i * 0.1, 0.8 + i * 0.1)));
      io(fwd, T.P('5c', 0.82, 1), 0, { dy: 6 });
      io(hb, T.P('5c', 0.85, 1), 0, { dy: 6, blur: 0 });
    };
  },
};
