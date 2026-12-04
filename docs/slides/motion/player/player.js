// Live player for the motion talk. It runs the same scene code as the video
// export: each click plays project time from one beat's stop to the next.
// Still frames stay fixed while the presenter speaks.
//   index.html              audience view
//   index.html?presenter    presenter view (opened with P)
//   index.html?embed        static preview used inside the presenter view
//   add &lite / ?lite       no blur effects (slow machines)
import { createEssay, TL } from '../src/talk/engine.js';
import { SCENES } from '../src/talk/scenes/index.js';
import { QA } from '../src/talk/qa.js';
import { NOTES_EN, REDLINES_EN, QA_EN } from '../src/talk/script-en.js';
import { CHAPTERS, member, memberLabel, GROUP } from '../src/talk/team.js';
import { L, EN } from '../src/talk/lang.js';

const qs = new URLSearchParams(location.search);
const MODE = qs.has('presenter') ? 'presenter' : qs.has('embed') ? 'embed' : 'main';
const LITE = qs.has('lite');
const DEFAULT_EN = globalThis.__ESSAY_DEFAULT_LANG__ === 'en';
const LANGQ = EN ? (DEFAULT_EN ? '' : '&lang=en') : (DEFAULT_EN ? '&lang=zh' : ''); // carried into presenter / preview windows
document.documentElement.dataset.mode = MODE;
if (EN) {
  document.documentElement.lang = 'en';
  document.title = `Does memory help? · ${GROUP.en}`;
  const ld = document.getElementById('loading'); if (ld) ld.textContent = 'Loading fonts…';
  const hp = document.getElementById('help');
  if (hp) hp.innerHTML = `<h3>Keys</h3><table>
    <tr><td>→ / Space / PageDown / clicker</td><td>play the next beat</td></tr>
    <tr><td>← / PageUp</td><td>back one beat (jumps to its still frame)</td></tr>
    <tr><td><b>P</b></td><td>open the presenter view (new window)</td></tr>
    <tr><td>F</td><td>full screen</td></tr><tr><td>B or .</td><td>black screen</td></tr>
    <tr><td>number + Enter</td><td>jump to scene n (number at bottom right)</td></tr>
    <tr><td>Home / End</td><td>start / conclusion frame (stay here for Q&amp;A)</td></tr><tr><td>?</td><td>this help</td></tr></table>
    <p>Presenter view also has: T start/pause timer · R reset · Q Q&amp;A prep · + / − script size.<br>On a slow computer add <b>&amp;lite</b> to the address to turn off blur.</p>`;
}
const STOPS = TL.stops;
const BEATS = TL.beats;
const LAST = STOPS.length - 1;
const $ = (id) => document.getElementById(id);
const store = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { /* ignore */ } return null; };

/* ------------------------------------------------------------------ stage */
const stage = $('stage');
let essay = null;
if (MODE !== 'presenter') {
  const fitScale = Math.min(innerWidth / 1920, innerHeight / 1080);
  essay = createEssay(stage, { pixelRatio: Math.min(2.5, Math.max(1, (devicePixelRatio || 1) * fitScale)), lite: LITE });
}
function fit() {
  const s = Math.min(innerWidth / 1920, innerHeight / 1080);
  stage.style.transform = `translate(${(innerWidth - 1920 * s) / 2}px,${(innerHeight - 1080 * s) / 2}px) scale(${s})`;
}
addEventListener('resize', fit);
fit();

/* ------------------------------------------------------------------ state */
let cur = 0;          // stop (beat) index
let t = STOPS[0].t;   // project time
let anim = null;      // {from, to, start}
let awaitingStart = false;
const START_IDLE_T = BEATS[0].start + BEATS[0].dur * 0.08; // map visible at step 0, before agent moves
function render(time) { t = time; if (essay) essay.render(time); }

let frameRequest = 0;
function loop(now) {
  frameRequest = 0;
  if (!anim) return;
  const tt = Math.min(anim.to, anim.from + (now - anim.start) / 1000);
  render(tt);
  if (tt >= anim.to) anim = null;
  else frameRequest = requestAnimationFrame(loop);
}

function goStop(k, { play = false, silent = false, fromTime = null } = {}) {
  k = Math.max(0, Math.min(LAST, k));
  awaitingStart = false;
  if (anim) { anim = null; render(STOPS[cur].t); }
  const playable = play && (k === cur + 1 || k === 0) && MODE === 'main';
  cur = k;
  if (playable) {
    anim = { from: fromTime !== null ? fromTime : BEATS[k].start, to: STOPS[k].t, start: performance.now() };
    render(anim.from);
    if (!frameRequest) frameRequest = requestAnimationFrame(loop);
  } else render(STOPS[k].t);
  if (MODE === 'main') {
    const h = `#/${BEATS[k].id}`;
    if (location.hash !== h) { try { history.replaceState(null, '', h); } catch (e) { location.hash = h; } }
  }
  if (!silent) broadcast();
  document.dispatchEvent(new CustomEvent('essay:change'));
}
const next = () => {
  if (awaitingStart) {
    if (MODE === 'presenter') {
      awaitingStart = false;
      post(window.opener, { type: 'essay:start' });
      document.dispatchEvent(new CustomEvent('essay:change'));
      return;
    }
    goStop(0, { play: true, fromTime: START_IDLE_T });
    return;
  }
  goStop(cur + 1, { play: true });
};
const prev = () => goStop(cur - 1);
const firstStopOfScene = (si) => TL.scenes[si].first;
const lastStopOfScene = (si) => TL.scenes[si].last;

function fromHash() {
  const m = location.hash.match(/^#\/([\w-]+)/);
  if (!m) return 0;
  const id = m[1] === '8d' ? '8c' : m[1];
  const b = TL.byId[id];
  return b ? b.index : 0;
}

/* ------------------------------------------------------------------ messaging */
let presenterWin = null;
const post = (w, msg) => { try { if (w && !w.closed) w.postMessage(msg, '*'); } catch (e) { /* ignore */ } };
function broadcast() {
  const msg = { type: 'essay:state', k: cur, awaitingStart };
  if (MODE === 'main') post(presenterWin, msg);
  if (MODE === 'presenter') post(window.opener, msg);
}
addEventListener('message', (e) => {
  const d = e.data;
  if (!d || typeof d.type !== 'string' || !d.type.startsWith('essay:')) return;
  if (d.type === 'essay:state') {
    const wasWait = awaitingStart;
    if (MODE === 'presenter' && typeof d.awaitingStart === 'boolean') awaitingStart = d.awaitingStart;
    if (d.k !== cur) goStop(d.k, { play: MODE === 'main' && d.k === cur + 1, silent: true });
    else if (wasWait !== awaitingStart) document.dispatchEvent(new CustomEvent('essay:change'));
  }
  else if (d.type === 'essay:start' && MODE === 'main') { goStop(0, { play: true, fromTime: awaitingStart ? START_IDLE_T : BEATS[0].start }); }
  else if (d.type === 'essay:goto') { if (d.k !== cur) goStop(d.k, { silent: true }); }
  else if (d.type === 'essay:hello' && MODE === 'main') { presenterWin = e.source; post(presenterWin, { type: 'essay:ack' }); post(presenterWin, { type: 'essay:state', k: cur, awaitingStart }); }
  else if (d.type === 'essay:black' && MODE === 'main') setBlack(d.on);
  else if (d.type === 'essay:lang' && MODE !== 'embed') setLang(!!d.en, { tell: false });
});

/* ------------------------------------------------------------------ chrome */
let toastT = 0;
function toast(msg, ms = 1800) { const el = $('toast'); el.textContent = msg; el.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(() => el.classList.remove('on'), ms); }
let black = false;
function setBlack(on) { black = on; $('black').classList.toggle('on', on); }
function openPresenter() {
  const base = location.href.split('#')[0].split('?')[0];
  const pw = Math.min(1440, (screen.availWidth || 1280) - 40);
  const ph = Math.min(880, (screen.availHeight || 780) - 40);
  presenterWin = open(`${base}?presenter${LITE ? '&lite' : ''}${LANGQ}#/${BEATS[cur].id}`, 'essay-presenter', `width=${pw},height=${ph}`);
  if (!presenterWin) toast(L('弹窗被拦截：请允许弹出窗口后再按 P', 'Pop-up blocked: allow pop-ups, then press P again'), 3500);
}
// Shift+L (or presenter toolbar button): switch Chinese ↔ English. The language
// is fixed when the modules load, so the window reloads at the same beat; the
// other window (audience / presenter) is told to do the same. Timer survives.
function langHref(toEn) {
  const p = new URLSearchParams(location.search);
  if (toEn) {
    if (DEFAULT_EN) p.delete('lang'); else p.set('lang', 'en');
  } else {
    if (DEFAULT_EN) p.set('lang', 'zh'); else p.delete('lang');
  }
  const q = p.toString().replace(/=(?=&|$)/g, ''); // keep bare flags: ?presenter&lite
  return `${location.href.split('#')[0].split('?')[0]}${q ? '?' + q : ''}#/${BEATS[cur].id}`;
}
function setLang(toEn, { tell = true } = {}) {
  if (toEn === EN) return;
  if (tell) post(MODE === 'main' ? presenterWin : window.opener, { type: 'essay:lang', en: toEn });
  try { sessionStorage.setItem('mh.essay.langswitch', '1'); } catch (e) { /* ignore */ }
  location.replace(langHref(toEn));
}
// scene number n as shown bottom-right (timed scenes), else n-th scene
function sceneByNumber(n) {
  const i = SCENES.findIndex((s) => s._timedIndex === n);
  return i >= 0 ? i : Math.min(SCENES.length - 1, n - 1);
}
const endIdx = SCENES.findIndex((s) => s.id === 'close');

let typed = '', typedT = 0;
addEventListener('keydown', (e) => {
  if (MODE === 'embed') return;
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  const tg = e.target; if (tg && (tg.tagName === 'INPUT' || tg.tagName === 'TEXTAREA')) return;
  const k = e.key;
  if (/^[0-9]$/.test(k)) { typed += k; clearTimeout(typedT); typedT = setTimeout(() => { typed = ''; }, 2000); toast(L(`跳到场景 ${typed} · 回车确认`, `Go to scene ${typed} · press Enter`)); return; }
  if (k === 'Enter' && typed) { const si = sceneByNumber(+typed); typed = ''; goStop(lastStopOfScene(si)); e.preventDefault(); return; }
  typed = '';
  let handled = true;
  switch (k) {
    case 'ArrowRight': case 'ArrowDown': case 'PageDown': case ' ': case 'Enter': case 'n': next(); break;
    case 'ArrowLeft': case 'ArrowUp': case 'PageUp': case 'Backspace': prev(); break;
    case 'Home': goStop(0, { play: true }); break;
    case 'End': goStop(lastStopOfScene(endIdx)); break;
    case 'f': case 'F': if (!document.fullscreenElement) document.documentElement.requestFullscreen?.().catch(() => {}); else document.exitFullscreen?.(); break;
    case 'b': case 'B': case '.': if (MODE === 'presenter') { black = !black; post(window.opener, { type: 'essay:black', on: black }); } else setBlack(!black); break;
    case 'p': case 'P': if (MODE === 'main') openPresenter(); else handled = false; break;
    case '?': case 'h': case 'H': $('help').classList.toggle('on'); break;
    case 'Escape': $('help').classList.remove('on'); handled = false; break;
    default: handled = false;
  }
  if (handled) e.preventDefault();
  else if (MODE === 'presenter' && presenterKey) presenterKey(e);
});
let tx = null;
addEventListener('touchstart', (e) => { tx = e.touches[0].clientX; }, { passive: true });
addEventListener('touchend', (e) => { if (tx === null) return; const dx = e.changedTouches[0].clientX - tx; tx = null; if (Math.abs(dx) > 60) (dx < 0 ? next : prev)(); });
if (MODE === 'main') $('viewport').addEventListener('click', () => next());

/* ------------------------------------------------------------------ presenter view */
let presenterKey = null;
function buildPresenter() {
  document.body.classList.add('pv');
  document.title = L('演讲者视图 · ', 'Presenter · ') + document.title;
  const budgets = SCENES.map((s) => s.budget || 0);
  const TOTAL = budgets.reduce((a, b) => a + b, 0);
  const startAt = [], endAt = [];
  budgets.reduce((a, b, i) => { startAt[i] = a; endAt[i] = a + b; return a + b; }, 0);
  const chapLabel = (key) => (CHAPTERS[key] || {}).t || '';
  const spkLabel = (id) => { const m = member(id); return `${memberLabel(m)}${m.name ? ' ' + m.name : ''} · ${m.module}`; };
  const pv = document.createElement('div');
  pv.id = 'pv';
  pv.innerHTML = `
    <header>
      <div class="meta">
        <span class="num" id="pv-num"></span><span class="ttl" id="pv-ttl"></span><span class="step" id="pv-step"></span>
        <span class="spk" id="pv-spk"></span><span class="conn" id="pv-conn">${L('○ 独立排练模式', '○ Rehearsal mode')}</span>
      </div>
      <div class="ctrls">
        <button data-a="prev">◀</button><button data-a="next" class="primary">${L('下一拍 ▶', 'Next ▶')}</button>
        <button data-a="timer" id="pv-timer">${L('开始计时 ⏱', 'Start timer ⏱')}</button><button data-a="reset">${L('重置', 'Reset')}</button>
        <button data-a="smaller">A−</button><button data-a="bigger">A+</button>
        <button data-a="script-lang" id="pv-slang" title="${L('切换中/英文口播稿与问答（L）', 'Toggle Chinese / English script & Q&A (L)')}">中文 / EN</button>
        <button data-a="edit" id="pv-edit" title="${L('现场编辑讲稿，自动保存在本机（E）', 'Edit script inline, auto-saved locally (E)')}">${L('改稿', 'Edit')}</button>
        <button data-a="black" id="pv-black">${L('黑屏', 'Black')}</button><button data-a="qa" id="pv-qa-btn">Q&amp;A</button>
      </div>
    </header>
    <main>
      <section class="left">
        <div class="slot now-slot"><div class="frame"><span class="tag">NOW</span><iframe id="pv-cur" title="now"></iframe></div></div>
        <div class="under">
          <div class="slot next-slot"><div class="frame" id="pv-nextwrap"><span class="tag" id="pv-nextlbl">NEXT</span><iframe id="pv-next" title="next"></iframe></div></div>
          <div class="clocks">
            <div><small id="pv-rem-l">${L('本场景剩余', 'Scene time left')}</small><span class="big" id="pv-rem">0:00</span></div>
            <div class="bar"><i id="pv-bar"></i></div>
            <div class="row3"><div><small>${L('总用时 / 目标', 'Total / target')}</small><b id="pv-total">0:00</b></div><div><small>${L('节奏', 'Pace')}</small><b id="pv-pace">—</b></div><div><small>${L('本人段落', 'My section')}</small><b id="pv-seg">0:00</b></div></div>
            <div class="handoff" id="pv-handoff"></div>
          </div>
        </div>
      </section>
      <section class="notes" id="pv-notes"></section>
    </main>
    <footer id="pv-tl"></footer>
    <div class="qa" id="pv-qa"></div>`;
  document.body.append(pv);
  const base = location.href.split('#')[0].split('?')[0];
  const curF = $('pv-cur'), nextF = $('pv-next');
  curF.src = `${base}?embed&lite${LANGQ}#/${BEATS[0].id}`; nextF.src = `${base}?embed&lite${LANGQ}#/${BEATS[0].id}`;
  let font = +(store('mh.pv.font') || 0);
  if (font) pv.style.setProperty('--pv-font', font + 'px');

  // timeline strip (one block per timed scene, gap between speakers)
  const tl = $('pv-tl');
  SCENES.forEach((s, i) => {
    if (!s.budget) return;
    const d = document.createElement('div');
    d.style.flex = String(s.budget);
    if (i > 0 && SCENES[i - 1].speaker !== s.speaker) d.classList.add('seg');
    d.dataset.i = i;
    d.title = `${s._timedIndex} · ${s.title} · ${s.speaker} · ${L('预算', 'budget')} ${s.budget}s`;
    d.innerHTML = `<i></i><span>${s._timedIndex} ${s.title}</span><em></em>`;
    d.addEventListener('click', () => goStop(firstStopOfScene(i)));
    tl.append(d);
  });

  // script language toggle (instant switch inside presenter view, no reload)
  let scriptEn = qs.get('lang') === 'en' || (qs.get('lang') !== 'zh' && store('mh.pv.scriptLang') === 'en');
  const slBtn = $('pv-slang');
  const syncSlangBtn = () => {
    if (!slBtn) return;
    slBtn.textContent = scriptEn ? '讲稿: EN' : '讲稿: 中文';
    slBtn.classList.toggle('on', scriptEn);
  };

  // Q&A (re-rendered when switching Chinese ↔ English script)
  const qa = $('pv-qa');
  const renderQA = () => {
    const list = scriptEn ? QA_EN : QA;
    qa.innerHTML = `<div style="display:flex;justify-content:space-between;margin-bottom:8px"><b>${scriptEn ? `Q&amp;A prep (${list.length} questions)` : `Q&amp;A 预案（${list.length} 题）`}</b><span style="font-size:12px;color:#8d949e">${scriptEn ? 'Esc to close · admit the limit first, then give the evidence anchor (35–45 s each)' : 'Esc 关闭 · 先认边界，再给证据锚点（每题 35–45 秒）'}</span></div>` +
      list.map((x) => `<details><summary>${x.q}</summary><div class="who">${scriptEn ? 'Lead' : '主答'}: ${x.who}</div><div class="ans">${x.a}</div><button data-go="${x.go}" style="margin-top:8px">${scriptEn ? 'Go to scene ↗' : '跳到相关场景 ↗'}</button></details>`).join('');
  };
  renderQA();
  qa.addEventListener('click', (e) => { const b = e.target.closest('button[data-go]'); if (b) goStop(lastStopOfScene(SCENES.findIndex((s) => s.id === b.dataset.go))); });
  const toggleQA = (on) => { const v = typeof on === 'boolean' ? on : !qa.classList.contains('on'); qa.classList.toggle('on', v); $('pv-qa-btn').classList.toggle('on', v); };

  // timer (survives reload)
  const N = SCENES.length;
  const T = { on: false, total: 0, per: new Array(N).fill(0), last: performance.now() };
  try { const sv = JSON.parse(sessionStorage.getItem('mh.essay.timer') || 'null'); if (sv && sv.per && sv.per.length === N) Object.assign(T, { total: sv.total, per: sv.per, on: sv.on }); } catch (e) { /* ignore */ }
  const save = () => { try { sessionStorage.setItem('mh.essay.timer', JSON.stringify({ total: T.total, per: T.per, on: T.on })); } catch (e) { /* ignore */ } };
  const fmt = (ms) => { const s = Math.max(0, Math.round(ms / 1000)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
  const setTimer = (on) => { T.on = on; T.last = performance.now(); $('pv-timer').textContent = on ? L('暂停 ⏸', 'Pause ⏸') : T.total ? L('继续 ⏱', 'Resume ⏱') : L('开始计时 ⏱', 'Start timer ⏱'); $('pv-timer').classList.toggle('on', on); save(); };
  const resetTimer = () => { T.total = 0; T.per = new Array(N).fill(0); setTimer(false); };
  setInterval(() => {
    const now = performance.now();
    const si = BEATS[cur].scene;
    if (T.on) { const dt = now - T.last; T.total += dt; T.per[si] += dt; }
    T.last = now;
    const b = budgets[si] * 1000, rem = b - T.per[si];
    if (b) { $('pv-rem-l').textContent = rem >= 0 ? L('本场景剩余', 'Scene time left') : L('本场景超时', 'Scene over time'); $('pv-rem').textContent = (rem < 0 ? '+' : '') + fmt(Math.abs(rem)); $('pv-rem').className = 'big ' + (rem < 0 ? 'bad' : rem < 10000 ? 'warn' : 'good'); }
    else { $('pv-rem-l').textContent = L('本场景（不计时）', 'Scene (untimed)'); $('pv-rem').textContent = fmt(T.per[si]); $('pv-rem').className = 'big'; }
    const r = b ? T.per[si] / b : 0;
    $('pv-bar').style.width = Math.min(100, r * 100) + '%';
    $('pv-bar').style.background = r > 1 ? '#ff7a6e' : r > 0.85 ? '#f5c04a' : '#6fd08c';
    $('pv-total').textContent = `${fmt(T.total)} / ${fmt(TOTAL * 1000)}`;
    $('pv-total').className = T.total > 17 * 60000 ? 'bad' : T.total > 16 * 60000 ? 'warn' : '';
    const curBeat = BEATS[cur], curScene = SCENES[si];
    const targetSec = budgets[si] ? startAt[si] + budgets[si] * ((curBeat.step + 0.5) / curScene.beats.length) : endAt[si];
    const pace = T.total - targetSec * 1000;
    $('pv-pace').textContent = !T.total ? '—' : pace > 0 ? L(`落后 ${fmt(pace)}`, `behind ${fmt(pace)}`) : L(`富余 ${fmt(-pace)}`, `ahead ${fmt(-pace)}`);
    $('pv-pace').className = !T.total ? '' : pace > 15000 ? 'bad' : pace > 0 ? 'warn' : 'good';
    const spk = SCENES[si].speaker;
    let segUsed = 0, segBudget = 0;
    SCENES.forEach((s, i) => { if (s.speaker === spk && s.budget) { segUsed += T.per[i]; segBudget += s.budget; } });
    $('pv-seg').textContent = `${fmt(segUsed)} / ${fmt(segBudget * 1000)}`;
    $('pv-seg').className = segUsed > segBudget * 1000 ? 'bad' : '';
    tl.querySelectorAll('div').forEach((el) => {
      const i = +el.dataset.i; const rr = budgets[i] ? T.per[i] / (budgets[i] * 1000) : 0;
      const f = el.querySelector('i'); f.style.width = Math.min(100, rr * 100) + '%'; f.classList.toggle('over', rr > 1);
      el.querySelector('em').textContent = T.per[i] > 500 ? `${fmt(T.per[i])}/${fmt(budgets[i] * 1000)}` : `${budgets[i]}s`;
      el.classList.toggle('cur', i === si);
    });
    save();
  }, 250);
  if (T.on || T.total) setTimer(T.on);

  // notes: every beat of the current scene, current beat highlighted + inline editing
  const notesEl = $('pv-notes');
  const notesKey = () => 'mh.pv.notes.' + (scriptEn ? 'en' : 'zh');
  const loadCustomNotes = () => { try { return JSON.parse(store(notesKey()) || '{}') || {}; } catch (e) { return {}; } };
  let customNotes = loadCustomNotes();
  let editMode = false;
  const escHtml = (s = '') => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const defaultNote = (beat) => (scriptEn ? (NOTES_EN[beat.id] || beat.note || '') : (beat.note || ''));
  const getNote = (beat) => (Object.prototype.hasOwnProperty.call(customNotes, beat.id) ? customNotes[beat.id] : defaultNote(beat));
  const saveNotes = () => store(notesKey(), JSON.stringify(customNotes));
  const countWords = (sc) => {
    const joined = sc.beats.map((x) => getNote(x)).join(scriptEn ? ' ' : '');
    return scriptEn ? joined.split(/\s+/).filter(Boolean).length : joined.replace(/\s+/g, '').length;
  };
  const fitTA = (ta) => { ta.style.height = 'auto'; ta.style.height = Math.max(44, ta.scrollHeight) + 'px'; };
  const toggleScriptLang = () => {
    scriptEn = !scriptEn;
    store('mh.pv.scriptLang', scriptEn ? 'en' : 'zh');
    customNotes = loadCustomNotes();
    syncSlangBtn();
    renderQA();
    update(true);
    toast(scriptEn ? 'Switched presenter script to English (press L for 中文)' : '已切换为中文口播稿（按 L 切回 English）', 2000);
  };
  syncSlangBtn();
  const toggleEdit = (on) => {
    editMode = typeof on === 'boolean' ? on : !editMode;
    $('pv-edit').classList.toggle('on', editMode);
    $('pv-edit').textContent = editMode ? L('完成改稿', 'Done') : L('改稿', 'Edit');
    update();
  };
  notesEl.addEventListener('input', (e) => {
    const ta = e.target.closest('textarea.note-ed'); if (!ta) return;
    const bid = ta.dataset.bid;
    const sc = SCENES[BEATS[cur].scene];
    const bt = sc.beats.find((x) => x.id === bid);
    const val = ta.value;
    if (bt && val === defaultNote(bt)) delete customNotes[bid];
    else customNotes[bid] = val;
    saveNotes();
    fitTA(ta);
    const wc = notesEl.querySelector('#pv-wc');
    if (wc) wc.textContent = `${scriptEn ? 'budget' : '预算'} ${sc.budget || 0}s · ${countWords(sc)} ${scriptEn ? 'words' : '字'}`;
  });
  notesEl.addEventListener('click', (e) => {
    const bt = e.target.closest('button[data-ed]'); if (!bt) return;
    const a = bt.dataset.ed;
    const sc = SCENES[BEATS[cur].scene];
    if (a === 'done') toggleEdit(false);
    else if (a === 'reset-scene') {
      sc.beats.forEach((x) => delete customNotes[x.id]);
      saveNotes();
      update(true);
      toast(L('已还原当前场景默认讲稿', 'Restored default script for this scene'));
    } else if (a === 'copy-all') {
      const keys = Object.keys(customNotes);
      if (!keys.length) { toast(L('当前还没有改过的讲稿', 'No custom edits to copy yet')); return; }
      const txt = keys.map((id) => `[${id}] ${customNotes[id]}`).join('\n\n');
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(() => toast(L(`已复制 ${keys.length} 条改稿到剪贴板`, `Copied ${keys.length} edited beat(s)`))).catch(() => window.prompt(L('复制以下改稿：', 'Copy edits:'), txt));
      } else window.prompt(L('复制以下改稿：', 'Copy edits:'), txt);
    }
  });
  let renderedScene = -1, renderedEdit = false;
  const nextBtn = pv.querySelector('[data-a="next"]');
  function update(forceNotes = false) {
    const b = BEATS[cur], sc = SCENES[b.scene];
    if (nextBtn) nextBtn.textContent = awaitingStart ? L('开始播放 ▶', 'Start ▶') : L('下一拍 ▶', 'Next ▶');
    post(curF.contentWindow, { type: 'essay:goto', k: cur });
    const nk = Math.min(LAST, cur + 1);
    post(nextF.contentWindow, { type: 'essay:goto', k: nk });
    const nb = BEATS[nk];
    const newScene = nk !== cur && nb.scene !== b.scene;
    const newSpeaker = newScene && SCENES[nb.scene].speaker !== sc.speaker;
    $('pv-nextwrap').classList.toggle('newslide', newScene);
    $('pv-nextlbl').textContent = nk === cur ? 'END' : newSpeaker ? L(`交棒 → ${spkLabel(SCENES[nb.scene].speaker)}`, `Hand-off → ${spkLabel(SCENES[nb.scene].speaker)}`) : newScene ? L(`下一场景 · ${SCENES[nb.scene].title}`, `Next scene · ${SCENES[nb.scene].title}`) : L(`下一拍 ${nb.step + 1} / ${sc.beats.length}`, `Next beat ${nb.step + 1} / ${sc.beats.length}`);
    $('pv-num').textContent = sc._timedIndex ? `${sc._timedIndex} / ${SCENES.filter((s) => s.budget).length}` : '—';
    $('pv-ttl').textContent = `${chapLabel(sc.chapter)} ｜ ${sc.title}`;
    $('pv-step').textContent = L(`第 ${b.step + 1} / ${sc.beats.length} 拍 · 全片 ${cur + 1} / ${BEATS.length}`, `beat ${b.step + 1} / ${sc.beats.length} · film ${cur + 1} / ${BEATS.length}`);
    $('pv-spk').textContent = spkLabel(sc.speaker);
    const nxt = SCENES[b.scene + 1];
    const ho = $('pv-handoff');
    if (nxt && nxt.speaker !== sc.speaker && b.step === sc.beats.length - 1) { ho.textContent = L(`本拍讲完交给 ${spkLabel(nxt.speaker)}（交棒后按 → 进入本章地图）`, `After this beat, hand over to ${spkLabel(nxt.speaker)} — press → for their map`); ho.classList.add('on'); } else ho.classList.remove('on');
    const keepDom = !forceNotes && renderedScene === b.scene && renderedEdit === editMode && editMode;
    if (keepDom) {
      notesEl.querySelectorAll('p[data-step]').forEach((p) => {
        const k = +p.dataset.step;
        p.className = `${k < b.step ? 'past' : k === b.step ? 'cur' : 'future'} editing`;
      });
    } else {
      const words = countWords(sc);
      const edBar = editMode ? `<div class="edbar"><span>${scriptEn ? 'Edit mode · auto-saved locally (hotkeys paused while typing)' : '编辑模式 · 自动保存在本机（输入时翻页快捷键暂停）'}</span><span class="edbtns"><button type="button" data-ed="reset-scene">${scriptEn ? 'Reset scene' : '还原本页'}</button><button type="button" data-ed="copy-all">${scriptEn ? 'Copy edits' : '复制改稿'}</button><button type="button" class="primary" data-ed="done">${scriptEn ? 'Done' : '完成'}</button></span></div>` : '';
      const redText = scriptEn ? (REDLINES_EN[sc.id] || sc.redline) : sc.redline;
      notesEl.innerHTML = `<div class="hdr"><span>${scriptEn ? 'Script (EN)' : '讲稿（中文）'} · ${sc.title} · ${spkLabel(sc.speaker)}</span><span id="pv-wc">${scriptEn ? 'budget' : '预算'} ${sc.budget || 0}s · ${words} ${scriptEn ? 'words' : '字'}</span></div>` +
        edBar +
        sc.beats.map((x, k) => {
          const isMod = Object.prototype.hasOwnProperty.call(customNotes, x.id);
          const txt = getNote(x);
          const tag = `<span class="beat">${x.id} · ${k + 1} / ${sc.beats.length}${isMod ? `<em class="edtag">${scriptEn ? 'edited' : '已改'}</em>` : ''}</span>`;
          const body = editMode ? `<textarea class="note-ed" data-bid="${x.id}" rows="2">${escHtml(txt)}</textarea>` : escHtml(txt);
          return `<p data-step="${k}" class="${k < b.step ? 'past' : k === b.step ? 'cur' : 'future'}${editMode ? ' editing' : ''}">${tag}${body}</p>`;
        }).join('') +
        (redText ? `<div class="red">⚠ ${scriptEn ? 'Don’t say' : '别这样说'}: ${redText}</div>` : '') +
        (sc.id === 'close' ? `<p style="color:#8d949e;font-size:.7em">${scriptEn ? 'Stay on the last beat for Q&amp;A · press Q for the prep' : '讲完停在最后一拍进入 Q&amp;A · 按 Q 打开预案'}</p>` : '');
      if (editMode) notesEl.querySelectorAll('textarea.note-ed').forEach(fitTA);
      renderedScene = b.scene;
      renderedEdit = editMode;
    }
    const c = notesEl.querySelector('p.cur'); if (c && !editMode) notesEl.scrollTo({ top: Math.max(0, c.offsetTop - notesEl.clientHeight * 0.2), behavior: 'smooth' });
    if (!T.on && !T.total && cur > 0) setTimer(true);
  }
  document.addEventListener('essay:change', () => update());
  curF.addEventListener('load', () => post(curF.contentWindow, { type: 'essay:goto', k: cur }));
  nextF.addEventListener('load', () => post(nextF.contentWindow, { type: 'essay:goto', k: Math.min(LAST, cur + 1) }));

  let lastAck = 0;
  addEventListener('message', (e) => { if (e.data && e.data.type === 'essay:ack') lastAck = Date.now(); });
  setInterval(() => {
    const c = $('pv-conn');
    if (!window.opener || window.opener.closed) { c.textContent = L('○ 独立排练模式', '○ Rehearsal mode'); c.className = 'conn'; return; }
    post(window.opener, { type: 'essay:hello' });
    const ok = Date.now() - lastAck < 4000;
    c.textContent = ok ? L('● 观众窗口已连接', '● Audience window connected') : L('○ 正在连接…', '○ Connecting…'); c.className = 'conn' + (ok ? ' on' : '');
  }, 1500);

  pv.querySelector('header').addEventListener('click', (e) => {
    const bt = e.target.closest('button'); if (!bt) return;
    const a = bt.dataset.a;
    if (a === 'prev') prev(); else if (a === 'next') next();
    else if (a === 'timer') setTimer(!T.on); else if (a === 'reset') resetTimer();
    else if (a === 'smaller' || a === 'bigger') { const curSize = font || Math.round(parseFloat(getComputedStyle(notesEl).fontSize) || 20); font = Math.max(14, Math.min(40, curSize + (a === 'bigger' ? 2 : -2))); pv.style.setProperty('--pv-font', font + 'px'); store('mh.pv.font', String(font)); }
    else if (a === 'edit') toggleEdit();
    else if (a === 'script-lang') toggleScriptLang();
    else if (a === 'lang') setLang(!EN);
    else if (a === 'black') { black = !black; post(window.opener, { type: 'essay:black', on: black }); bt.classList.toggle('on', black); }
    else if (a === 'qa') toggleQA();
    bt.blur();
  });
  presenterKey = (e) => {
    const k = e.key;
    if (k === 't' || k === 'T') setTimer(!T.on);
    else if (k === 'r' || k === 'R') resetTimer();
    else if (k === 'e' || k === 'E') toggleEdit();
    else if (k === 'l' || k === 'L') toggleScriptLang();
    else if (k === 'q' || k === 'Q') toggleQA();
    else if (k === 'Escape') { toggleQA(false); if (editMode) toggleEdit(false); }
    else if (k === '+' || k === '=') pv.querySelector('[data-a="bigger"]').click();
    else if (k === '-') pv.querySelector('[data-a="smaller"]').click();
    else return;
    e.preventDefault();
  };
  update();
}

/* ------------------------------------------------------------------ boot */
cur = fromHash();
const coldOpen = MODE === 'main' && !location.hash;
awaitingStart = coldOpen;
render(coldOpen ? START_IDLE_T : STOPS[cur].t);
if (MODE === 'presenter') { buildPresenter(); $('loading').classList.add('off'); }
else {
  if (MODE === 'embed') $('loading').classList.add('off');
  Promise.race([essay.ready || Promise.resolve(), new Promise((r) => setTimeout(r, 4000))])
    .then(() => {
      $('loading').classList.add('off');
    });
}
if (MODE === 'main') {
  let seen = false;
  try { seen = sessionStorage.getItem('mh.essay.hint') === '1'; sessionStorage.setItem('mh.essay.hint', '1'); } catch (e) { /* ignore */ }
  if (coldOpen || !seen) setTimeout(() => toast(L('点击画面或按 → 开始播放 · P：演讲者视图 · F：全屏 · ?：帮助', 'Click or press → to start · P: presenter view · F: full screen · ?: help'), 3600), 500);
}
if (MODE !== 'embed') {
  let switched = false;
  try { switched = sessionStorage.getItem('mh.essay.langswitch') === '1'; sessionStorage.removeItem('mh.essay.langswitch'); } catch (e) { /* ignore */ }
  if (switched) setTimeout(() => toast(L('已切换为中文 · Shift+L 切回 English' + (MODE === 'main' ? ' · F 恢复全屏' : ''), 'Switched to English · Shift+L for 中文' + (MODE === 'main' ? ' · F for full screen' : '')), 2600), 300);
}
if (MODE === 'embed') addEventListener('hashchange', () => goStop(fromHash(), { silent: true }));
window.player = { goStop, next, prev, renderAt: (x) => render(x), state: () => ({ cur, t, beat: BEATS[cur].id }) };
