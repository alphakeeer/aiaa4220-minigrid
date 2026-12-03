// Export one PNG per beat stop with `mh preview`, then print them to a PDF with
// headless Chrome. Run from the project directory:
//   node tools/export-pdf.mjs [output.pdf] [--final] [--en]
// --final keeps the last beat of every scene plus beats marked `pdf: true`
// (the upload version: each page carries its own headline and source line).
// --en exports the English film. mh.json's entry is switched to the print
// entry (full source lines) and restored afterwards.
import { execFileSync } from 'node:child_process';
import { writeFileSync, readFileSync, existsSync, mkdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { buildTimeline } from '../src/talk/timeline.js';

const args = process.argv.slice(2);
const FINAL = args.includes('--final');
const EN = args.includes('--en');
const mhPath = new URL('../mh.json', import.meta.url);
const mhOrig = readFileSync(mhPath, 'utf8');
// the PDF uses the print entries: same film, but every page keeps the full
// source line (sample, model, caveats) instead of the short on-stage citation
{ const j = JSON.parse(mhOrig); j.entry = EN ? 'src/scene-en-print.js' : 'src/scene-print.js'; writeFileSync(mhPath, JSON.stringify(j, null, 2) + '\n'); }
process.on('exit', () => { writeFileSync(mhPath, mhOrig); });
const out = resolve(args.find((a) => !a.startsWith('--')) || (FINAL ? 'exports/talk-scenes.pdf' : 'exports/talk-beats.pdf'));
const tl = buildTimeline();
const beats = FINAL
  ? tl.beats.filter((b, i, a) => !a[i + 1] || a[i + 1].scene !== b.scene || b.def.pdf)
  : tl.beats.filter((b) => b.id !== 'o0');
const times = beats.map((b) => +b.end.toFixed(3));
const dir = resolve(`.tmp/pdf-${Date.now()}`);
mkdirSync(dir, { recursive: true });
const files = [];
for (let i = 0; i < times.length; i += 32) { // mh preview takes at most 32 times per call
  const sub = resolve(dir, `b${i}`);
  const res = JSON.parse(execFileSync('mh', ['preview', '--times', JSON.stringify(times.slice(i, i + 32)), '--output-dir', sub], { encoding: 'utf8', maxBuffer: 1 << 26 }).trim().split('\n').pop());
  res.frames.forEach((f) => {
    const png = resolve(sub, f.file), jpg = png.replace(/\.png$/, '.jpg');
    try { execFileSync('sips', ['-s', 'format', 'jpeg', '-s', 'formatOptions', '86', png, '--out', jpg], { stdio: 'ignore' }); files.push(jpg); } catch { files.push(png); }
  });
}
const pages = files.map((f) => `<div class="p"><img src="${f}"></div>`).join('');
const html = `<!doctype html><meta charset="utf-8"><style>@page{size:1920px 1080px;margin:0}html,body{margin:0}.p{width:1920px;height:1080px;page-break-after:always}.p img{width:1920px;height:1080px;display:block}</style>${pages}`;
const htmlPath = resolve(dir, 'pages.html');
writeFileSync(htmlPath, html);
const chrome = ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge'].find(existsSync);
if (!chrome) throw new Error('Chrome or Edge not found');
mkdirSync(resolve(out, '..'), { recursive: true });
execFileSync(chrome, ['--headless=new', '--disable-gpu', '--no-pdf-header-footer', `--print-to-pdf=${out}`, `file://${htmlPath}`], { stdio: 'ignore' });
console.log(JSON.stringify({ pdf: out, pages: files.length, beats: beats.map((b) => b.id), bytes: readFileSync(out).length }));
