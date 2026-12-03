// Heads-up layer: act rail (where we are), speaker chip, source line, scene
// counter, a thin progress line, and the name strap at speaker hand-offs.
import { clamp, ease, mix } from './core.js';
import { put, rise, fade } from './fx.js';
import { COL } from './styles.js';
import { CHAPTERS, CHAPTER_ORDER, member } from './team.js';
import { PRINT } from './lang.js';

export function createHud(layer, scenes, tl) {
  const rail = put(layer, 'div.hud-rail', {});
  rail.style.visibility = 'visible';
  const first = {}, last = {};
  tl.beats.forEach((b) => { const c = scenes[b.scene].chapter; if (!(c in first)) first[c] = b; last[c] = b; });
  const acts = CHAPTER_ORDER.filter((c) => first[c]).map((c) => {
    const ch = CHAPTERS[c];
    const el = document.createElement('div');
    el.className = 'rl';
    el.innerHTML = `<i>${ch.n}</i><span>${ch.s}</span><span class="pb"></span>`;
    rail.append(el);
    return { c, el, pb: el.querySelector('.pb'), fb: first[c], lb: last[c] };
  });

  const spk = put(layer, 'div.hud-spk', { html: '<span class="nm"></span><b></b>' });
  const src = put(layer, PRINT ? 'div.hud-src.full' : 'div.hud-src', {});
  const pg = put(layer, 'div.hud-pg', {});
  const bar = document.createElement('div');
  bar.className = 'hud-bar';
  layer.append(bar);
  const strap = put(layer, 'div.strap', { html: '<div class="no"></div><div class="bd"><div class="nm"></div><div class="rl2"></div></div>' });

  const timed = scenes.filter((s) => s.budget).length;
  const spkStart = {};
  tl.beats.forEach((b) => { const k = scenes[b.scene].speaker; if (k && !(k in spkStart)) spkStart[k] = b.id; });
  const srcOf = (b) => {
    const v = b.def.src !== undefined ? b.def.src : scenes[b.scene].src || '';
    return PRINT ? v : v.split(' — ')[0];
  };
  let lastSpk, lastSrc, lastStrap, lastPg;

  function update(T) {
    const b = T.beat;
    const sc = scenes[b.scene];
    const on = (x) => x && x.def.hud !== false && scenes[x.scene].hud !== false;
    const prev = tl.beats[b.index - 1];
    const a = on(b) ? (on(prev) ? 1 : T.P(b.id, 0.4, 1)) : on(prev) ? 1 - T.P(b.id, 0, 0.3) : 0;
    layer.style.opacity = String(a);
    layer.style.visibility = a > 0.002 ? 'visible' : 'hidden';

    acts.forEach((it) => {
      const enter = T.P(it.fb.id, 0.1, 0.6, ease.inOut);
      const nextB = tl.beats[it.lb.index + 1];
      const leave = nextB ? T.P(nextB.id, 0.1, 0.6, ease.inOut) : 0;
      const act = enter * (1 - leave);
      const past = leave > 0.5;
      it.el.style.background = `rgba(27,32,39,${(0.92 * act).toFixed(3)})`;
      it.el.style.color = mix(past ? COL.ink3 : COL.ink4, COL.paper, act);
      let frac = 0;
      if (b.index >= it.fb.index && b.index <= it.lb.index) frac = (b.index - it.fb.index + clamp((T.t - b.start) / b.dur)) / (it.lb.index - it.fb.index + 1);
      it.pb.style.transform = `scaleX(${frac.toFixed(4)})`;
      it.pb.style.opacity = String(act);
    });
    rail.style.opacity = sc.chapter === 'bk' ? '0' : '1';

    const m = sc.speaker && member(sc.speaker);
    if (sc.speaker !== lastSpk) {
      if (m) { spk.querySelector('.nm').textContent = m.name; spk.querySelector('b').textContent = m.no; }
      lastSpk = sc.speaker;
    }
    rise(spk, m ? T.P(spkStart[sc.speaker], 0.3, 0.9) : 0, { dy: -8, blur: 0 });

    const sv = srcOf(b);
    if (sv !== lastSrc) { src.innerHTML = sv; lastSrc = sv; }
    const changed = !prev || srcOf(prev) !== sv;
    fade(src, sv ? (changed ? T.P(b.id, 0.3, 0.8) : 1) : 0);

    const pgv = sc.budget ? `${String(sc._timedIndex).padStart(2, '0')} / ${String(timed).padStart(2, '0')}` : sc.chapter === 'bk' ? 'BACKUP' : '';
    if (pgv !== lastPg) { pg.textContent = pgv; lastPg = pgv; }
    fade(pg, pgv ? 1 : 0);

    bar.style.transform = `scaleX(${((b.index + clamp((T.t - b.start) / b.dur)) / tl.beats.length).toFixed(5)})`;

    // name strap: rises at the end of a hand-off beat and leaves on the next beat
    let sid = b.def.strap, sp = 0;
    if (sid) {
      const nx = tl.beats[b.index + 1];
      sp = T.P(b.id, 0.5, 0.95) * (nx ? 1 - T.P(nx.id, 0, 0.25) : 1);
    } else if (prev && prev.def.strap) { sid = prev.def.strap; sp = 1 - T.P(b.id, 0, 0.25); }
    if (sid && sid !== lastStrap) {
      const mm = member(sid);
      strap.querySelector('.no').textContent = mm.no;
      strap.querySelector('.nm').textContent = mm.name;
      strap.querySelector('.rl2').textContent = mm.part;
      lastStrap = sid;
    }
    rise(strap, PRINT ? 0 : sp, { dx: 24, dy: 0, blur: 0 });
  }
  return { update };
}
