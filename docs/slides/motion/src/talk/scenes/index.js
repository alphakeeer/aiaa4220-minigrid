// Scene order = talk order. Each scene: { id, chapter, speaker, budget, beats, mount }
// beats: { id, dur (animation seconds), note (speaker script), src?, strap?, pdf? }
import open from './s1-open.js';
import task from './s2-task.js';
import baseline from './s3-baseline.js';
import repro from './s4-repro.js';
import change from './s5-change.js';
import protocol from './s6-protocol.js';
import results from './s7a-results.js';
import mechanism from './s7b-mechanism.js';
import cases from './s8-cases.js';
import close from './s9-close.js';
import { BACKUPS } from './sb-backup.js';

export const SCENES = [open, task, baseline, repro, change, protocol, results, mechanism, cases, close, ...BACKUPS];

const TITLES = { open: '冷开场 + 标题', task: '任务与假设', baseline: '精确的基线', repro: '基线复现证据', change: '一个受控改动', protocol: '受控协议', results: '主结果', mechanism: '机制检验', cases: '成功与失败', close: '结论与提问', b1: '备用 B1 · 帧堆叠', b2: '备用 B2 · 后续诊断全链', b3: '备用 B3 · 环境与平台', b4: '备用 B4 · 逐种子指标' };
let timed = 0;
SCENES.forEach((s) => { s.title = TITLES[s.id] || s.id; if (s.budget) s._timedIndex = ++timed; });
