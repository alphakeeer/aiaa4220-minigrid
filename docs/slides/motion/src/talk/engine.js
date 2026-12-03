// Talk engine: builds the layer stack, mounts every scene once, and renders
// any time t as a pure function of t.
//
// z-order: paper · fibers · scene backs · scene fronts · HUD · scene "over" layers · grain
import { h, I, css, ease } from './core.js';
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
  layer('paperbg', 0);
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
    return { sc, els: [back, front, over], view, update, win, shown: false };
  });
  const hud = createHud(hudL, SCENES, TL);

  function render(t) {
    const T = frame(t);
    for (const S of scenes) {
      // demo export: only one scene is drawn (it starts on blank paper)
      const on = (!ONLY || S.sc.id === ONLY) && t >= S.win.start - 1e-6 && t <= S.win.winEnd + 1e-6;
      if (on !== S.shown) { S.els.forEach((c) => { c.style.display = on ? 'block' : 'none'; }); S.shown = on; }
      if (!on) continue;
      S.view.m = I;
      S.view.alpha = 1;
      S.update(T);
      // the outgoing scene fades while the next scene's first beat brings the new one in
      if (S.win.nextFirst && T.started(S.win.nextFirst) && S.sc.keepUnder !== true) S.view.alpha *= 1 - T.P(S.win.nextFirst, 0, 0.22, ease.inOut);
      const tr = css(S.view.m), op = String(Math.max(0, Math.min(1, S.view.alpha)));
      S.els.forEach((c) => { c.style.transform = tr; c.style.opacity = op; });
    }
    hud.update(T);
  }

  const ready = document.fonts && document.fonts.load
    ? Promise.all(FONT_LIST.map((f) => document.fonts.load(f, 'Memory 0123 ±×→'))).catch(() => {})
    : Promise.resolve();

  return { render, ready, dispose() { E.remove(); style.remove(); } };
}
// the live player was written against this name
export const createEssay = createTalk;
