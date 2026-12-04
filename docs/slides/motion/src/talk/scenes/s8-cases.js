// Scene 8 · successes and failures (Member 3).
import { put, io, fade, clamp, COL, DATA, simulate, at, svgIn, svgVis, s, heads, worldBox } from './kit.js';
import { doorwayCamera } from '../world.js';
import { episodeTimeline } from './s1-open.js';

const CELL = 40, MW = 8 * CELL, MY = 300;
const MX = [140, 560, 980, 1400];
const turns = (k) => DATA.traces[k].actions.slice(6).filter((a) => a === 0 || a === 1).length;
const CASES = [
  { key: 'lstm_s0', tag: 'lstm', name: 'PPO-LSTM', seed: 0, color: COL.lstm },
  { key: 'ppo_s1', tag: 'ppo', name: 'PPO', seed: 1, color: COL.ppo },
  { key: 'lstm_s2', tag: 'lstm', name: 'PPO-LSTM', seed: 2, color: COL.lstm },
  { key: 'lstm_s0_wiped', tag: 'lstm', name: 'PPO-LSTM', seed: 0, color: COL.lstm, wiped: true },
];

// Archived replay counts from the original AIAA4220 Project 3 Presentation, slide 8.
const LOOP_TYPES = [
  ['Left–right turns in place', 64, 59],
  ['Repeated interactions', 52, 3],
  ['Route cycles', 25, 5],
];
const [PPO_LOOPS, LSTM_LOOPS] = LOOP_TYPES.reduce(([ppo, lstm], [, base, recurrent]) => [ppo + base, lstm + recurrent], [0, 0]);
const FAILURE_ROWS = [
  ['Looping', PPO_LOOPS, LSTM_LOOPS],
  ...LOOP_TYPES,
  ['Repeated forward attempts while blocked', 9, 18],
];

export default {
  id: 'cases', chapter: 'a3', speaker: 'M3', budget: 75,
  src: '<b>Fig. 10</b> artifacts/videos/traces/*.json — first 8×8 final-test map (episode seed 2,000,000) · greedy actions',
  beats: [
    { id: '8a', dur: 6.0, note: '这里是第一张 8×8 测试地图。看这四次回放，它们都在第 3 步拿到钥匙，第 6 步开门。' },
    { id: '8b', dur: 14.0, pdf: true, note: '开门后，只有一个智能体穿过门，在第 18 步到达终点。另外三个，一个不停开关门，一个在原地左右转，另一个在门口来回转。这三个最后都超时了。' },
    {
      id: '8c', dur: 9.2, pdf: true,
      src: '<b>Table 1</b> AIAA4220 Project 3 Presentation.pptx, slide 8 and speaker notes',
      note: '我们根据智能体反复做的动作来划分失败模式。这里看两类，一类是陷入循环，另一类是前面被挡住后还不断尝试前进。用 PPO-LSTM 后，循环从 141 局降到 67 局，其中反复交互降得最多，比如一直开关门。受阻后反复尝试前进的情况则从 9 局增到 18 局。这些行为的成因还需要检验。下一步，我们会固定权重和测试地图，回放个别失败案例，看看智能体为什么卡住。',
    },
  ],
  redline: '按超时前最后 100 步分类。轨迹只说明哪些动作重复，成因仍待检验。',
  mount(ctx) {
    const { front } = ctx;
    const hd = heads(front, '08 · Successes and failures', [
      ['8a', 'Same map: all four take the <mark>key at step 3</mark> and open the <mark>door at step 6</mark>.'],
      ['8b', 'Only one agent goes <em>through</em> the door.'],
      ['8c', 'Failure Modes Analysis', { a: 0.015, b: 0.073 }],
    ]);

    // ---- 8a–8b: four replays on the same map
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
      const camera = doorwayCamera(B.svg, B.world);
      return { ...c, B, sim, lab, ev, fr, ok, camera };
    });
    const tsvg = svgIn(front);
    const tl = episodeTimeline(tsvg, 860, { x0: 330, w: 1260 });
    tl.mark('key', 3, 'key'); tl.mark('door', 6, 'door'); tl.mark('goal', 18, 'goal · seed 0');
    const stepL = put(front, 'div.mono', { x: 1590, y: 812, anchor: 'br', style: `font-size:22px;color:${COL.ink2}` });

    // ---- 8c: failure modes and the tests that could explain them
    const counts = put(front, 'div', { x: 120, y: 260, w: 1680, html: `
      <table aria-label="8×8 timeouts by failure mode" style="width:100%;border-collapse:collapse;line-height:1.2">
        <colgroup><col style="width:60%"><col style="width:20%"><col style="width:20%"></colgroup>
        <thead>
          <tr style="border-bottom:2px solid ${COL.ink}">
            <th scope="col" class="kick" style="text-align:left;padding:0 0 14px">Failure mode</th>
            <th scope="col" class="kick" style="text-align:right;padding:0 0 14px;color:${COL.ppoD}">PPO</th>
            <th scope="col" class="kick" style="text-align:right;padding:0 0 14px;color:${COL.lstmD}">PPO-LSTM</th>
          </tr>
        </thead>
        <tbody>
          ${FAILURE_ROWS.map(([mode, ppo, lstm], i) => {
            const subtype = i > 0 && i <= LOOP_TYPES.length;
            const numberStyle = subtype ? 'font-size:29px' : 'font-size:35px;font-weight:650';
            return `
              <tr style="border-bottom:1px solid ${COL.rule};${i === FAILURE_ROWS.length - 1 ? `border-top:2px solid ${COL.rule}` : ''}">
                <th scope="row" style="text-align:left;font-size:${subtype ? 27 : 32}px;font-weight:${subtype ? 450 : 650};color:${subtype ? COL.ink2 : COL.ink};padding:10px 0 10px ${subtype ? 44 : 0}px">${mode}</th>
                <td class="num" style="text-align:right;${numberStyle};color:${COL.ppoD}">${ppo}</td>
                <td class="num" style="text-align:right;${numberStyle};color:${COL.lstmD}">${lstm}</td>
              </tr>
            `;
          }).join('')}
        </tbody>
      </table>
    ` });
    const countRows = [...counts.querySelectorAll('tbody tr')];
    const tests = put(front, 'div', { x: 120, y: 665, w: 1680, html: `
      <div class="kick" style="padding-bottom:14px;border-bottom:2px solid ${COL.ink}">Limits and Next Tests</div>
      <dl class="lbl s" style="display:grid;grid-template-columns:250px 1fr;gap:24px 26px;margin:24px 0 0">
        <dt style="font-weight:650;color:${COL.ink}">Limits</dt>
        <dd style="margin:0">The traces show what repeats. The cause remains unresolved.</dd>
        <dt style="font-weight:650;color:${COL.ink}">Potential next test</dt>
        <dd style="margin:0">Hold policy weights and test maps fixed to investigate failure mechanisms through case studies.</dd>
      </dl>
    ` });

    return (T) => {
      const exit = T.P(ctx.next, 0, 0.3);
      hd(T, exit);
      // Hold on pickup and unlocking before the four traces diverge.
      const shared = 3 * T.L('8a', 0.15, 0.44) + 3 * T.L('8a', 0.54, 0.86);
      const successEnd = cases[0].sim.n - 1;
      const successStep = shared + (successEnd - 6) * T.L('8b', 0.04, 0.33);
      const focusIn = T.P('8b', 0, 0.05);
      const restore = T.P('8b', 0.91, 0.98);
      const out = T.P('8c', 0, 0.13);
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
        c.camera.set(zoom);
        c.B.world.set(at(c.sim, st));
        c.B.world.trail(0, c.sim, st);
        if (!c.ok) {
          const [hx, hy] = c.sim.trace.states.at(-1);
          c.B.world.heat([[hx, hy, clamp((st - 8) / 260)]], COL.ink2);
        }
        io(c.B.el, appear, out, { dy: 12, blur: 4, s0: 1 });
        const dim = 0.62 * focusIn * (1 - focus) * (1 - restore);
        c.camera.viewport.style.opacity = String(1 - dim);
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
      io(counts, T.P('8c', 0.07, 0.15), exit, { dy: 8, blur: 0 });
      const looping = T.P('8c', 0.12, 0.21);
      const blocked = T.P('8c', 0.20, 0.29);
      countRows.forEach((row, i) => fade(row, i <= LOOP_TYPES.length ? looping : blocked));
      io(tests, T.P('8c', 0.295, 0.38), exit, { dy: 8, blur: 0 });
    };
  },
};
