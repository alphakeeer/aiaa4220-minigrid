// Render the demo video (scene 8: four replays, the 6×6 success, the stage
// breakdown) as its own MP4. mh.json's entry is switched to the demo entry and
// restored afterwards. Run from the project directory:
//   node tools/render-demo.mjs [exports/demo.mp4]
import { execFileSync } from 'node:child_process';
import { writeFileSync, readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { buildTimeline, HOLD } from '../src/talk/timeline.js';

const out = resolve(process.argv[2] || 'exports/demo-scene8.mp4');
const mhPath = new URL('../mh.json', import.meta.url);
const mhOrig = readFileSync(mhPath, 'utf8');
{ const j = JSON.parse(mhOrig); j.entry = 'src/scene-demo.js'; writeFileSync(mhPath, JSON.stringify(j, null, 2) + '\n'); }
process.on('exit', () => { writeFileSync(mhPath, mhOrig); });
const tl = buildTimeline();
const sc = tl.scenes.find((s) => s.id === 'cases');
const start = tl.beats[sc.first].start, end = tl.beats[sc.last].end + HOLD;
console.error(`demo: ${start.toFixed(2)}–${end.toFixed(2)} s (${(end - start).toFixed(1)} s)`);
execFileSync('mh', ['render', out, '--json', JSON.stringify({ start, duration: +(end - start).toFixed(3), fps: 30, quality: 'high' })], { stdio: 'inherit' });
