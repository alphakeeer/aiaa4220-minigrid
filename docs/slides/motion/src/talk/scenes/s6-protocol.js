// Follow one paired run from training to the final test, then repeat across seeds.
import { put, fade, draw, lerp, ease, COL, DATA, svgIn, svgVis, s, heads, dotField, blockXY, fmt2, makeWorld, simulate, at } from './kit.js';

const curve = DATA.curves.ppo[0];
const endpoint = curve.at(-1);
const peak = curve.reduce((best, point) => point[1] > best[1] ? point : best);
const xStep = step => 190 + 1030 * step / endpoint[0];
const yRate = rate => 722 - 3.25 * rate;

export default {
  id: 'protocol', chapter: 'a2', speaker: 'M2', budget: 42,
  src: '<b>Fig. 6</b> docs/EXPERIMENT_PROTOCOL.md · memory_primary/baseline_seed*/{learning_curve,evaluation}.csv — development maps 1,000,000–1,000,099 · final maps 2,000,000–2,000,099 per size · sample SD over training seeds',
  beats: [
    { id: '6a', dur: 2.8, note: '改完模型，怎么比得公平？我们跟着种子 0 看：两个策略各训 100 万步，再用同一套评测代码，在同一批 6×6 和未见过的 8×8 地图上做贪心测试；种子 1 和 2 完全照搬这套配对。' },
    { id: '6b', dur: 3.2, pdf: true, note: '那拿哪个检查点去考呢？看基线种子 0 的开发曲线：55 万步时飙到过 98%，到 100 万步回落到 89%。为了避免“挑最高分”，我们事先定死只取 100 万步最后一次更新后的权重去跑最终测试。' },
    { id: '6c', dur: 3.2, pdf: true, note: '到了最终测试图，每个种子测 100 局收成一个成功率——基线三个种子分别是 98%、92% 和 82%。同一模型下 100 局共享权重不算独立样本，我们就用这三个数算均值和样本标准差，得到右边的 90.67% 加减 8.08。' },
  ],
  redline: '误差描述三次训练之间的差异。55 万步的 98% 来自开发图，种子 0 最终的 98% 来自测试图。',
  mount({ front, next }) {
    const title = heads(front, '06 · Evaluation protocol', [
      ['6a', 'Start with <mark>one training seed</mark>.'],
      ['6b', 'We took the <mark>last checkpoint</mark> to the test.'],
      ['6c', 'One hundred episodes give <mark>one success rate</mark>.'],
    ]);
    const layer = () => {
      const el = document.createElement('div');
      el.className = 'layer';
      front.append(el);
      return el;
    };
    const train = layer(), dev = layer(), test = layer();
    const labels = (parent, spec, opts) => {
      const el = put(parent, spec, opts);
      fade(el, 1);
      return el;
    };
    const path = (svg, d, color, width) => {
      const el = s('path', { d, fill: 'none', stroke: color, 'stroke-width': width, pathLength: 1, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
      svg.append(el);
      return el;
    };
    // A shared endpoint and a single test pool connect the two training runs.
    const lanes = svgIn(train);
    labels(train, 'div.kick', { x: 190, y: 290, text: 'Seed 0 · training on 6×6' });
    const finishX = xStep(endpoint[0]);
    const routes = ['PPO', 'PPO-LSTM'].map((name, i) => {
      const y = 455 + i * 175;
      const color = i ? COL.lstmD : COL.ppoD;
      labels(train, 'div.lbl', { x: 190, y: y - 66, style: { color }, text: name });
      const line = path(lanes, `M190,${y} H${finishX}`, color, 3);
      const marker = s('circle', { cy: y, r: 11, fill: color });
      lanes.append(marker);
      return { line, marker };
    });
    path(lanes, `M${finishX},412 V670`, COL.ink3, 2);
    labels(train, 'div.lbl', { x: finishX, y: 350, anchor: 'tc', text: '1M steps' });
    const route = path(lanes, `M${finishX},542 H1340`, COL.ink3, 3);
    const pool = document.createElement('div');
    pool.className = 'layer';
    train.append(pool);
    labels(pool, 'div.kick', { x: 1365, y: 320, text: 'Shared final test' });
    labels(pool, 'div.lbl', { x: 1365, y: 363, text: '100 maps per size' });
    const maps = svgIn(pool);
    const examples = ['ppo_s0_6', 'ppo_s1'];
    examples.forEach((key, i) => {
      const trace = DATA.traces[key], sim = simulate(trace);
      const x = 1365 + 220 * i;
      const world = makeWorld(maps, trace.map, { x, y: 443, cell: 160 / sim.map.size });
      world.set(at(sim, 0));
      labels(pool, 'div.lbl.s', { x, y: 629, text: i ? 'Unseen 8×8' : '6×6' });
    });
    labels(pool, 'div.small', { x: 1365, y: 695, text: 'Same evaluator · greedy actions' });
    labels(train, 'div.small', { x: 190, y: 795, text: 'The same pairing is used for training seeds 1 and 2.' });

    const chart = svgIn(dev);
    labels(dev, 'div.lbl', { x: 190, y: 255, text: 'PPO · seed 0 · 6×6 development success (%)' });
    [0, 50, 100].forEach(v => {
      path(chart, `M190,${yRate(v)} H${finishX}`, COL.rule, 1.5);
      labels(dev, 'div.small', { x: 170, y: yRate(v), anchor: 'cr', text: String(v) });
    });
    [0, 500000, endpoint[0]].forEach(step => labels(dev, 'div.small', { x: xStep(step), y: 746, anchor: 'tc', text: step ? step / 1000 + 'k' : '0' }));
    labels(dev, 'div.small', { x: 700, y: 805, anchor: 'tc', text: 'Training steps · evaluated every 50k on 100 development maps' });
    const line = path(chart, curve.map(([step,rate],i) => `${i ? 'L' : 'M'}${xStep(step)},${yRate(rate)}`).join(' '), COL.ppo, 5);
    const markers = [peak, endpoint].map(([step,rate], i) => {
      const x = xStep(step), y = yRate(rate);
      const dot = s('circle', { cx: x, cy: y, r: 9, stroke: COL.ppo, 'stroke-width': 3, fill: i ? COL.ppo : COL.paper });
      chart.append(dot);
      const tag = put(dev, 'div.lbl.s', { x, y: y - 24, anchor: i ? 'br' : 'bc', text: i ? `${rate}% at 1M` : `${rate}% at ${step / 1000}k` });
      return { dot, tag };
    });
    const toTest = path(chart, `M${finishX + 12},${yRate(endpoint[1])} H1350`, COL.ink3, 2);
    const chosen = put(dev, 'div', { x: 1380, y: yRate(endpoint[1]) - 32, w: 420, html: '<div class="kick">To final test</div><div class="lbl" style="margin-top:12px">Weights after the last update</div><div class="small" style="margin-top:12px">Checkpoint fixed in advance for both methods.</div>' });

    const blocks = svgIn(test);
    labels(test, 'div.lbl', { x: 190, y: 265, text: 'PPO · final 6×6 test · the same 100 maps for each seed' });
    const runs = [0,1,2].map(seed => {
      const x = 200 + seed * 330, y = 414, pitch = 18;
      labels(test, 'div.lbl.s', { x, y: 350, text: `Seed ${seed}` });
      const field = dotField(blocks, 100);
      const stages = DATA.episodes['ppo6_' + seed];
      for (let j = 0; j < stages.length; j++) {
        const [cx,cy] = blockXY(x,y,j,pitch);
        field.place(j,cx,cy,6.3,stages[j] === '2' ? 'succ' : 'fail',COL.ppo);
      }
      const rate = put(test, 'div.num', { x, y: 630, style: `font-size:55px;color:${COL.ppoD}`, text: DATA.perSeed['ppo6_' + seed].success + '%' });
      return { field, rate, x, y };
    });
    const [mean, sd] = DATA.summary.ppo.s6;
    const result = put(test, 'div', { x: 1230, y: 420, w: 550, html: `<div class="kick">Across 3 training seeds</div><div class="num" style="font-size:64px;margin-top:12px">${fmt2(mean)}%</div><div class="lbl">Mean final success</div><div class="lbl s" style="margin-top:22px">Sample SD &nbsp; ${fmt2(sd)} pp</div>` });
    labels(test, 'div.small', { x: 200, y: 788, text: 'Each dot is one episode. Filled dots reached the goal.' });

    return T => {
      const exit = T.P(next, 0, 0.22);
      title(T, exit);
      fade(train, T.P('6a', 0.05, 0.25) * (1 - T.P('6b', 0, 0.18)));
      const travel = T.P('6a', 0.22, 0.70, ease.inOut);
      routes.forEach(({line, marker}) => { draw(line, travel); marker.setAttribute('cx', lerp(190, finishX, travel)); });
      draw(route, T.P('6a', 0.68, 0.82));
      fade(pool, T.P('6a', 0.76, 0.94));
      fade(dev, T.P('6b', 0.12, 0.27) * (1 - T.P('6c', 0, 0.18)));
      draw(line, T.L('6b', 0.17, 0.68));
      markers.forEach(({dot,tag},i) => {
        const a = i ? T.P('6b', 0.67, 0.77) : T.P('6b', 0.49, 0.60);
        svgVis(dot,a); fade(tag,a);
      });
      draw(toTest,T.P('6b', 0.75, 0.85));
      fade(chosen,T.P('6b', 0.82, 0.95));
      fade(test,T.P('6c', 0.12, 0.28) * (1 - exit));
      runs.forEach(({field,rate,x,y},seed) => {
        const a = 0.13 + seed * 0.15;
        const reduce = T.P('6c', a + 0.14, a + 0.32);
        svgVis(field.g,T.P('6c', a, a + 0.12) * (1 - 0.36 * reduce));
        const scale = 1 - 0.24 * reduce;
        field.g.setAttribute('transform', `translate(${x * (1 - scale)},${(y + 180) * (1 - scale) + 16 * reduce}) scale(${scale})`);
        fade(rate,reduce);
      });
      fade(result,T.P('6c', 0.76, 0.96));
    };
  },
};
