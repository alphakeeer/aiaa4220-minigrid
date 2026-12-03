// Build a PPTX from the latest `export-pdf.mjs --final` page images: one
// full-slide picture per page, and the Chinese script of every beat up to that
// page in the speaker notes. Run from the project directory after the PDF:
//   node tools/export-pptx.mjs [exports/talk.pptx]
import { execFileSync } from 'node:child_process';
import { readdirSync, writeFileSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { buildTimeline } from '../src/talk/timeline.js';
import { SCENES } from '../src/talk/scenes/index.js';

const out = resolve(process.argv[2] || 'exports/talk.pptx');
const tl = buildTimeline();
const beats = tl.beats.filter((b, i, a) => !a[i + 1] || a[i + 1].scene !== b.scene || b.def.pdf);
const dirs = readdirSync('.tmp').filter((d) => d.startsWith('pdf-')).map((d) => resolve('.tmp', d)).sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs);
if (!dirs.length) throw new Error('run tools/export-pdf.mjs --final first');
const imgs = readdirSync(dirs[0]).filter((d) => /^b\d+$/.test(d)).sort((a, b) => +a.slice(1) - +b.slice(1))
  .flatMap((d) => readdirSync(resolve(dirs[0], d)).filter((f) => f.endsWith('.jpg')).sort().map((f) => resolve(dirs[0], d, f)));
if (imgs.length !== beats.length) throw new Error(`page images (${imgs.length}) do not match the final beats (${beats.length}); re-run export-pdf.mjs --final`);
let from = 0;
const pages = beats.map((b, k) => {
  const upto = b.index;
  const notes = tl.beats.slice(from, upto + 1).map((x) => `【${x.id}｜${SCENES[x.scene].title}】${x.def.note || ''}`).join('\n\n');
  from = upto + 1;
  return { img: imgs[k], id: b.id, notes };
});
const job = resolve(dirs[0], 'pptx.json');
writeFileSync(job, JSON.stringify({ out, pages }));
execFileSync('python3', ['-c', `
import json, sys
from pptx import Presentation
from pptx.util import Emu
j = json.load(open(sys.argv[1]))
p = Presentation()
p.slide_width, p.slide_height = Emu(12192000), Emu(6858000)
for pg in j['pages']:
    s = p.slides.add_slide(p.slide_layouts[6])
    s.shapes.add_picture(pg['img'], 0, 0, p.slide_width, p.slide_height)
    s.notes_slide.notes_text_frame.text = pg['notes']
p.save(j['out'])
print(json.dumps({'pptx': j['out'], 'slides': len(j['pages'])}))
`, job], { stdio: 'inherit' });
