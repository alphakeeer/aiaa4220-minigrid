// MotionHarness entry: the whole talk is one scene on one timeline.
import { createTalk } from './talk/engine.js';

export default function ({ root }) {
  root.style.cssText += ';position:relative;width:1920px;height:1080px;overflow:hidden;background:#F6F3EC';
  const talk = createTalk(root);
  return {
    prepareFrame(time) { talk.render(time); return talk.ready; },
    dispose() { talk.dispose(); },
  };
}
