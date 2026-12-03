// Layout + motion primitives for DOM/SVG elements. Each animator takes a
// progress p in 0..1 and writes styles only (no reads), so frames stay cheap
// and deterministic.
import { h, s, clamp, lerp, ease, draw } from './core.js';

// global switches (lite mode turns off blur for slow classroom machines)
export const FX = { blur: 1 };

const ANCH = {
  tl: '', tc: 'translate(-50%,0)', tr: 'translate(-100%,0)',
  cl: 'translate(0,-50%)', cc: 'translate(-50%,-50%)', cr: 'translate(-100%,-50%)',
  bl: 'translate(0,-100%)', bc: 'translate(-50%,-100%)', br: 'translate(-100%,-100%)',
};

// absolutely positioned element. opt: x, y, w, h, anchor, html, text, style, rot
export function put(parent, spec, opt = {}) {
  const e = h(spec, { html: opt.html, text: opt.text });
  const st = e.style;
  st.position = 'absolute';
  if (opt.w == null) st.whiteSpace = 'nowrap';
  if (opt.x != null) st.left = opt.x + 'px';
  if (opt.y != null) st.top = opt.y + 'px';
  if (opt.w != null) st.width = opt.w + 'px';
  if (opt.h != null) st.height = opt.h + 'px';
  if (opt.style) Object.assign(st, typeof opt.style === 'string' ? cssObj(opt.style) : opt.style);
  e._base = (ANCH[opt.anchor || 'tl'] || '') + (opt.rot ? ` rotate(${opt.rot}deg)` : '');
  if (e._base) st.transform = e._base;
  st.visibility = 'hidden';
  parent.append(e);
  return e;
}
function cssObj(str) {
  const o = {};
  str.split(';').forEach((d) => { const i = d.indexOf(':'); if (i > 0) o[d.slice(0, i).trim().replace(/-([a-z])/g, (m, c) => c.toUpperCase())] = d.slice(i + 1).trim(); });
  return o;
}

export function svgLayer(parent, w = 1920, hgt = 1080) {
  const el = s('svg', { width: w, height: hgt, viewBox: `0 0 ${w} ${hgt}`, style: 'position:absolute;left:0;top:0;overflow:visible' });
  parent.append(el);
  return el;
}

const tf = (e, extra) => { e.style.transform = (e._base || '') + (extra ? ' ' + extra : ''); };
export function vis(e, p) {
  const on = p > 0.002;
  e.style.visibility = on ? 'visible' : 'hidden';
  // opacity 0 too: children that set their own visibility stay hidden with the parent
  if (!on) e.style.opacity = '0';
  return on;
}

// fade + rise + de-blur
export function rise(e, p, { dy = 18, dx = 0, blur = 5, s0 = 0.985 } = {}) {
  if (!vis(e, p)) return;
  const k = 1 - p;
  e.style.opacity = String(clamp(p * 1.15));
  tf(e, (dx || dy ? `translate(${dx * k}px,${dy * k}px)` : '') + (s0 !== 1 ? ` scale(${lerp(s0, 1, p)})` : ''));
  e.style.filter = blur && FX.blur && k > 0.01 ? `blur(${blur * k * FX.blur}px)` : '';
  // panels (cards, case files) unfold top-down as they rise instead of only fading
  if (e._panel === undefined) e._panel = e.classList.contains('card') || e.classList.contains('file');
  if (e._panel) e.style.clipPath = p >= 1 ? '' : `inset(-40px -40px ${((1 - ease.inOut(clamp(p))) * 100).toFixed(2)}% -40px)`;
}
// headline reveal: a soft-edged mask sweeps left to right while the line
// settles upward (reads as the line being "written in", not faded in)
export function reveal(e, p, { dy = 14, feather = 28 } = {}) {
  if (!vis(e, p)) return;
  const a = p * (100 + feather) - feather;
  e.style.opacity = String(clamp(p * 2.2));
  tf(e, dy && p < 1 ? `translate(0,${(dy * (1 - p)).toFixed(2)}px)` : '');
  const m = p >= 1 ? '' : `linear-gradient(90deg,#000 ${a.toFixed(2)}%,transparent ${(a + feather).toFixed(2)}%)`;
  e.style.webkitMaskImage = m; e.style.maskImage = m;
  e.style.filter = '';
}
// kinetic headline: words (Chinese: characters) rise into place one after
// another, each from a little below and soft; highlights sweep afterwards.
// Text nodes are wrapped once; inline markup (<em>, <mark>, <br>) is kept.
const CJK = /[\u3000-\u303f\u3400-\u9fff\uff00-\uffef]/;
function splitWords(e) {
  const ws = [];
  const walk = (n) => {
    [...n.childNodes].forEach((c) => {
      if (c.nodeType === 3) {
        const frag = document.createDocumentFragment();
        // a word, or one CJK character with any punctuation that must stay with it
        const parts = c.textContent.match(/[\u3400-\u9fff][\u3000-\u303f\uff00-\uffef“”‘’]*|[“‘（(《][\u3400-\u9fff]|\s+|[^\s\u3400-\u9fff]+/g) || [];
        parts.forEach((w) => {
          if (/^\s+$/.test(w)) { frag.append(w); return; }
          const sp = document.createElement('span');
          sp.textContent = w;
          sp.style.display = 'inline-block';
          frag.append(sp);
          ws.push(sp);
        });
        c.replaceWith(frag);
      } else if (c.nodeType === 1 && c.tagName !== 'BR') walk(c);
    });
  };
  walk(e);
  return ws;
}
export function cascade(e, p, { dy = 0.5, blur = 6, spread = 0.55 } = {}) {
  if (!e._ws) { e._ws = splitWords(e); e._wp = -1; }
  if (!vis(e, p)) { e._wp = -1; return; }
  e.style.opacity = '1';
  e.style.webkitMaskImage = e.style.maskImage = '';
  e.style.filter = '';
  tf(e, '');
  if (p === e._wp) return;
  e._wp = p;
  const n = e._ws.length, st = n > 1 ? spread / (n - 1) : 0, d = 1 - spread;
  e._ws.forEach((w, i) => {
    const u = clamp((p - i * st) / d);
    if (u >= 1) { w.style.opacity = ''; w.style.transform = ''; w.style.filter = ''; return; }
    const k = 1 - ease.out(u);
    w.style.opacity = String(clamp(u * 1.8));
    w.style.transform = `translate(0,${(dy * k).toFixed(3)}em)`;
    w.style.filter = FX.blur && k > 0.02 ? `blur(${(blur * k * FX.blur).toFixed(2)}px)` : '';
  });
}
// focus pull: push an element (usually a full-frame sub-layer) into the
// background so the beat's subject reads first. p = 0 sharp, 1 receded.
export function recede(e, p, { o = 0.32, blur = 1.6, s = 0.985 } = {}) {
  if (p <= 0.001) { if (e._rc) { e.style.opacity = ''; e.style.filter = ''; e.style.transform = e._base || ''; e._rc = false; } return; }
  e._rc = true;
  e.style.opacity = String(lerp(1, o, p));
  e.style.filter = `${FX.blur ? `blur(${(blur * p).toFixed(2)}px) ` : ''}saturate(${(1 - 0.55 * p).toFixed(3)})`;
  if (!e.style.transformOrigin) e.style.transformOrigin = '960px 540px';
  tf(e, `scale(${lerp(1, s, p).toFixed(4)})`);
}
export function fade(e, p) {
  if (!vis(e, p)) return;
  e.style.opacity = String(p);
}
// in/out window: rise in with p, fade out with q (q = exit progress)
export function io(e, p, q = 0, opt) {
  const v = p * (1 - q);
  // exit: the element steps back (slightly smaller and soft) rather than sliding away
  if (q > 0 && p >= 1) {
    if (!vis(e, v)) return;
    e.style.opacity = String(v);
    tf(e, `translate(0,${(-6 * q).toFixed(2)}px) scale(${(1 - 0.025 * q).toFixed(4)})`);
    e.style.filter = FX.blur && q > 0.01 ? `blur(${(3.5 * q * FX.blur).toFixed(2)}px)` : '';
    return;
  }
  rise(e, p, opt);
  if (q > 0) e.style.opacity = String(v);
}
export function pop(e, p, { s0 = 0.4 } = {}) {
  if (!vis(e, p)) return;
  e.style.opacity = String(clamp(p * 3));
  tf(e, `scale(${lerp(s0, 1, ease.back(p))})`);
}
// left-to-right reveal (handwriting, lines of text)
export function wipe(e, p, dir = 'r') {
  if (!vis(e, p)) return;
  e.style.opacity = '1';
  const r = (1 - p) * 100;
  e.style.clipPath = p >= 1 ? '' : dir === 'r' ? `inset(-20% ${r}% -20% -2%)` : dir === 'd' ? `inset(-2% -20% ${r}% -20%)` : `inset(-20% -2% -20% ${r}%)`;
}
// typewriter: e._full holds the final text
export function type(e, p, caret = true) {
  if (e._full == null) e._full = e.textContent;
  if (!vis(e, p)) return;
  e.style.opacity = '1';
  const n = Math.round(e._full.length * clamp(p));
  e.textContent = e._full.slice(0, n) + (caret && p > 0 && p < 1 ? '▍' : '');
}
// typewriter that keeps inline markup (underlines, bold): characters are
// wrapped in spans once, then revealed in order
export function typeRich(e, p) {
  if (!e._chars) {
    const chars = [];
    const walk = (n) => {
      [...n.childNodes].forEach((c) => {
        if (c.nodeType === 3) {
          const frag = document.createDocumentFragment();
          for (const ch of c.textContent) { const sp = document.createElement('span'); sp.textContent = ch; frag.append(sp); chars.push(sp); }
          c.replaceWith(frag);
        } else walk(c);
      });
    };
    walk(e);
    e._chars = chars; e._n = -1;
  }
  if (!vis(e, p)) return;
  e.style.opacity = '1';
  const n = Math.round(e._chars.length * clamp(p));
  if (n === e._n) return;
  e._n = n;
  e._chars.forEach((sp, i) => { sp.style.visibility = i < n ? 'visible' : 'hidden'; });
}
export function count(e, p, v0, v1, f = (v) => Math.round(v).toLocaleString('en-US')) {
  e.textContent = f(lerp(v0, v1, p));
}
// highlighter sweep on an element's <em>/<mark>/.tq children (or itself)
export function hl(e, p) { e.style.setProperty('--hl', (clamp(p) * 100).toFixed(1) + '%'); }
export function hls(e, p, n) {
  const kids = e.querySelectorAll('em,mark,.tq,.hl');
  kids.forEach((k, i) => hl(k, clamp((p - (i / Math.max(1, n || kids.length)) * 0.6) / 0.4)));
}
// rubber stamp: slams down with a little overshoot
export function stamp(e, p, rot = -7) {
  if (!vis(e, p)) return;
  const q = ease.spring(clamp(p));
  e.style.opacity = String(clamp(p * 4));
  tf(e, `rotate(${rot}deg) scale(${lerp(1.9, 1, q)})`);
}
// strike-through drawn over text (needs a child .strk line)
export function strike(e, p) { e.style.setProperty('--st', (clamp(p) * 100).toFixed(1) + '%'); }

export { draw };

// SVG helpers
export const line = (svg, x1, y1, x2, y2, attrs = {}) => { const l = s('line', { x1, y1, x2, y2, ...attrs }); svg.append(l); return l; };
export const path = (svg, d, attrs = {}) => { const p = s('path', { d, pathLength: 1, fill: 'none', ...attrs }); svg.append(p); return p; };
export const circ = (svg, cx, cy, r, attrs = {}) => { const c = s('circle', { cx, cy, r, ...attrs }); svg.append(c); return c; };
export const rect = (svg, x, y, w, hh, attrs = {}) => { const r = s('rect', { x, y, width: w, height: hh, ...attrs }); svg.append(r); return r; };
export const text = (svg, x, y, str, attrs = {}) => { const t = s('text', { x, y, ...attrs }); t.textContent = str; svg.append(t); return t; };
export function svis(e, p) { e.style.opacity = String(clamp(p)); e.style.visibility = p > 0.002 ? 'visible' : 'hidden'; }

// hand-drawn arrow (quadratic curve + head); returns {g, set(p)}
export function arrow(svg, x1, y1, x2, y2, { bend = 0.25, color = '#B4412E', width = 3 } = {}) {
  const mx = (x1 + x2) / 2, my = (y1 + y2) / 2;
  const dx = x2 - x1, dy = y2 - y1;
  const cx = mx - dy * bend, cy = my + dx * bend;
  const g = s('g', { style: 'visibility:hidden' });
  const body = s('path', { d: `M${x1},${y1} Q${cx},${cy} ${x2},${y2}`, pathLength: 1, fill: 'none', stroke: color, 'stroke-width': width, 'stroke-linecap': 'round' });
  const ang = Math.atan2(y2 - cy, x2 - cx);
  const L = 16;
  const hx1 = x2 - L * Math.cos(ang - 0.45), hy1 = y2 - L * Math.sin(ang - 0.45);
  const hx2 = x2 - L * Math.cos(ang + 0.45), hy2 = y2 - L * Math.sin(ang + 0.45);
  const head = s('path', { d: `M${hx1},${hy1} L${x2},${y2} L${hx2},${hy2}`, pathLength: 1, fill: 'none', stroke: color, 'stroke-width': width, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
  g.append(body, head);
  svg.append(g);
  return {
    g,
    set(p) {
      g.style.visibility = p > 0.002 ? 'visible' : 'hidden';
      draw(body, clamp(p / 0.8));
      draw(head, clamp((p - 0.8) / 0.2));
    },
  };
}
