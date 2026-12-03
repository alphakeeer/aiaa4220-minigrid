// Print the beat timeline and sync mh.json's duration. Run after changing beat durations.
import { readFileSync, writeFileSync } from 'node:fs';
const { buildTimeline } = await import('../src/talk/timeline.js');
const { SCENES } = await import('../src/talk/scenes/index.js');
const tl = buildTimeline(SCENES);
const url = new URL('../mh.json', import.meta.url);
const mh = JSON.parse(readFileSync(url, 'utf8'));
mh.duration = +tl.duration.toFixed(3);
mh.width = 1920; mh.height = 1080; mh.fps = 30;
writeFileSync(url, JSON.stringify(mh, null, 2) + '\n');
const budget = SCENES.reduce((a, s) => a + (s.budget || 0), 0);
if (process.argv.includes('--list')) tl.beats.forEach((b) => console.log(`${b.id.padEnd(8)} ${SCENES[b.scene].id.padEnd(10)} start ${b.start.toFixed(2).padStart(7)}  stop ${b.end.toFixed(2).padStart(7)}`));
console.log(JSON.stringify({ scenes: SCENES.length, beats: tl.beats.length, duration: mh.duration, speakingBudget: budget, stops: tl.stops.map((s) => +s.t.toFixed(3)) }));
