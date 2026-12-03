// On-screen text is English (the course language); speaker notes are Chinese.
// Print mode (PDF export) keeps the full source line under every frame:
//   browser: player/?print     MotionHarness: entry src/scene-print.js
function pickPrint() {
  if (globalThis.TALK_PRINT) return true;
  try { return new URLSearchParams(globalThis.location ? globalThis.location.search : '').has('print'); } catch (e) { return false; }
}
export const PRINT = pickPrint();
export const LANG = 'zh';
export const EN = false;
export const L = (zh) => zh;
