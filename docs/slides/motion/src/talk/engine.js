// Talk engine: builds the layer stack, mounts every scene once, and renders
// any time t as a pure function of t (plus an ambient clock for idle drift).
//
// z-order: paper · fibers · scene backs · scene fronts · HUD · scene "over" layers · grain
import { h, I, css, compose, driftM, zoomAt, ease } from './core.js';
import { CSS, FONT_LIST } from './styles.js';
import { TL, frame } from './timeline.js';
import { SCENES } from './scenes/index.js';
import { createHud } from './hud.js';
import { FX } from './fx.js';

export { TL };

export function createTalk(root, { lite = false } = {}) {
  const ONLY = globalThis.TALK_ONLY || null;
  FX.blur = lite ? 0 : 1;
  const style = h('style', { text: CSS });
  const E = h('div.talk');
  E.setAttribute('lang', 'en');
  root.append(style, E);
  const layer = (cls, z) => { const d = h('div.layer' + (cls ? '.' + cls : '')); d.style.zIndex = z; E.append(d); return d; };
  const paperL = layer('paperbg', 0);
  layer('fibers', 1);
  const backs = layer('', 10);
  const fronts = layer('', 40);
  const hudL = layer('', 60);
  const overs = layer('', 75);
  layer('grain', 80);

  const scenes = SCENES.map((sc, i) => {
    const back = h('div.layer'), front = h('div.layer'), over = h('div.layer');
    backs.append(back); fronts.append(front); overs.append(over);
    [back, front, over].forEach((c) => { c.style.display = 'none'; });
    const view = { m: I, alpha: 1 };
    const win = TL.scenes[i];
    const ctx = { back, front, over, view, tl: TL, win, lite, next: win.nextFirst, prevLast: i > 0 ? TL.beats[TL.scenes[i - 1].last].id : null };
    const update = sc.mount(ctx) || (() => {});
    const first = TL.beats[win.first].id;
    // scene-to-scene dolly: the camera keeps moving forward through the cut
    // (the old scene grows past the lens while the new one approaches)
    const pushIn = i > 0 && sc.push !== false;
    const pushOut = sc.push !== false && win.nextFirst && SCENES[i + 1].push !== false;
    return { sc, els: [back, front, over], view, update, win, shown: false, first, pushIn, pushOut };
  });
  const hud = createHud(hudL, SCENES, TL);

  function render(t, amb = t) {
    const T = frame(t, amb);
    for (const S of scenes) {
      // demo export: only one scene is drawn (it starts on blank paper)
      const on = (!ONLY || S.sc.id === ONLY) && t >= S.win.start - 1e-6 && t <= S.win.winEnd + 1e-6;
      if (on !== S.shown) { S.els.forEach((c) => { c.style.display = on ? 'block' : 'none'; }); S.shown = on; }
      if (!on) continue;
      S.view.m = I;
      S.view.alpha = 1;
      S.update(T);
      // the outgoing scene fades while the next scene's first beat brings the new one in
      if (S.win.nextFirst && T.started(S.win.nextFirst) && S.sc.keepUnder !== true) S.view.alpha *= 1 - T.P(S.win.nextFirst, 0, 0.4, ease.inOut);
      if (S.pushOut && T.started(S.win.nextFirst)) S.view.m = compose(zoomAt([960, 540], 1 + 0.06 * T.P(S.win.nextFirst, 0, 0.5, ease.in)), S.view.m);
      else if (S.pushIn && !T.done(S.first)) S.view.m = compose(zoomAt([960, 540], 0.96 + 0.04 * T.P(S.first, 0, 0.6, ease.out)), S.view.m);
      if (S.sc.drift !== false) S.view.m = compose(driftM(T.amb), S.view.m);
      const tr = css(S.view.m), op = String(Math.max(0, Math.min(1, S.view.alpha)));
      S.els.forEach((c) => { c.style.transform = tr; c.style.opacity = op; });
    }
    const TAU = Math.PI * 2;
    paperL.style.setProperty('--lx', (50 + 9 * Math.sin((T.amb * TAU) / 37)).toFixed(2) + '%');
    paperL.style.setProperty('--ly', (45 + 7 * Math.sin((T.amb * TAU) / 31 + 2)).toFixed(2) + '%');
    hud.update(T);
  }

  const ready = document.fonts && document.fonts.load
    ? Promise.all(FONT_LIST.map((f) => document.fonts.load(f, 'Memory 0123 ±×→'))).catch(() => {})
    : Promise.resolve();

  return { render, ready, dispose() { E.remove(); style.remove(); } };
}
// the live player was written against this name
export const createEssay = createTalk;
