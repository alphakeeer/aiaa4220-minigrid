// Shared building blocks for scenes.
import { s, I, zoomAt, ease, clamp, lerp, lerpView, compose, driftM, draw } from '../core.js';
import { put, io, hls, rise, fade, cascade, vis, FX } from '../fx.js';
import { COL } from '../styles.js';

export * from '../core.js';
export * from '../fx.js';
export { COL } from '../styles.js';
export { DATA } from '../data.js';
export { PRINT } from '../lang.js';
export { makeWorld, simulate, at, viewCells, keyGlyph, pin, DIRV, obsThumb } from '../world.js';

export const fmt1 = (v) => v.toFixed(1);
export const fmt2 = (v) => v.toFixed(2);
export const pct2 = (v) => v.toFixed(2) + '%';
export const int = (v) => Math.round(v).toLocaleString('en-US');

// ---- camera ---------------------------------------------------------------
// keys: [[beatId, a, b, [x, y], k], ...]; each glides the framing from the
// previous key to zoomAt([x, y], k) (k = 1 → back to the wide frame)
export function rig(T, keys) {
  let m = I;
  for (const [id, a, b, F, k] of keys) {
    const p = T.P(id, a, b, ease.inOut);
    if (p <= 0) break;
    m = lerpView(m, zoomAt(F, k), p);
  }
  return m;
}
export const withDrift = (T, m, w = 1) => compose(m, driftM(T.amb, w));

// full-frame group hand-off in depth: arrives from slightly in front, leaves backwards
export function depth(e, p, q = 0, { k = 0.04, blur = 6, origin = '960px 540px' } = {}) {
  const v = clamp(p * 1.25) * (1 - q);
  if (!vis(e, v)) return;
  e.style.opacity = String(v);
  e.style.transformOrigin = origin;
  const sc = (1 + k * (1 - p)) * (1 - k * q);
  e.style.transform = (e._base || '') + ` scale(${sc.toFixed(4)})`;
  const b = blur * Math.max(1 - p, q) * FX.blur;
  e.style.filter = b > 0.05 ? `blur(${b.toFixed(2)}px)` : '';
}

// focus pull for elements already animated this frame (call after io/rise)
export function dim(els, p, { o = 0.35, blur = 1.2 } = {}) {
  if (p <= 0.001) return;
  (Array.isArray(els) ? els : [els]).forEach((e) => {
    if (!e || e.style.visibility === 'hidden') return;
    const cur = e.style.opacity === '' ? 1 : +e.style.opacity;
    e.style.opacity = String(cur * lerp(1, o, p));
    e.style.filter = `${FX.blur ? `blur(${(blur * p).toFixed(2)}px) ` : ''}saturate(${(1 - 0.7 * p).toFixed(3)})`;
  });
}

// show an element from beat inId until beat outId (exits by stepping back)
export function win(el, T, inId, outId, a = 0.2, b = 0.7, o) {
  io(el, T.P(inId, a, b), outId ? T.P(outId, 0, 0.3) : 0, o);
}

// ---- headline slot: kicker + one assertion headline at a time ---------------
// entries: [[beatId, html, {opts}], ...]; html '' keeps the previous one
export function heads(parent, kicker, entries, { x = 120, y = 150, w = 1560 } = {}) {
  const k = kicker ? put(parent, 'div.kick', { x, y: y - 40, html: kicker }) : null;
  const list = [];
  entries.forEach(([id, html, o = {}]) => { if (html) list.push([id, put(parent, 'div.h' + (o.cls || ''), { x: o.x ?? x, y: o.y ?? y, w: o.w ?? w, html }), o]); });
  return (T, exit = 0) => {
    if (k) io(k, T.P(entries[0][0], 0.05, 0.5), exit, { dy: 8, blur: 0 });
    list.forEach(([id, el, o], i) => {
      const nx = list[i + 1];
      // Bound headline changes in seconds, including the 14-second replay beat.
      const dur = T.beat.id === id ? T.beat.dur : 1;
      const a = o.a ?? Math.min(0.12, 0.20 / dur);
      const b = o.b ?? Math.min(0.48, 0.85 / dur);
      const pin = T.L(id, a, b);
      const out = Math.max(nx ? T.P(nx[0], 0, Math.min(0.16, 0.24 / T.beat.dur)) : 0, exit);
      if (out > 0 && pin >= 1) io(el, 1, out);
      else { cascade(el, pin); if (out > 0) el.style.opacity = String(pin * (1 - out)); }
      hls(el, T.P(id, Math.min(0.95, b + 0.05), Math.min(1, b + 0.45)));
    });
  };
}

// figure caption: "Fig. n · text"
export function fig(parent, x, y, n, html, o = {}) {
  return put(parent, 'div.cap', { x, y, anchor: o.anchor, html: `<b>Fig. ${n}</b>&ensp;${html}`, style: o.style });
}

// margin note with a leader line to a point; returns set(p, exit)
export function note(parent, svg, x, y, html, { w, to, anchor } = {}) {
  const el = put(parent, 'div.note', { x, y, w, html, anchor });
  let line = null;
  if (to) {
    line = s('path', { d: `M${x - 16},${y + 16} Q${(x - 16 + to[0]) / 2},${to[1] - 10} ${to[0]},${to[1]}`, pathLength: 1, fill: 'none', stroke: COL.note, 'stroke-width': 2, 'stroke-linecap': 'round', opacity: 0.8 });
    svg.append(line);
    const dot = s('circle', { cx: to[0], cy: to[1], r: 4.5, fill: COL.note });
    svg.append(dot);
    line._dot = dot;
  }
  return (p, q = 0) => {
    if (line) {
      const lp = clamp(p / 0.5) * (1 - q);
      line.style.visibility = lp > 0.002 ? 'visible' : 'hidden';
      draw(line, lp);
      line._dot.style.opacity = String(clamp(p * 4) * (1 - q));
    }
    io(el, clamp((p - 0.25) / 0.75), q, { dy: 8, blur: 3 });
  };
}

export function svgIn(parent) {
  const el = s('svg', { width: 1920, height: 1080, viewBox: '0 0 1920 1080', style: 'position:absolute;left:0;top:0;overflow:visible' });
  parent.append(el);
  return el;
}

export function svgVis(e, a) { e.style.opacity = String(clamp(a)); e.style.visibility = a > 0.002 ? 'visible' : 'hidden'; }

// ---- dot field: "one dot = one test episode" --------------------------------
// Each dot has a position, radius and look: 'succ' (filled, colour), 'fail'
// (hollow grey ring), 'wiped' (hollow red ring), 'ghost' (faint ring).
export function dotField(svg, n) {
  const g = s('g');
  svg.append(g);
  const els = [];
  const cache = [];
  for (let i = 0; i < n; i++) { const c = s('circle', { r: 0 }); g.append(c); els.push(c); cache.push({}); }
  const set = (i, k, v) => { if (cache[i][k] !== v) { cache[i][k] = v; els[i].setAttribute(k, v); } };
  return {
    g, n,
    place(i, x, y, r, look, color = COL.ink, a = 1) {
      set(i, 'cx', x.toFixed(1)); set(i, 'cy', y.toFixed(1)); set(i, 'r', Math.max(0, r).toFixed(2));
      let fill = 'none', stroke = 'none', sw = 0;
      if (look === 'succ') { fill = color; }
      else if (look === 'fail') { stroke = COL.fail; sw = 1.8; fill = 'rgba(252,250,246,.6)'; }
      else if (look === 'wiped') { stroke = COL.note; sw = 2; fill = 'rgba(252,250,246,.6)'; }
      else if (look === 'ghost') { stroke = COL.rule; sw = 1.4; }
      else if (look === 'hollow') { stroke = color; sw = 2; fill = 'rgba(252,250,246,.6)'; }
      set(i, 'fill', fill); set(i, 'stroke', stroke); set(i, 'stroke-width', sw);
      set(i, 'opacity', a.toFixed(3));
    },
    hide(i) { set(i, 'r', '0'); },
  };
}

// layout of a 10×10 block: index j → [x, y] (row-major)
export const blockXY = (x0, y0, j, pitch = 22) => [x0 + (j % 10) * pitch + pitch / 2, y0 + Math.floor(j / 10) * pitch + pitch / 2];

// quadratic arc between two points with a sideways bow
export function arc(a, b, p, bow = 0.18) {
  const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const cx = mx - dy * bow, cy = my + dx * bow - Math.hypot(dx, dy) * 0.12;
  const u = 1 - p;
  return [u * u * a[0] + 2 * u * p * cx + p * p * b[0], u * u * a[1] + 2 * u * p * cy + p * p * b[1]];
}

// a stable pseudo-random order in 0..1 for item i
export const hash = (i) => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };

export { put, io, hls, rise, fade, cascade, vis, draw };

// a world in its own full-frame layer (so the whole figure can move as one)
import { makeWorld as _mw } from '../world.js';
export function worldBox(parent, mapKey, opts) {
  const el = document.createElement('div');
  el.className = 'layer';
  el.style.transformOrigin = '0 0';
  parent.append(el);
  const svg = svgIn(el);
  const world = _mw(svg, mapKey, opts);
  return { el, svg, world };
}
// place a full-frame layer: translate + scale about its own origin (0, 0)
export function place(el, tx, ty, k = 1) { el.style.transform = `translate(${tx.toFixed(1)}px,${ty.toFixed(1)}px) scale(${k.toFixed(4)})`; }
// move a figure whose box starts at (x0, y0) with size w0 so it lands at (x1, y1) with size w1
export function moveBox(el, p, [x0, y0, w0], [x1, y1, w1]) {
  const k = lerp(1, w1 / w0, p);
  place(el, lerp(x0, x1, p) - x0 * k, lerp(y0, y1, p) - y0 * k, k);
}
