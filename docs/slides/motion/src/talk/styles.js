// Visual system: an academic paper whose figures grow. One meaning per colour
// for the whole talk: blue = PPO, orange = PPO-LSTM, hollow grey = failure,
// red = margin notes, limits and wiped memory. Gold and green live only inside
// the grid world (key, door, goal).

const font = (f) => new URL(`../../assets/fonts/${f}`, import.meta.url).href;

const noise = (freq, oct, alpha, size = 260) => `url("data:image/svg+xml;utf8,${encodeURIComponent(
  `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}"><filter id="n"><feTurbulence type="fractalNoise" baseFrequency="${freq}" numOctaves="${oct}" stitchTiles="stitch"/><feColorMatrix values="0 0 0 0 0.25  0 0 0 0 0.21  0 0 0 0 0.15  0 0 0 ${alpha} 0"/></filter><rect width="${size}" height="${size}" filter="url(#n)"/></svg>`,
)}")`;

export const COL = {
  paper: '#F6F3EC', paper2: '#EEE9DF', card: '#FCFAF6',
  ink: '#1B2027', ink2: '#3C444E', ink3: '#6B737C', ink4: '#9AA0A7', rule: '#DAD3C6', rule2: '#E7E1D6',
  ppo: '#2C5F9E', ppoS: '#DCE6F2', ppoD: '#1F4878',
  lstm: '#D2731C', lstmS: '#F7E1CB', lstmD: '#A85712',
  fail: '#B9B2A6', note: '#B3362B', noteS: '#F2D8D3',
  goal: '#4F9163', brass: '#E9CF7A', wall: '#3A4049', hi: '#F5E28A',
};

export const FONT_FACES = `
@font-face{font-family:"Talk Serif";src:url(${font('SourceSerif4.ttf')}) format("truetype");font-weight:200 900;font-display:block}
@font-face{font-family:"Talk Sans";src:url(${font('Inter.ttf')}) format("truetype");font-weight:100 900;font-display:block}
@font-face{font-family:"Talk Mono";src:url(${font('IBMPlexMono-Regular.ttf')}) format("truetype");font-weight:400;font-display:block}
@font-face{font-family:"Talk Mono";src:url(${font('IBMPlexMono-Medium.ttf')}) format("truetype");font-weight:500 700;font-display:block}
`;

export const FONT_LIST = ['600 20px "Talk Serif"', '400 20px "Talk Serif"', '400 20px "Talk Sans"', '600 20px "Talk Sans"', '400 20px "Talk Mono"', '500 20px "Talk Mono"'];

export const CSS = FONT_FACES + `
.talk{--paper:${COL.paper};--paper2:${COL.paper2};--card:${COL.card};--ink:${COL.ink};--ink2:${COL.ink2};--ink3:${COL.ink3};--ink4:${COL.ink4};
  --rule:${COL.rule};--rule2:${COL.rule2};--ppo:${COL.ppo};--ppo-s:${COL.ppoS};--ppo-d:${COL.ppoD};--lstm:${COL.lstm};--lstm-s:${COL.lstmS};--lstm-d:${COL.lstmD};
  --fail:${COL.fail};--note:${COL.note};--note-s:${COL.noteS};--goal:${COL.goal};--brass:${COL.brass};--hi:${COL.hi};
  --serif:"Talk Serif","Source Serif 4",Georgia,"Times New Roman",serif;
  --sans:"Talk Sans",Inter,"Helvetica Neue",Arial,sans-serif;
  --mono:"Talk Mono","IBM Plex Mono",Menlo,Consolas,monospace;
  position:relative;width:1920px;height:1080px;overflow:hidden;background:var(--paper);color:var(--ink);
  font-family:var(--sans);-webkit-font-smoothing:antialiased;text-rendering:geometricPrecision;font-kerning:normal;
  font-variant-numeric:tabular-nums lining-nums}
.talk *{box-sizing:border-box}
.talk .layer{position:absolute;left:0;top:0;width:1920px;height:1080px;transform-origin:0 0;pointer-events:none}
.talk .paperbg{background:
  radial-gradient(ellipse 60% 55% at var(--lx,50%) var(--ly,45%),rgba(255,253,248,.7),rgba(255,253,248,0) 70%),
  radial-gradient(ellipse at 50% 50%,rgba(0,0,0,0) 55%,rgba(60,45,20,.10) 100%),var(--paper)}
.talk .fibers{background-image:${noise(0.012, 3, 0.12, 600)};opacity:.35;mix-blend-mode:multiply}
.talk .grain{background-image:${noise(0.85, 2, 0.45)};opacity:.05;mix-blend-mode:multiply}
.talk svg{overflow:visible}
.talk mark{background-color:transparent;color:inherit}
.talk svg text{font-family:var(--sans)}

/* type scale */
.talk .kick{font:500 17px/1 var(--mono);letter-spacing:.16em;color:var(--ink3);text-transform:uppercase;white-space:nowrap}
.talk .kick b{font-weight:500;color:var(--ink)}
.talk .h{font:600 52px/1.14 var(--serif);letter-spacing:-.012em;color:var(--ink);font-variation-settings:"opsz" 48}
.talk .h.xl{font-size:78px;line-height:1.08;letter-spacing:-.02em;font-variation-settings:"opsz" 60}
.talk .h em,.talk .h mark,.talk .hl{font-style:normal;color:inherit;background-repeat:no-repeat;background-position:0 88%;
  background-size:var(--hl,0%) 30%;-webkit-box-decoration-break:clone;box-decoration-break:clone;padding:0 .04em}
.talk .h em{background-image:linear-gradient(var(--lstm-s),var(--lstm-s))}
.talk .h mark{background-image:linear-gradient(var(--hi),var(--hi))}
.talk .h .pp{background-image:linear-gradient(var(--ppo-s),var(--ppo-s))}
.talk .h .nt{background-image:linear-gradient(var(--note-s),var(--note-s))}
.talk .lbl{font:500 27px/1.3 var(--sans);color:var(--ink2)}
.talk .lbl.s{font-size:23px}.talk .lbl.l{font-size:31px}
.talk .small{font:400 21px/1.42 var(--sans);color:var(--ink3)}
.talk .mono{font-family:var(--mono);letter-spacing:.01em}
.talk .big{font:600 104px/1 var(--serif);letter-spacing:-.03em;font-variation-settings:"opsz" 60;white-space:nowrap}
.talk .num{font-family:var(--sans);font-weight:600;font-variant-numeric:tabular-nums lining-nums;letter-spacing:-.01em}
.talk .ppo{color:var(--ppo)}.talk .lstm{color:var(--lstm)}.talk .red{color:var(--note)}.talk .muted{color:var(--ink3)}
.talk .cap{font:400 20px/1.4 var(--serif);color:var(--ink3);white-space:nowrap}
.talk .cap b{font-weight:600;color:var(--ink2)}

/* margin note: red serif with a leader line drawn separately */
.talk .note{font:500 23px/1.32 var(--serif);color:var(--note);font-variation-settings:"opsz" 20}
.talk .note::before{content:"";position:absolute;left:-16px;top:6px;bottom:6px;width:2px;background:var(--note);opacity:.65}

/* objects */
.talk .card{background:var(--card);border:1px solid rgba(60,45,20,.14);border-radius:12px;
  box-shadow:0 1px 0 rgba(255,255,255,.8) inset,0 24px 46px -32px rgba(50,35,10,.42),0 2px 6px -2px rgba(50,35,10,.10)}
.talk .card.dash{border:1.5px dashed var(--ink4);box-shadow:none;background:rgba(252,250,246,.6)}
.talk .chip{display:inline-flex;align-items:center;gap:10px;padding:8px 18px;border-radius:999px;font:500 22px/1.2 var(--sans);
  border:1px solid var(--rule);background:var(--card);color:var(--ink2);white-space:nowrap}
.talk .chip.ppo{background:var(--ppo-s);border-color:#B4C8E2;color:var(--ppo-d)}
.talk .chip.lstm{background:var(--lstm-s);border-color:#EBC199;color:var(--lstm-d)}
.talk .chip.ink{background:var(--ink);border-color:var(--ink);color:var(--paper)}
.talk .chip.red{background:var(--note-s);border-color:#E2B1A9;color:var(--note)}
.talk .tag{display:inline-block;font:500 15px/1 var(--mono);letter-spacing:.12em;text-transform:uppercase;padding:6px 9px 5px;border-radius:5px;background:var(--ink);color:var(--paper)}
.talk .tag.lstm{background:var(--lstm)}.talk .tag.ppo{background:var(--ppo)}.talk .tag.ghost{background:transparent;color:var(--ink3);border:1px solid var(--rule)}

/* HUD */
.talk .hud-rail{position:absolute;left:120px;top:40px;display:flex;align-items:center;gap:6px;white-space:nowrap}
.talk .rl{position:relative;display:flex;align-items:center;gap:10px;height:36px;padding:0 16px;border-radius:18px;font:500 17px/1 var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--ink4)}
.talk .rl i{font-style:normal;font-family:var(--serif);font-weight:600;letter-spacing:0;font-size:19px}
.talk .rl .pb{position:absolute;left:16px;right:16px;bottom:4px;height:2px;border-radius:1px;background:var(--lstm);transform-origin:0 50%;transform:scaleX(0)}
.talk .hud-spk{position:absolute;right:120px;top:36px;display:flex;align-items:center;gap:12px;white-space:nowrap}
.talk .hud-spk .nm{font:500 19px/1 var(--sans);color:var(--ink2)}
.talk .hud-spk b{display:inline-grid;place-items:center;width:38px;height:38px;border-radius:50%;background:var(--ink);color:var(--paper);font:600 17px/1 var(--sans)}
.talk .hud-src{position:absolute;left:120px;bottom:30px;width:1300px;font:400 15px/1.4 var(--mono);letter-spacing:.01em;color:var(--ink3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.talk .hud-src b{font-weight:500;color:var(--ink2)}
.talk .hud-src.full{white-space:normal;width:1500px}
.talk .hud-pg{position:absolute;right:120px;bottom:30px;font:500 15px/1 var(--mono);letter-spacing:.14em;color:var(--ink4)}
.talk .hud-bar{position:absolute;left:0;bottom:0;width:1920px;height:3px;background:var(--ink);opacity:.18;transform-origin:0 50%;transform:scaleX(0)}
.talk .strap{position:absolute;right:120px;top:900px;display:flex;align-items:stretch;background:var(--ink);color:var(--paper);border-radius:6px;overflow:hidden;
  box-shadow:0 22px 40px -24px rgba(0,0,0,.5)}
.talk .strap .no{background:var(--lstm);color:#fff;font:600 40px/1 var(--serif);padding:16px 22px;display:grid;place-items:center}
.talk .strap .bd{padding:15px 28px 15px 22px}
.talk .strap .nm{font:600 32px/1.1 var(--serif)}
.talk .strap .rl2{font:400 19px/1.4 var(--sans);color:rgba(246,243,236,.78);margin-top:6px}
`;
