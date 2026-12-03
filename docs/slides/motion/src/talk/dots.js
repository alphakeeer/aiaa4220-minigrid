// "One dot = one test episode". A dot board is a set of 10×10 blocks (one per
// method × size × seed). Scenes 4, 7a, 7b and 8 build boards at the same
// coordinates, so the same episode is the same dot throughout the talk.
import { clamp, lerp, ease } from './core.js';
import { COL } from './styles.js';
import { DATA } from './data.js';
import { dotField, blockXY, arc, hash } from './scenes/kit.js';

export const PITCH = 21, BW = 10 * PITCH, GAP = 34;
// board layout: rows = sizes, columns = seeds; PPO on the left half, LSTM on the right
export const ROWY = { 6: 330, 8: 660 };
export const COLX = { ppo: 300, lstm: 300 + 3 * BW + 2 * GAP + 120 };
export const blockX = (m, seed) => COLX[m] + seed * (BW + GAP);

export const stages = (m, size, seed) => DATA.episodes[`${m}${size}_${seed}`];
export const successes = (m, size, seed) => DATA.perSeed[`${m}${size}_${seed}`].success;

// a board of blocks; keys: [[method, size, seed], ...]
export function makeBoard(svg, keys) {
  const field = dotField(svg, keys.length * 100);
  const blocks = keys.map(([m, size, seed], b) => ({ m, size, seed, b, x: blockX(m, seed), y: ROWY[size], st: stages(m, size, seed) }));
  return {
    field, blocks,
    // fly-in from a source point; p = progress for this block (0..1), then landed look
    // opts.look(i, stage, blk) → look string; opts.alpha(blk) → opacity
    draw({ p = () => 1, src = null, look, color, alpha = () => 1, pos } = {}) {
      blocks.forEach((blk) => {
        const pb = p(blk);
        const sp = src ? src(blk) : null;
        const a = alpha(blk);
        for (let j = 0; j < 100; j++) {
          const i = blk.b * 100 + j;
          const stg = +blk.st[j];
          const [tx, ty] = pos ? pos(blk, j, stg) : blockXY(blk.x, blk.y, j, PITCH);
          const order = hash(i) * 0.55 + (j / 100) * 0.45;
          const u = clamp((pb - order * 0.6) / 0.4);
          if (u <= 0) { field.hide(i); continue; }
          const e = ease.out(u);
          const [x, y] = sp && u < 1 ? arc(sp, [tx, ty], e, 0.12) : [tx, ty];
          const lk = u < 0.85 ? 'ghost' : look ? look(i, stg, blk) : stg === 2 ? 'succ' : 'fail';
          const col = color ? color(blk) : blk.m === 'ppo' ? COL.ppo : COL.lstm;
          field.place(i, x, y, lerp(3, PITCH * 0.36, e), lk, col, a);
        }
      });
    },
  };
}
