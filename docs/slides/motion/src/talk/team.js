// Team and act labels. Speaker split follows PRESENTATION_DESIGN.md §5
// (a suggestion: adjust `part` and the scenes' `speaker` to the real split).
export const GROUP = { no: 'AIAA 4220', en: 'AIAA 4220 Project 3', course: 'AIAA 4220 · Final Simulation Project 3 · MiniGrid track' };

export const TEAM = [
  { id: 'M1', no: 1, name: 'Zebin Chen', sid: '50013306', module: 'Question & baseline', part: 'task, hypothesis, baseline reproduction' },
  { id: 'M2', no: 2, name: 'Zilang Zeng', sid: '50013461', module: 'Change & protocol', part: 'the controlled change, protocol, main results' },
  { id: 'M3', no: 3, name: 'Zishen Lai', sid: '50012572', module: 'Mechanism & cases', part: 'memory ablation, success and failure cases, conclusions' },
];
export const member = (id) => TEAM.find((m) => m.id === id);
export const memberLabel = (m) => `成员 ${m.no}`;

// Three acts. n / s: rail label; t: presenter-view label
export const CHAPTERS = {
  a1: { n: 'I', s: 'Question', t: '第一幕 · 问题' },
  a2: { n: 'II', s: 'Fair test', t: '第二幕 · 公平地检验' },
  a3: { n: 'III', s: 'Evidence', t: '第三幕 · 证据与边界' },
  bk: { n: '+', s: 'Backup', t: '备用页' },
};
export const CHAPTER_ORDER = ['a1', 'a2', 'a3'];
