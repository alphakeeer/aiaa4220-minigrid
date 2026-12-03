// The film as one timeline. Scenes are listed in order; each scene is a run
// of beats. Beat k animates during [start, start + dur] and then holds for
// HOLD seconds. A "stop" is the end of a beat's animation: the live player
// plays from one stop to the next on each click; the MP4 shows every hold.
import { SCENES } from './scenes/index.js';
import { prog, ease, clamp } from './core.js';

export const HOLD = 1.0;
export const W = 1920;
export const H = 1080;

export function buildTimeline(scenes = SCENES) {
  let t = 0;
  const beats = [];
  const byId = Object.create(null);
  const sc = [];
  scenes.forEach((scene, si) => {
    const first = beats.length;
    scene.beats.forEach((b, bi) => {
      if (byId[b.id]) throw new Error(`duplicate beat id ${b.id}`);
      const e = { id: b.id, scene: si, step: bi, start: t, dur: b.dur, end: t + b.dur, index: beats.length, def: b };
      beats.push(e);
      byId[b.id] = e;
      t += b.dur + HOLD;
    });
    sc.push({ index: si, id: scene.id, first, last: beats.length - 1, start: beats[first].start, end: t });
  });
  // a scene stays on screen until the next scene's first beat has finished
  // (that beat is the transition out of it), or until its `until` beat ends
  sc.forEach((x, i) => {
    const until = scenes[i].until;
    const next = sc[i + 1];
    x.winEnd = until ? byId[until].end : next ? beats[next.first].end : t + 1;
    x.nextFirst = next ? beats[next.first].id : null;
  });
  const stops = beats.map((b) => ({ slide: b.scene, step: b.step, t: b.end, id: b.id }));
  return { beats, byId, scenes: sc, stops, duration: t };
}

export const TL = buildTimeline(SCENES);

// Per-frame time context handed to every update function
export function frame(t, amb = t, tl = TL) {
  const B = tl.byId;
  const get = (id) => {
    const b = B[id];
    if (!b) throw new Error(`unknown beat "${id}"`);
    return b;
  };
  // current beat = last beat that has started
  let cur = tl.beats[0];
  for (let i = tl.beats.length - 1; i >= 0; i--) if (t >= tl.beats[i].start) { cur = tl.beats[i]; break; }
  return {
    t,
    amb,
    beat: cur,
    // eased progress of beat `id` inside fractions [a, b] of its animation
    P(id, a = 0, b = 1, fn = ease.out) {
      if (id == null) return 0;
      const x = get(id);
      return prog(t, x.start + a * x.dur, x.start + b * x.dur, fn);
    },
    // linear progress (for things that need their own easing per item)
    L(id, a = 0, b = 1) {
      if (id == null) return 0;
      const x = get(id);
      return prog(t, x.start + a * x.dur, x.start + b * x.dur, ease.linear);
    },
    // seconds since beat start, clamped to its animation window
    since(id) { const x = get(id); return clamp(t - x.start, 0, x.dur); },
    done(id) { return t >= get(id).end; },
    started(id) { return t >= get(id).start; },
  };
}
