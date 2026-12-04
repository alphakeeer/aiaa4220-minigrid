// Bundle the live motion player (HTML + CSS + all JS modules + embedded TTF fonts)
// into a single self-contained offline HTML file that opens directly via file://.
// Usage (from docs/slides/motion):
//   node tools/bundle-single.mjs [output.html]
import { readFileSync, writeFileSync, mkdirSync, readdirSync } from 'node:fs';
import { dirname, relative, resolve, extname } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const ENTRY = resolve(ROOT, 'player/player.js');
const OUT = resolve(ROOT, process.argv[2] || 'exports/talk-standalone.html');

// 1. Collect all 28+ reachable local ES modules in dependency order
const modules = [];
const visited = new Set();
const relId = (abs) => relative(ROOT, abs).replace(/\\/g, '/');

function collect(abs) {
  if (visited.has(abs)) return;
  visited.add(abs);
  // Normalize Windows checkouts before the line-based export transformation.
  const src = readFileSync(abs, 'utf8').replace(/\r\n?/g, '\n');
  for (const m of src.matchAll(/\bfrom\s+['"]([^'"]+)['"]/g)) {
    collect(resolve(dirname(abs), m[1]));
  }
  modules.push({ id: relId(abs), abs, src });
}
collect(ENTRY);

// 2. Helper: extract top-level variable names from `const/let/var a = ..., b = ...`
function extractVarNames(declList) {
  const names = [];
  let depthParen = 0, depthBrace = 0, depthBracket = 0;
  let inStr = null, esc = false;
  let part = '';
  const flush = () => {
    const m = part.trim().match(/^([A-Za-z_$][\w$]*)/);
    if (m) names.push(m[1]);
    part = '';
  };
  for (let i = 0; i < declList.length; i++) {
    const ch = declList[i];
    if (inStr) {
      part += ch;
      if (esc) { esc = false; continue; }
      if (ch === '\\') { esc = true; continue; }
      if (ch === inStr) inStr = null;
      continue;
    }
    if (ch === "'" || ch === '"' || ch === '`') { inStr = ch; part += ch; continue; }
    if (ch === '(') depthParen++;
    else if (ch === ')') depthParen--;
    else if (ch === '{') depthBrace++;
    else if (ch === '}') depthBrace--;
    else if (ch === '[') depthBracket++;
    else if (ch === ']') depthBracket--;
    if (ch === ',' && depthParen === 0 && depthBrace === 0 && depthBracket === 0) {
      flush();
    } else if (ch === ';' && depthParen === 0 && depthBrace === 0 && depthBracket === 0) {
      flush();
      break;
    } else {
      part += ch;
    }
  }
  if (part.trim()) flush();
  return names;
}

// 3. Transform a single local ES module into a CommonJS-like factory body
function transformModule({ id, abs, src }) {
  const dir = dirname(abs);
  const res = (spec) => relId(resolve(dir, spec));
  const exported = [];
  let code = src;

  // Replace font URL resolver in styles.js with embedded base64 data URI lookup
  if (id === 'src/talk/styles.js') {
    code = code.replace(
      /const font = \(f\) => new URL\([^)]+\)\.href;/,
      'const font = (f) => __FONTS[f];',
    );
  }

  // `export * from '...'`
  code = code.replace(/^export\s+\*\s+from\s+['"]([^'"]+)['"];?/gm, (_, spec) =>
    `Object.assign(__exports, __req(${JSON.stringify(res(spec))}));`,
  );

  // `export { a, b as c } from '...'`
  code = code.replace(/^export\s+\{([^}]+)\}\s+from\s+['"]([^'"]+)['"];?/gm, (_, names, spec) => {
    const modVar = `__re_${Math.random().toString(36).slice(2, 8)}`;
    const copies = names.split(',').map((s) => s.trim()).filter(Boolean).map((item) => {
      const m = item.match(/^(\w+)\s+as\s+(\w+)$/);
      return m ? `__exports.${m[2]} = ${modVar}.${m[1]};` : `__exports.${item} = ${modVar}.${item};`;
    });
    return `const ${modVar} = __req(${JSON.stringify(res(spec))}); ${copies.join(' ')}`;
  });

  // `import { ... } from '...'` (supports multi-line)
  code = code.replace(/^import\s+\{([^}]+)\}\s+from\s+['"]([^'"]+)['"];?/gm, (_, names, spec) => {
    const mapped = names.split(',').map((s) => s.trim()).filter(Boolean).map((item) => {
      const m = item.match(/^(\w+)\s+as\s+(\w+)$/);
      return m ? `${m[1]}: ${m[2]}` : item;
    }).join(', ');
    return `const { ${mapped} } = __req(${JSON.stringify(res(spec))});`;
  });

  // `import def from '...'`
  code = code.replace(/^import\s+([A-Za-z_$][\w$]*)\s+from\s+['"]([^'"]+)['"];?/gm, (_, name, spec) =>
    `const ${name} = __req(${JSON.stringify(res(spec))}).default;`,
  );

  // `export { a, b as c };` (local re-export)
  code = code.replace(/^export\s+\{([^}]+)\};?/gm, (_, names) =>
    names.split(',').map((s) => s.trim()).filter(Boolean).map((item) => {
      const m = item.match(/^(\w+)\s+as\s+(\w+)$/);
      return m ? `__exports.${m[2]} = ${m[1]};` : `__exports.${item} = ${item};`;
    }).join(' '),
  );

  // `export default ...`
  code = code.replace(/^export\s+default\s+/gm, '__exports.default = ');

  // `export function foo(`
  code = code.replace(/^export\s+function\s+([A-Za-z_$][\w$]*)/gm, (_, name) => {
    exported.push(name);
    return `function ${name}`;
  });

  // `export const/let/var ...`
  const lines = code.split('\n');
  for (let i = 0; i < lines.length; i++) {
    const m = lines[i].match(/^export\s+(const|let|var)\s+(.*)$/);
    if (m) {
      // Gather full statement if it spans multiple lines (e.g. `export const B1 = mk(...,`)
      const names = extractVarNames(m[2]);
      for (const n of names) exported.push(n);
      lines[i] = `${m[1]} ${m[2]}`;
    }
  }
  code = lines.join('\n');

  if (exported.length) {
    const unique = [...new Set(exported)];
    code += `\n${unique.map((n) => `__exports.${n} = ${n};`).join(' ')}\n`;
  }
  return code;
}

// 4. Inline all fonts from assets/fonts/ as base64 data URIs
const fontDir = resolve(ROOT, 'assets/fonts');
const fontMap = {};
for (const f of readdirSync(fontDir)) {
  if (extname(f).toLowerCase() === '.ttf') {
    const b64 = readFileSync(resolve(fontDir, f)).toString('base64');
    fontMap[f] = `"data:font/ttf;base64,${b64}"`;
  }
}

// 5. Assemble standalone IIFE JS bundle
const bundleParts = [];
bundleParts.push('(function(){\n"use strict";\n');
bundleParts.push(`const __FONTS = ${JSON.stringify(fontMap)};\n`);
bundleParts.push('const __mods = Object.create(null), __cache = Object.create(null);\n');
bundleParts.push('function __req(id){ if(__cache[id]) return __cache[id]; const ex = __cache[id] = {}; __mods[id](ex); return ex; }\n');

for (const mod of modules) {
  const body = transformModule(mod);
  bundleParts.push(`__mods[${JSON.stringify(mod.id)}] = function(__exports){\n${body}\n};\n`);
}
bundleParts.push(`__req(${JSON.stringify(relId(ENTRY))});\n})();\n`);

// Escape `</script` so inline <script> never terminates early
const jsBundle = bundleParts.join('').replace(/<\/(script)/gi, '<\\/$1');

// 6. Inline CSS + HTML template
const css = readFileSync(resolve(ROOT, 'player/player.css'), 'utf8');
let html = readFileSync(resolve(ROOT, 'player/index.html'), 'utf8');
html = html.replace(
  /<link\s+rel="stylesheet"\s+href="player\.css"\s*\/?>/,
  `<style>\n${css}\n</style>`,
);
html = html.replace(
  /<script\s+type="module"\s+src="player\.js"><\/script>/,
  `<script>\n${jsBundle}\n</script>`,
);

mkdirSync(dirname(OUT), { recursive: true });
writeFileSync(OUT, html, 'utf8');

console.log(JSON.stringify({
  output: OUT,
  modules: modules.length,
  fonts: Object.keys(fontMap),
  bytes: Buffer.byteLength(html, 'utf8'),
  mb: +(Buffer.byteLength(html, 'utf8') / (1024 * 1024)).toFixed(2),
}, null, 2));
