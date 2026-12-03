// Shared math, easing, DOM/SVG builders and the 2D "view" matrix used for
// camera moves. Every frame is a pure function of time: seek, step back or
// export and you get the same picture.

export const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
export const lerp = (a, b, p) => a + (b - a) * p;
export const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };

export const ease = {
  linear: (p) => p,
  // motion tokens: entrances land softly (quartic out); camera moves use inOut
  out: (p) => 1 - (1 - p) ** 4,
  out3: (p) => 1 - (1 - p) ** 3,
  out5: (p) => 1 - (1 - p) ** 5,
  in: (p) => p ** 3,
  inOut: (p) => (p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2),
  inOut5: (p) => (p < 0.5 ? 16 * p ** 5 : 1 - (-2 * p + 2) ** 5 / 2),
  sine: (p) => -(Math.cos(Math.PI * p) - 1) / 2,
  expo: (p) => (p >= 1 ? 1 : 1 - 2 ** (-10 * p)),
  back: (p) => { const c = 1.5; return 1 + (c + 1) * (p - 1) ** 3 + c * (p - 1) ** 2; },
  // damped spring that settles exactly at 1
  spring: (p) => (p >= 1 ? 1 : 1 - Math.exp(-6.5 * p) * Math.cos(11 * p)),
};

export function prog(t, a, b, fn = ease.out) {
  if (b <= a) return t >= b ? 1 : 0;
  return fn(clamp((t - a) / (b - a)));
}

// staggered sub-progress: item i of n inside a 0..1 progress, `spread` = share of time used by the offsets
export function stag(p, i, n, spread = 0.5, fn = ease.out) {
  const d = n > 1 ? (i / (n - 1)) * spread : 0;
  return fn(clamp((p - d) / (1 - spread || 1)));
}

export function rng(seed) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/* ------------------------------------------------------------------ DOM */
const SVGNS = 'http://www.w3.org/2000/svg';

export function h(spec, attrs, children) {
  const [tag, ...cls] = spec.split('.');
  const el = document.createElement(tag || 'div');
  if (cls.length) el.className = cls.join(' ');
  applyAttrs(el, attrs);
  append(el, children);
  return el;
}

export function s(spec, attrs, children) {
  const [tag, ...cls] = spec.split('.');
  const el = document.createElementNS(SVGNS, tag);
  if (cls.length) el.setAttribute('class', cls.join(' '));
  applyAttrs(el, attrs, true);
  append(el, children);
  return el;
}

function applyAttrs(el, attrs, svg) {
  if (!attrs) return;
  for (const k in attrs) {
    const v = attrs[k];
    if (v == null) continue;
    if (k === 'html') el.innerHTML = v;
    else if (k === 'text') el.textContent = v;
    else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
    else if (svg || k.startsWith('data-') || k === 'style' || k === 'class') el.setAttribute(k, v);
    else el[k] = v;
  }
}

function append(el, children) {
  if (children == null) return;
  (Array.isArray(children) ? children : [children]).forEach((c) => {
    if (c == null || c === false) return;
    el.append(typeof c === 'string' ? document.createTextNode(c) : c);
  });
}

/* ------------------------------------------------------------------ colour */
export const C = {
  ink: '#17202B', ink2: '#333D4A', ink3: '#56606C', ink4: '#838A94', rule: '#D2C8B6',
  paper: '#F3EEE4', paper2: '#E9E2D4', card: '#FBF8F2', night: '#11161D',
  amber: '#C27A12', amberD: '#9A5F0C', amberS: '#F2DDB6',
  teal: '#2A7585', tealD: '#1D5966', tealS: '#D3E6E8',
  grey: '#9BA0A7', light: '#D9D3C8', red: '#B4412E', redS: '#F3D9D2', hi: '#F7E27A',
};

export function rgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [n >> 16, (n >> 8) & 255, n & 255];
}
export function mix(c1, c2, p) {
  const a = rgb(c1), b = rgb(c2);
  return `rgb(${Math.round(lerp(a[0], b[0], p))},${Math.round(lerp(a[1], b[1], p))},${Math.round(lerp(a[2], b[2], p))})`;
}

/* ------------------------------------------------------------------ view matrix
   A view is a uniform scale + translate: screen = a * p + (e, f). */
export const I = Object.freeze({ a: 1, e: 0, f: 0 });
export const zoomAt = (F, k) => ({ a: k, e: F[0] * (1 - k), f: F[1] * (1 - k) });
export const compose = (m1, m2) => ({ a: m1.a * m2.a, e: m1.a * m2.e + m1.e, f: m1.a * m2.f + m1.f });
export const apply = (m, x, y) => [m.a * x + m.e, m.a * y + m.f];
export const css = (m) => `matrix(${m.a},0,0,${m.a},${m.e},${m.f})`;
// idle drift: a slow, tiny camera float (≤ 0.8 % scale, ≤ 3 px) on the ambient
// clock, so a held frame breathes while the speaker talks. w fades it in/out.
export function driftM(amb, w = 1) {
  if (w <= 0.001) return I;
  const TAU = Math.PI * 2;
  const m = zoomAt([960, 540], 1 + w * 0.004 * (1 + Math.sin((amb * TAU) / 41)));
  return { a: m.a, e: m.e + w * 3 * Math.sin((amb * TAU) / 29), f: m.f + w * 2 * Math.sin((amb * TAU) / 23 + 1) };
}
// interpolate two views; scale moves geometrically, the screen point under the
// scale pivot moves linearly, so the move reads as a camera glide
export function lerpView(m1, m2, p) {
  if (p <= 0) return m1;
  if (p >= 1) return m2;
  const da = m2.a - m1.a;
  if (Math.abs(da) < 1e-4) return { a: lerp(m1.a, m2.a, p), e: lerp(m1.e, m2.e, p), f: lerp(m1.f, m2.f, p) };
  const a = m1.a * (m2.a / m1.a) ** p;
  // weight the translation by scale progress: a point that stays put in both
  // views (the zoom pivot) stays put throughout
  const w = (a - m1.a) / da;
  return { a, e: lerp(m1.e, m2.e, w), f: lerp(m1.f, m2.f, w) };
}

/* camera helpers for zoom transitions around a screen point F
   dive: p 0 -> 1 takes the outer view from identity to k (k > 1) around F and
   brings the inner view from 1/k to identity around the same point */
export const diveOuter = (F, k, p) => zoomAt(F, k ** p);
export const diveInner = (F, k, p) => zoomAt(F, k ** (p - 1));

/* ------------------------------------------------------------------ format */
export const fmt = {
  int: (v) => Math.round(v).toLocaleString('en-US'),
  fix: (v, d = 1) => v.toFixed(d),
  pct: (v, d = 1) => v.toFixed(d) + '%',
};

// SVG draw-on (needs pathLength="1")
export function draw(el, p) {
  el.style.strokeDasharray = '1 1';
  el.style.strokeDashoffset = String(1 - clamp(p));
}
