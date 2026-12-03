// The grid world, redrawn as a paper figure: hairline floor, ink walls, line-art
// key and door with a brass fill, a green goal and an ink arrow for the agent.
// The agent's path is drawn in the colour of the method that produced it.
//
// simulate(trace) replays the recorded actions to recover key and door state
// at every step; at(sim, s) interpolates a fractional step for smooth motion.
// viewCells() reproduces MiniGrid's 7×7 egocentric window and its visibility
// rule (Grid.process_vis), so the drawn window matches what the policy saw.
import { s as S, clamp, lerp, ease } from './core.js';
import { COL } from './styles.js';
import { DATA } from './data.js';

export const DIRV = [[1, 0], [0, 1], [-1, 0], [0, -1]];
const T_EMPTY = 1, T_WALL = 2, T_DOOR = 4, T_KEY = 5, T_GOAL = 8;

export function simulate(trace) {
  const map = DATA.maps[trace.map];
  const n = trace.states.length;
  const carry = new Array(n).fill(false), door = new Array(n).fill('locked'), keyOn = new Array(n).fill(true);
  let c = false, d = 'locked', k = true, firstKey = null, firstDoor = null;
  for (let i = 0; i < n; i++) {
    carry[i] = c; door[i] = d; keyOn[i] = k;
    if (i === n - 1) break;
    const [x, y, dir] = trace.states[i];
    const fx = x + DIRV[dir][0], fy = y + DIRV[dir][1];
    const a = trace.actions[i];
    if (a === 3 && k && map.key && fx === map.key[0] && fy === map.key[1] && !c) { c = true; k = false; if (firstKey == null) firstKey = i + 1; }
    if (a === 5 && map.door && fx === map.door[0] && fy === map.door[1]) {
      if (d === 'locked') { if (c) { d = 'open'; if (firstDoor == null) firstDoor = i + 1; } } else d = d === 'open' ? 'closed' : 'open';
    }
  }
  if (firstKey !== trace.key || firstDoor !== trace.door) console.warn('replay mismatch', trace.map, firstKey, trace.key, firstDoor, trace.door);
  const toggles = trace.actions.filter((a, i) => a === 5 && i >= (trace.door || 0)).length;
  return { trace, map, n, carry, door, keyOn, toggles };
}

// fractional step → interpolated agent pose and discrete world state
export function at(sim, s) {
  const last = sim.n - 1;
  s = clamp(s, 0, last);
  const k = Math.min(last, Math.floor(s)), u = s - k;
  const A = sim.trace.states[k], B = sim.trace.states[Math.min(last, k + 1)];
  const e = ease.inOut(u);
  let da = (B[2] - A[2]) * 90;
  if (da > 180) da -= 360;
  if (da < -180) da += 360;
  const j = u < 0.5 ? k : Math.min(last, k + 1);
  return { x: lerp(A[0], B[0], e), y: lerp(A[1], B[1], e), ang: A[2] * 90 + da * e, dir: (u < 0.5 ? A : B)[2], step: k, carry: sim.carry[j], door: sim.door[j], keyOn: sim.keyOn[j] };
}

// MiniGrid observation window: 7×7, agent at (3, 6) facing "up" in view space
export function viewCells(map, st) {
  const dir = st.dir, f = DIRV[dir], r = [-f[1], f[0]];
  const ax = Math.round(st.x), ay = Math.round(st.y);
  const N = 7, cells = [];
  const cellAt = (wx, wy) => {
    if (wx < 0 || wy < 0 || wx >= map.size || wy >= map.size) return [T_WALL, 5, 0];
    const g = map.grid[wx][wy];
    if (g[0] === T_KEY && !st.keyOn) return [T_EMPTY, 0, 0];
    if (g[0] === T_DOOR) return [T_DOOR, g[1], st.door === 'open' ? 0 : st.door === 'closed' ? 1 : 2];
    return g;
  };
  for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
    const wx = ax + f[0] * (6 - j) + r[0] * (i - 3), wy = ay + f[1] * (6 - j) + r[1] * (i - 3);
    cells.push({ i, j, wx, wy, code: cellAt(wx, wy), inGrid: wx >= 0 && wy >= 0 && wx < map.size && wy < map.size });
  }
  const C = (i, j) => cells[i * N + j];
  const see = (c) => !(c.code[0] === T_WALL || (c.code[0] === T_DOOR && c.code[2] !== 0));
  const mask = Array.from({ length: N }, () => new Array(N).fill(false));
  mask[3][6] = true;
  for (let j = N - 1; j >= 0; j--) {
    for (let i = 0; i < N - 1; i++) {
      if (!mask[i][j] || !see(C(i, j))) continue;
      mask[i + 1][j] = true;
      if (j > 0) { mask[i + 1][j - 1] = true; mask[i][j - 1] = true; }
    }
    for (let i = N - 1; i > 0; i--) {
      if (!mask[i][j] || !see(C(i, j))) continue;
      mask[i - 1][j] = true;
      if (j > 0) { mask[i - 1][j - 1] = true; mask[i][j - 1] = true; }
    }
  }
  cells.forEach((c) => { c.vis = mask[c.i][c.j]; if (!c.vis) c.code = [0, 0, 0]; });
  if (st.carry) C(3, 6).code = [T_KEY, 4, 0];
  else C(3, 6).code = [T_EMPTY, 0, 0];
  return cells;
}

/* ---------------------------------------------------------------- glyphs
   drawn in a unit cell (0..1), then scaled */
export function keyGlyph(g, c, { stroke = COL.ink, fill = COL.brass, w = 0.055 } = {}) {
  const sw = w * c;
  const k = S('g', { transform: `scale(${c})`, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' });
  k.append(
    S('circle', { cx: 0.33, cy: 0.5, r: 0.15, fill, stroke, 'stroke-width': sw / c }),
    S('circle', { cx: 0.33, cy: 0.5, r: 0.05, fill: COL.card, stroke, 'stroke-width': (sw / c) * 0.6 }),
    S('path', { d: 'M0.48 0.5 H0.8 M0.66 0.5 V0.62 M0.76 0.5 V0.6', fill: 'none', stroke, 'stroke-width': (sw / c) * 1.25 }),
  );
  g.append(k);
  return k;
}

// Keep the map frame fixed as it tightens around the door (opening and case replays).
export function doorwayCamera(parent, world) {
  const { x, y, W, cell, map, g } = world;
  const viewport = S('svg', { x, y, width: W, height: W, style: 'overflow:hidden' });
  parent.insertBefore(viewport, g);
  viewport.append(g);
  g.removeAttribute('transform');
  const crop = 3.5 * cell;
  const corner = map.door.map(v => clamp((v + 0.5) * cell - crop / 2, 0, W - crop));
  return { viewport, set(progress) {
    const span = lerp(W, crop, progress);
    viewport.setAttribute('viewBox', [corner[0] * progress, corner[1] * progress, span, span].join(' '));
  } };
}

export function makeWorld(parent, mapKey, { x = 0, y = 0, cell = 80, trails = [] } = {}) {
  const map = DATA.maps[mapKey];
  const n = map.size, W = n * cell;
  const g = S('g', { transform: `translate(${x},${y})` });
  parent.append(g);
  const defs = S('defs');
  const hid = `h${Math.random().toString(36).slice(2, 8)}`;
  defs.innerHTML = `<pattern id="${hid}" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="9" stroke="${COL.ink3}" stroke-width="1.6" opacity=".55"/></pattern>`;
  g.append(defs);
  // shadow + floor
  g.append(S('rect', { x: 0, y: 6, width: W, height: W, rx: 6, fill: 'rgba(60,45,20,.10)', filter: 'blur(10px)' }));
  g.append(S('rect', { x: 0, y: 0, width: W, height: W, fill: '#FBF9F4' }));
  const lines = S('g', { stroke: COL.rule2, 'stroke-width': 1 });
  for (let i = 1; i < n; i++) {
    lines.append(S('line', { x1: i * cell, y1: 0, x2: i * cell, y2: W }), S('line', { x1: 0, y1: i * cell, x2: W, y2: i * cell }));
  }
  g.append(lines);
  const heat = S('g');
  g.append(heat);
  // goal
  if (map.goal) {
    const [gx, gy] = map.goal;
    const gg = S('g', { transform: `translate(${gx * cell},${gy * cell})` });
    gg.append(S('rect', { x: 2, y: 2, width: cell - 4, height: cell - 4, rx: 3, fill: COL.goal }));
    gg.append(S('rect', { x: cell * 0.16, y: cell * 0.16, width: cell * 0.68, height: cell * 0.68, rx: 2, fill: 'none', stroke: 'rgba(255,255,255,.35)', 'stroke-width': Math.max(1, cell * 0.025) }));
    g.append(gg);
  }
  // walls
  const walls = S('g', { fill: COL.wall, 'shape-rendering': 'crispEdges' });
  map.walls.forEach(([wx, wy]) => walls.append(S('rect', { x: wx * cell - 0.5, y: wy * cell - 0.5, width: cell + 1, height: cell + 1 })));
  g.append(walls);
  // trails sit under objects and agent
  const trailG = S('g', { fill: 'none', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
  g.append(trailG);
  // door
  const doorG = S('g', { transform: `translate(${map.door[0] * cell},${map.door[1] * cell})` });
  const dClosed = S('g');
  dClosed.append(
    S('rect', { x: cell * 0.08, y: cell * 0.08, width: cell * 0.84, height: cell * 0.84, rx: 2, fill: COL.brass, stroke: COL.ink, 'stroke-width': Math.max(1.5, cell * 0.04) }),
    S('line', { x1: cell * 0.08, y1: cell * 0.5, x2: cell * 0.92, y2: cell * 0.5, stroke: COL.ink, 'stroke-width': Math.max(1, cell * 0.02), opacity: 0.35 }),
  );
  const keyhole = S('g', { fill: COL.ink });
  keyhole.append(S('circle', { cx: cell * 0.5, cy: cell * 0.44, r: cell * 0.065 }), S('path', { d: `M${cell * 0.46} ${cell * 0.46} L${cell * 0.44} ${cell * 0.66} L${cell * 0.56} ${cell * 0.66} L${cell * 0.54} ${cell * 0.46}Z` }));
  dClosed.append(keyhole);
  const dOpen = S('g');
  dOpen.append(
    S('rect', { x: cell * 0.08, y: cell * 0.08, width: cell * 0.84, height: cell * 0.84, rx: 2, fill: 'none', stroke: COL.ink, 'stroke-width': Math.max(1.2, cell * 0.025), 'stroke-dasharray': `${cell * 0.08} ${cell * 0.07}`, opacity: 0.6 }),
    S('rect', { x: cell * 0.08, y: cell * 0.08, width: cell * 0.14, height: cell * 0.84, fill: COL.brass, stroke: COL.ink, 'stroke-width': Math.max(1.2, cell * 0.03) }),
  );
  doorG.append(dClosed, dOpen);
  g.append(doorG);
  // key
  const keyG = S('g', { transform: `translate(${map.key[0] * cell},${map.key[1] * cell})` });
  keyGlyph(keyG, cell);
  g.append(keyG);
  // view overlay (veil outside the window, hatch on occluded cells, window outline)
  defs.innerHTML += `<clipPath id="${hid}c"><rect x="-3" y="-3" width="${W + 6}" height="${W + 6}"/></clipPath>`;
  const viewG = S('g', { style: 'visibility:hidden', 'clip-path': `url(#${hid}c)` });
  const veil = S('path', { fill: 'rgba(246,243,236,.66)', 'fill-rule': 'evenodd' });
  const occl = S('path', { fill: `url(#${hid})` });
  const winR = S('rect', { fill: 'none', stroke: COL.ink, 'stroke-width': 2.5, rx: 3, 'stroke-dasharray': '10 6' });
  viewG.append(veil, occl, winR);
  g.append(viewG);
  // pins (numbered markers) layer
  const pinG = S('g');
  g.append(pinG);
  // agent
  const agent = S('g');
  const tri = S('path', { d: `M${cell * 0.3} 0 L${-cell * 0.22} ${-cell * 0.24} L${-cell * 0.12} 0 L${-cell * 0.22} ${cell * 0.24} Z`, fill: COL.ink, stroke: COL.ink, 'stroke-width': 1.5, 'stroke-linejoin': 'round' });
  const carryDot = S('circle', { cx: -cell * 0.05, cy: 0, r: cell * 0.075, fill: COL.brass, stroke: COL.ink, 'stroke-width': Math.max(1, cell * 0.02) });
  agent.append(tri, carryDot);
  g.append(agent);
  const top = S('g');
  g.append(top);

  const cx = (v) => (v + 0.5) * cell;
  const trailEls = trails.map(({ color, width = 0.09, dash }) => {
    const p = S('path', { stroke: color, 'stroke-width': cell * width, opacity: 0.85 });
    if (dash) p.setAttribute('stroke-dasharray', dash.map((v) => v * cell).join(' '));
    trailG.append(p);
    return p;
  });

  let lastView = '';
  const api = {
    g, map, cell, W, x, y, top, pinG, defs, hid,
    // screen-space centre of a grid cell (in the parent's coordinates)
    pt(cxCell, cyCell) { return [x + cx(cxCell), y + cx(cyCell)]; },
    set(st, { wiggle = 0 } = {}) {
      agent.setAttribute('transform', `translate(${cx(st.x)},${cx(st.y)}) rotate(${st.ang + wiggle})`);
      carryDot.style.display = st.carry ? '' : 'none';
      keyG.style.display = st.keyOn ? '' : 'none';
      dClosed.style.display = st.door === 'open' ? 'none' : '';
      dOpen.style.display = st.door === 'open' ? '' : 'none';
      keyhole.style.display = st.door === 'locked' ? '' : 'none';
    },
    agentOpacity(a) { agent.style.opacity = String(a); },
    // path through the visited cell centres up to fractional step s
    trail(i, sim, s, { from = 0 } = {}) {
      const el = trailEls[i];
      if (!el) return;
      const pts = [];
      const k = Math.floor(clamp(s, 0, sim.n - 1));
      let prev = null;
      for (let j = from; j <= k; j++) {
        const [px, py] = sim.trace.states[j];
        if (!prev || prev[0] !== px || prev[1] !== py) pts.push([px, py]);
        prev = [px, py];
      }
      const st = at(sim, s);
      pts.push([st.x, st.y]);
      el.setAttribute('d', pts.length > 1 ? 'M' + pts.map(([a, b]) => `${cx(a).toFixed(1)},${cx(b).toFixed(1)}`).join(' L') : '');
    },
    trailOpacity(i, a) { if (trailEls[i]) trailEls[i].style.opacity = String(a); },
    // 7×7 view: a = overlay opacity
    view(st, a) {
      viewG.style.visibility = a > 0.002 ? 'visible' : 'hidden';
      viewG.style.opacity = String(a);
      if (a <= 0.002) return null;
      const key = `${Math.round(st.x)},${Math.round(st.y)},${st.dir},${st.door},${st.keyOn}`;
      const cells = viewCells(map, st);
      if (key !== lastView) {
        lastView = key;
        const xs = cells.map((c) => c.wx), ys = cells.map((c) => c.wy);
        const x0 = Math.min(...xs), y0 = Math.min(...ys);
        winR.setAttribute('x', x0 * cell); winR.setAttribute('y', y0 * cell);
        winR.setAttribute('width', 7 * cell); winR.setAttribute('height', 7 * cell);
        // veil: whole board minus the window
        const hx0 = Math.max(0, x0) * cell, hy0 = Math.max(0, y0) * cell, hx1 = Math.min(n, x0 + 7) * cell, hy1 = Math.min(n, y0 + 7) * cell;
        veil.setAttribute('d', `M0 0H${W}V${W}H0Z M${hx0} ${hy0}H${hx1}V${hy1}H${hx0}Z`);
        occl.setAttribute('d', cells.filter((c) => !c.vis && c.inGrid && !isWall(map, c.wx, c.wy)).map((c) => `M${c.wx * cell} ${c.wy * cell}h${cell}v${cell}h${-cell}Z`).join(''));
      }
      return cells;
    },
    // dwell heat: [[x, y, w 0..1], ...]
    heat(cells, color = COL.note) {
      heat.replaceChildren(...cells.filter((c) => c[2] > 0.01).map(([hx, hy, w]) => S('rect', { x: hx * cell + 1, y: hy * cell + 1, width: cell - 2, height: cell - 2, fill: color, opacity: (0.42 * w).toFixed(3) })));
    },
  };
  return api;
}
function isWall(map, x, y) { return map.walls.some((w) => w[0] === x && w[1] === y); }

// a numbered pin (circle with digit) above a cell
export function pin(world, cxCell, cyCell, label, { color = COL.ink, r = 20 } = {}) {
  const px = (cxCell + 0.86) * world.cell, py = (cyCell + 0.14) * world.cell;
  const gp = S('g', { style: 'visibility:hidden' });
  gp.append(S('circle', { cx: px, cy: py, r: r + 3, fill: COL.card }), S('circle', { cx: px, cy: py, r, fill: color }));
  const t = S('text', { x: px, y: py + r * 0.37, 'text-anchor': 'middle', fill: COL.paper, 'font-size': r * 1.05, 'font-weight': 600 });
  t.textContent = label;
  gp.append(t);
  world.pinG.append(gp);
  return gp;
}

// a 7×7 observation drawn as a small symbol grid (what the policy receives)
export function obsThumb(parent, cells, x, y, c = 18) {
  const g = S('g', { transform: `translate(${x},${y})` });
  const FILL = { 1: '#FBF9F4', 2: COL.wall, 4: COL.brass, 5: COL.brass, 8: COL.goal };
  cells.forEach((cl) => {
    const f = cl.vis ? FILL[cl.code[0]] || '#FBF9F4' : COL.paper2;
    g.append(S('rect', { x: cl.i * c, y: cl.j * c, width: c, height: c, fill: f, stroke: COL.rule, 'stroke-width': 0.8 }));
    if (cl.vis && cl.code[0] === 4 && cl.code[2] === 0) g.lastChild.setAttribute('fill', '#F4E7BC');
    if (!cl.vis) g.append(S('path', { d: `M${cl.i * c},${(cl.j + 1) * c} l${c},${-c}`, stroke: COL.ink4, 'stroke-width': 0.8, opacity: 0.6 }));
  });
  g.append(S('path', { d: `M${3.5 * c},${6.15 * c} l${c * 0.32},${c * 0.7} h${-c * 0.64}z`, fill: COL.ink }));
  g.append(S('rect', { x: 0, y: 0, width: 7 * c, height: 7 * c, fill: 'none', stroke: COL.ink2, 'stroke-width': 1.4 }));
  parent.append(g);
  return g;
}
