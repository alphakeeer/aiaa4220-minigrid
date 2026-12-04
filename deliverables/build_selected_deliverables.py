"""Build the requested report sections and slides from retained primary CSVs.

Uses only Python's standard library for OOXML and vector assets. On Linux,
librsvg/Cairo rasterize the SVGs; no training or source results are modified.
Original Office templates remain unchanged. This is not an Office renderer.
"""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from copy import deepcopy
from statistics import mean, stdev, median
from collections import defaultdict
import csv
import ctypes as C
import hashlib
import html
import json
import math
import os
import re
import xml.etree.ElementTree as E

ROOT = Path(os.environ.get('MINIGRID_WORKSPACE', str(Path(__file__).absolute().parents[1])))
OUT = ROOT / 'deliverables'
ASSETS = OUT / 'assets'
ASSETS.mkdir(exist_ok=True)
DATA = ROOT / 'docs/results/raw/memory_primary'
REPORT = OUT / 'AIAA4220_Report_Sections_3_5_6_7.docx'
DECK = OUT / 'AIAA4220_Presentation_Slides_3_4_5.pptx'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
P = 'http://schemas.openxmlformats.org/presentationml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
PIC = 'http://schemas.openxmlformats.org/drawingml/2006/picture'
CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
NS = {'w': W, 'a': A, 'p': P, 'r': R}
BLUE, ORANGE, INK, GRAY = '#245d9b', '#b75a24', '#182a40', '#586777'


def read_csv(path):
    with path.open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def load_data():
    result = {}
    for method in ('baseline', 'recurrent'):
        result[method] = []
        for seed in range(3):
            d = DATA / f'{method}_seed{seed}_1000000'
            summary = json.loads((d / 'summary.json').read_text())
            curve = read_csv(d / 'learning_curve.csv')
            rows = read_csv(d / 'evaluation.csv')
            assert len(rows) == 2300 and len(curve) == 21
            assert summary['actual_steps'] == summary['policy_update_step'] == 1_000_000
            for size in (6, 8):
                env = f'MiniGrid-DoorKey-{size}x{size}-v0'
                rr = [r for r in rows if r['env_id'] == env and r['eval_split'] == 'final_test']
                assert len(rr) == 100
                assert math.isclose(mean(int(r['success']) for r in rr), summary['final_evaluation'][env]['success_rate'])
            result[method].append({'summary': summary, 'curve': curve, 'rows': rows})
    return result


RUNS = load_data()


def svg_text(x, y, value, size=18, color=INK, weight='normal', anchor='start'):
    return f'<text x="{x}" y="{y}" font-family="Arial, DejaVu Sans, sans-serif" font-size="{size}" fill="{color}" font-weight="{weight}" text-anchor="{anchor}">{html.escape(str(value))}</text>'


def svg_rect(x, y, width, height, fill, stroke='none', radius=0):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" fill="{fill}" stroke="{stroke}"/>'


def svg_line(x1, y1, x2, y2, color=GRAY, width=1, dash=''):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}" stroke-dasharray="{dash}"/>'


def rasterize(svg, png, scale=2):
    cairo = C.CDLL('libcairo.so.2')
    rsvg = C.CDLL('librsvg-2.so.2')
    gobj = C.CDLL('libgobject-2.0.so.0')
    def sig(lib, name, args, result):
        fn = getattr(lib, name); fn.argtypes = args; fn.restype = result; return fn
    ptr, dbl, integer = C.c_void_p, C.c_double, C.c_int
    surface_new = sig(cairo, 'cairo_image_surface_create', [integer, integer, integer], ptr)
    create = sig(cairo, 'cairo_create', [ptr], ptr)
    scaling = sig(cairo, 'cairo_scale', [ptr, dbl, dbl], None)
    save = sig(cairo, 'cairo_surface_write_to_png', [ptr, C.c_char_p], integer)
    destroy = sig(cairo, 'cairo_destroy', [ptr], None)
    finish = sig(cairo, 'cairo_surface_destroy', [ptr], None)
    load = sig(rsvg, 'rsvg_handle_new_from_data', [C.c_char_p, C.c_size_t, ptr], ptr)
    draw = sig(rsvg, 'rsvg_handle_render_cairo', [ptr, ptr], integer)
    unref = sig(gobj, 'g_object_unref', [ptr], None)
    raw = Path(svg).read_bytes(); root = E.fromstring(raw)
    width, height = float(root.get('width')), float(root.get('height'))
    surface = surface_new(0, round(width * scale), round(height * scale)); context = create(surface)
    scaling(context, scale, scale)
    handle = load(raw, len(raw), None)
    if not handle or not draw(handle, context): raise RuntimeError('SVG render failed')
    assert save(surface, str(png).encode()) == 0
    unref(handle); destroy(context); finish(surface)


def save_svg(name, width, height, content):
    path = ASSETS / f'{name}.svg'
    path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="white"/>{content}</svg>', encoding='utf-8')
    rasterize(path, path.with_suffix('.png'))
    return path.with_suffix('.png')


def curve_panel(x, y, width, height, methods, individual=False, label_size=17):
    left, right, top, bottom = x + 53, x + width - 14, y + 30, y + height - 46
    px = lambda step: left + step / 1_000_000 * (right - left)
    py = lambda rate: bottom - rate / 100 * (bottom - top)
    parts = [svg_text(x + 4, y + 17, '6×6 development success (%)', label_size, weight='bold')]
    for value in (0, 20, 40, 60, 80, 100):
        parts += [svg_line(left, py(value), right, py(value), '#dfe5ec'), svg_text(left - 9, py(value) + 5, value, label_size - 2, anchor='end')]
    for step in (0, 250000, 500000, 750000, 1000000):
        parts += [svg_text(px(step), bottom + 23, f'{step / 1000000:g}', label_size - 2, anchor='middle')]
    parts += [svg_line(left, bottom, right, bottom), svg_text((left + right) / 2, y + height - 2, 'Training transitions (millions)', label_size - 1, anchor='middle')]
    for method in methods:
        color = BLUE if method == 'baseline' else ORANGE
        curves = [[float(r['success_rate']) * 100 for r in run['curve']] for run in RUNS[method]]
        steps = [int(r['checkpoint_step']) for r in RUNS[method][0]['curve']]
        avg = [mean(values) for values in zip(*curves)]
        sd = [stdev(values) for values in zip(*curves)]
        upper = [(px(t), py(min(100, m + s))) for t, m, s in zip(steps, avg, sd)]
        lower = [(px(t), py(max(0, m - s))) for t, m, s in zip(steps, avg, sd)]
        points = ' '.join(f'{xx:.2f},{yy:.2f}' for xx, yy in upper + lower[::-1])
        parts.append(f'<polygon points="{points}" fill="{color}" opacity="0.15"/>')
        if individual:
            for index, values in enumerate(curves):
                pts = ' '.join(f'{px(t):.2f},{py(v):.2f}' for t, v in zip(steps, values))
                parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.4" opacity="0.45" stroke-dasharray="{["3,3","7,3","1,3"][index]}"/>')
        pts = ' '.join(f'{px(t):.2f},{py(v):.2f}' for t, v in zip(steps, avg))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="3"/>')
    return ''.join(parts)


def make_figures():
    body = curve_panel(0, 4, 600, 290, ['baseline'], True, 20)
    body += svg_text(65, 322, 'Solid: mean  •  thin: seeds 0–2  •  band: ±1 sample SD', 17, GRAY)
    save_svg('baseline_learning_curve', 610, 335, body)
    body = curve_panel(0, 4, 650, 270, ['baseline', 'recurrent'], False, 19)
    body += svg_line(72, 296, 105, 296, BLUE, 4) + svg_text(114, 302, 'CNN/PPO', 18)
    body += svg_line(280, 296, 313, 296, ORANGE, 4) + svg_text(322, 302, 'PPO-LSTM', 18)
    body += svg_text(75, 330, 'Band: ±1 sample SD across 3 training seeds', 17, GRAY)
    x0, y0, w, h = 705, 55, 300, 195
    body += svg_text(691, 22, 'Final success (%)', 19, weight='bold')
    for v in (0, 50, 100):
        yy = y0 + h * (1 - v / 110)
        body += svg_line(x0, yy, x0 + w, yy, '#dfe5ec') + svg_text(x0 - 8, yy + 5, v, 16, anchor='end')
    for ei, size in enumerate((6, 8)):
        for mi, method in enumerate(('baseline', 'recurrent')):
            values = [run['summary']['final_evaluation'][f'MiniGrid-DoorKey-{size}x{size}-v0']['success_rate'] * 100 for run in RUNS[method]]
            m, s = mean(values), stdev(values); xx = x0 + 50 + ei * 155 + mi * 47; yy = y0 + h * (1 - m / 110)
            color = BLUE if mi == 0 else ORANGE
            body += svg_rect(xx - 17, yy, 34, y0 + h - yy, color)
            lo, hi = y0 + h * (1 - (m - s) / 110), y0 + h * (1 - (m + s) / 110)
            body += svg_line(xx, lo, xx, hi, INK, 1.4) + svg_line(xx - 5, hi, xx + 5, hi, INK, 1.4) + svg_line(xx - 5, lo, xx + 5, lo, INK, 1.4)
            for j, v in enumerate(values):
                body += f'<circle cx="{xx + (j - 1) * 7}" cy="{y0 + h * (1 - v / 110)}" r="3.5" fill="white" stroke="{INK}"/>'
        body += svg_text(x0 + 74 + ei * 155, y0 + h + 25, f'{size}×{size}', 18, anchor='middle')
    body += svg_text(705, 302, 'Dots: individual seeds', 17, GRAY) + svg_text(705, 327, 'Whiskers: ±1 sample SD', 17, GRAY)
    save_svg('primary_comparison', 1040, 345, body)
    # A schematic, explicitly not a model rollout or an observed evaluation map.
    body = svg_text(18, 28, 'DoorKey 6×6: task schematic', 24, weight='bold')
    ox, oy, cell = 20, 55, 49
    for yy in range(6):
        for xx in range(6):
            wall = xx in (0, 5) or yy in (0, 5) or (xx == 3 and yy != 2)
            body += svg_rect(ox + xx * cell, oy + yy * cell, cell - 1, cell - 1, '#697585' if wall else '#eef2f6')
    body += svg_rect(ox + 3 * cell + 4, oy + 2 * cell + 4, cell - 9, cell - 9, '#d6aa29', '#7f6000')
    body += svg_text(ox + 3.5 * cell, oy + 2.65 * cell, 'D', 25, '#332600', 'bold', 'middle')
    body += svg_text(ox + 1.5 * cell, oy + 1.67 * cell, 'K', 30, '#b08b0d', 'bold', 'middle')
    body += svg_rect(ox + 4 * cell + 3, oy + 4 * cell + 3, cell - 7, cell - 7, '#2f9e64')
    body += svg_text(ox + 4.5 * cell, oy + 4.67 * cell, 'G', 28, 'white', 'bold', 'middle')
    ax, ay = ox + 1.5 * cell, oy + 3.5 * cell
    body += f'<polygon points="{ax-14},{ay+14} {ax+14},{ay+14} {ax},{ay-15}" fill="#d54147"/>'
    for y, label, col in [(103, 'K  Pick up key', '#a87e0b'), (161, 'D  Unlock door', '#a87e0b'), (219, 'G  Reach goal', '#268553')]:
        body += svg_text(335, y, label, 21, col, 'bold')
    body += svg_text(335, 282, '▲ Agent', 20, '#d54147')
    body += svg_text(18, 380, 'Full map shown for explanation; policy sees only a local 7×7 view.', 16, GRAY)
    save_svg('doorkey_task_schematic', 550, 400, body)


def el(ns, name, attrs=None, text=None):
    e = E.Element(f'{{{ns}}}{name}', attrs or {})
    if text is not None: e.text = str(text)
    return e


def wattrs(**kw): return {f'{{{W}}}{k}': str(v) for k, v in kw.items()}


def wp(text='', style=None, size=11, bold=False, color='182A40', before=0, after=5, pagebreak=False, keep=False):
    p = el(W, 'p'); prop = el(W, 'pPr'); p.append(prop)
    if style: prop.append(el(W, 'pStyle', wattrs(val=style)))
    if pagebreak: prop.append(el(W, 'pageBreakBefore'))
    if keep: prop.append(el(W, 'keepNext'))
    prop.append(el(W, 'spacing', wattrs(before=before * 20, after=after * 20, line=240, lineRule='auto')))
    if text:
        r = el(W, 'r'); rp = el(W, 'rPr')
        rp.append(el(W, 'rFonts', wattrs(ascii='Calibri', hAnsi='Calibri')))
        rp.append(el(W, 'sz', wattrs(val=int(size * 2)))); rp.append(el(W, 'color', wattrs(val=color)))
        if bold: rp.append(el(W, 'b'))
        r.append(rp)
        for i, line in enumerate(text.split('\n')):
            if i: r.append(el(W, 'br'))
            t = el(W, 't', text=line);t.set('{http://www.w3.org/XML/1998/namespace}space','preserve');r.append(t)
        p.append(r)
    return p


def heading(text, level=1, pagebreak=False):
    return wp(text, f'Heading{level}', size=16 if level == 1 else 12, bold=True, color='2E74B5', before=8, after=7, pagebreak=pagebreak, keep=True)


def table(headers, rows, widths, bold_cells=()):
    t = el(W, 'tbl');pr = el(W, 'tblPr');t.append(pr)
    pr.extend([el(W,'tblStyle',wattrs(val='TableGrid')),el(W,'tblW',wattrs(w=9360,type='dxa')),el(W,'tblLayout',wattrs(type='fixed'))])
    borders=el(W,'tblBorders')
    for side in ['top','left','bottom','right','insideH','insideV']: borders.append(el(W,side,wattrs(val='single',sz=4,color='B9C6D3')))
    pr.append(borders);grid=el(W,'tblGrid');t.append(grid)
    for width in widths:grid.append(el(W,'gridCol',wattrs(w=width)))
    for ri, row in enumerate([headers,*rows]):
        tr=el(W,'tr');trpr=el(W,'trPr');trpr.append(el(W,'cantSplit'));tr.append(trpr)
        if ri==0:trpr.append(el(W,'tblHeader'))
        for ci,(text,width) in enumerate(zip(row,widths)):
            tc=el(W,'tc');tcpr=el(W,'tcPr');tc.append(tcpr)
            tcpr.append(el(W,'tcW',wattrs(w=width,type='dxa')))
            if ri==0:tcpr.append(el(W,'shd',wattrs(fill='E8EEF5',val='clear')))
            margins=el(W,'tcMar')
            for side,v in [('top',65),('bottom',65),('left',85),('right',85)]:margins.append(el(W,side,wattrs(w=v,type='dxa')))
            tcpr.append(margins);tc.append(wp(str(text),size=9.5,bold=ri==0 or (ri-1,ci) in bold_cells,after=0))
            tr.append(tc)
        t.append(tr)
    return t


def picture_paragraph(rid, width_inches, height_inches, name, doc_id=1):
    p=wp(after=3);r=el(W,'r');p.append(r);drawing=el(W,'drawing');r.append(drawing)
    inline=el(WP,'inline',{'distT':'0','distB':'0','distL':'0','distR':'0'});drawing.append(inline)
    cx,cy=str(round(width_inches*914400)),str(round(height_inches*914400))
    inline.extend([el(WP,'extent',{'cx':cx,'cy':cy}),el(WP,'docPr',{'id':str(doc_id),'name':name,'descr':'Recomputed from six macOS primary experiment CSVs; mean and sample SD across training seeds.'})])
    graphic=el(A,'graphic');gd=el(A,'graphicData',{'uri':PIC});graphic.append(gd);inline.append(graphic)
    pic=el(PIC,'pic');gd.append(pic);nv=el(PIC,'nvPicPr');nv.extend([el(PIC,'cNvPr',{'id':'0','name':name}),el(PIC,'cNvPicPr')]);pic.append(nv)
    fill=el(PIC,'blipFill');fill.append(el(A,'blip',{f'{{{R}}}embed':rid}));stretch=el(A,'stretch');stretch.append(el(A,'fillRect'));fill.append(stretch);pic.append(fill)
    sp=el(PIC,'spPr');xf=el(A,'xfrm');xf.extend([el(A,'off',{'x':'0','y':'0'}),el(A,'ext',{'cx':cx,'cy':cy})]);sp.append(xf)
    geo=el(A,'prstGeom',{'prst':'rect'});geo.append(el(A,'avLst'));sp.append(geo);pic.append(sp)
    return p


def document_sections():
    s3=[heading('3. Proposed modification',pagebreak=True),
        wp('We test whether recurrent memory improves final DoorKey 6×6 success under partial observability. The baseline selects actions from the current 7×7×3 symbolic view. Our primary modification inserts separate, single-layer LSTMs with 128 hidden units into the actor and critic after the shared CNN. The actor can therefore condition its action on earlier observations, including information that is no longer visible. This is a hypothesis about useful history, not a claim that the policy learns an explicit map.'),
        wp('The CNN, 128-dimensional feature vector, two 64-unit actor/critic MLP layers, seven actions, sparse reward, training environment and PPO hyperparameters remain fixed. Each method receives exactly 1,000,000 transitions per seed. Recurrent state is carried within an episode, including across rollout boundaries, and reset at episode boundaries. Evaluation has its own state and preserves the training random-number generators. SB3-Contrib supplies the recurrent buffer and padded-sequence updates; our wrapper shortens only the final rollout to 576 steps.'),
        wp('The implementation uses src/algorithms/recurrent_ppo.py and configs/ppo_recurrent.json. Its 431,288 parameters exceed the baseline’s 167,096, so we also examine a parameter-matched control and a frozen-policy diagnostic that clears memory at every step. Curriculum training, one-hot encoding and alternative inference rules are separate extensions, not part of this primary comparison.'),
        wp('In these extensions, the curriculum trains only on 6×6 for 500,000 steps, then samples 6×6 or 7×7 with equal probability at episode reset. One-hot encoding replaces integer category IDs with 20 binary channels, avoiding an imposed numeric ordering. At inference, sampling can escape repeated greedy actions. An optional breadth-first planner searches only visible traversable cells when the goal is visible, including turns in the route; the recurrent policy continues updating its state while planned actions execute.'),
        heading('3.1 Implementation difference',2),
        table(['Component','CNN/PPO baseline','Primary PPO-LSTM'],[
            ['Policy input','Current local observation','Same observation + recurrent state'],
            ['Temporal module','None','Independent actor/critic LSTMs; 128 units each'],
            ['Optimization','SB3 PPO; shuffled transitions','SB3-Contrib RecurrentPPO; contiguous padded sequences'],
            ['Shared settings','CNN; 64–64 MLP heads; original reward; 1M steps','Identical settings; state reset between episodes'],
        ],[1800,3600,3960])]
    s5=[heading('5. Results',pagebreak=True),
        wp('The primary macOS comparison uses training seeds 0, 1 and 2 and the final model after its last update. Each model is tested greedily on 100 fixed episodes per size (seeds 2,000,000–2,000,099): 600 final episodes per method. Values below are means ± sample SD across three training seeds; SD is not a confidence interval. PPO-LSTM improves the primary 6×6 success rate by 8.67 percentage points.'),
        table(['Method','6×6 success (%)','8×8 success (%)','6×6 return','8×8 return'],[
            ['CNN/PPO','90.67 ± 8.08','48.33 ± 8.50','0.8786 ± 0.0783','0.4714 ± 0.0835'],
            ['PPO-LSTM','99.33 ± 1.15','54.67 ± 39.58','0.9578 ± 0.0129','0.5277 ± 0.3818'],
        ],[1500,1950,1950,1980,1980],bold_cells={(1,1)}),
        picture_paragraph('rIdSelectedFigure',6.5,6.5*345/1040,'Primary learning curves and final success'),
        wp('Figure 1. Left: 100 fixed 6×6 development episodes every 50,000 transitions, including step 0; lines are three-seed means and bands are ±1 sample SD, clipped to 0–100%. Right: final greedy evaluation; bars are means, dots are seeds and whiskers are ±1 sample SD. Both methods train only on 6×6 for 1M transitions per seed.',size=9,after=6),
        table(['Method / seed','Success %\n6×6 / 8×8','Dev. AUC','First ≥80%\n(steps)','Median success\nsteps: 6×6 / 8×8'],[
            ['PPO / 0','98 / 42','0.81025','150,000','12 / 17'],
            ['PPO / 1','92 / 45','0.56725','350,000','12 / 18'],
            ['PPO / 2','82 / 58','0.85175','150,000','12 / 16'],
            ['LSTM / 0','100 / 76','0.61050','400,000','13 / 18'],
            ['LSTM / 1','98 / 79','0.56250','450,000','12.5 / 20'],
            ['LSTM / 2','100 / 9','0.75225','300,000','13 / 20'],
        ],[1600,1800,1400,1900,2660]),
        wp('AUC is the trapezoidal area under development success divided by 1M steps. Step counts at ≥80% use the first scheduled crossing. Successful-episode medians exclude failures. Raw rows and run IDs: docs/results/raw/memory_primary/{baseline,recurrent}_seed{0,1,2}_1000000/.',size=9,after=0),
        heading('5.1 Learning, controls and exploratory extensions',2,pagebreak=True),
        wp('Higher final 6×6 success does not imply faster learning. Mean AUC falls from 0.7431 ± 0.1537 to 0.6418 ± 0.0987. Mean training time rises from 12.47 ± 0.03 to 38.93 ± 0.47 minutes (3.12×); complete workflow time is 13.31 ± 0.31 versus 40.28 ± 0.63 minutes. These are same-host observations, not a dedicated speed benchmark. On 8×8, paired success differences are +34, +34 and −49 percentage points. The mean gain of 6.33 points therefore does not establish reliable transfer.'),
        table(['Supporting comparison','6×6 success (%)','8×8 success (%)','Test pool'],[
            ['Four-frame PPO','64.33 ± 55.72','30.00 ± 30.51','2,000,000 series'],
            ['LSTM: clear state each step','71.33 ± 10.41','18.33 ± 16.04','2,000,000 series'],
            ['Capacity-matched PPO','83.67 ± 6.43','19.33 ± 8.50','6,000,000 series'],
            ['LSTM: mixed 6×6/7×7 from start','10.33 ± 9.07','1.33 ± 2.31','6,000,000 series'],
            ['LSTM: staged 6×6 → mixed','97.67 ± 1.53','91.67 ± 5.51','6,000,000 series'],
        ],[3100,2000,2000,2260]),
        wp('Each supporting cell averages three seeds and 100 episodes per seed. Clearing state reduces the original LSTM’s 8×8 result from 54.67% to 18.33%, showing that its behavior depends on history. On the separate 6,000,000-series pool, fixed-size PPO and LSTM score 48.00% and 58.00% on 8×8. Capacity matching alone is insufficient, whereas delaying 6×6/7×7 mixing until 500,000 steps improves transfer. Comparisons must stay within each map pool.'),
        wp('A later common holdout compares five methods (three seeds; 100 episodes per size per seed). Its 8×8 means are 42.33% for PPO, 60.67% for PPO with curriculum, 55.33% for fixed-size LSTM, 88.67% for curriculum LSTM and 92.00% for curriculum LSTM with one-hot observations. The encoding expands object, color and state into 20 channels. Its +3.33-point holdout gain is uneven: seed 1 falls from 98% to 81%.'),
        table(['Final one-hot curriculum models','6×6 success (%)','8×8 success (%)'],[
            ['Greedy inference','97.20 ± 4.21','91.20 ± 7.91'],
            ['Policy sampling','99.47 ± 0.77','99.13 ± 0.63'],
            ['Sampling + local planning','100.00 ± 0.00','99.90 ± 0.15'],
        ],[4200,2580,2580]),
        wp('The final extension uses five training seeds (0–4), 100 maps on 6×6 and 200 new maps on 8×8. Sampling uses three action-seed repeats per map, all counted, then averages equally across training seeds. Pure sampling solves 2,974/3,000 8×8 episodes; local planning raises this to 2,997/3,000. The planner follows visible traversable cells while LSTM state continues to advance. Its score is a hybrid-system result, not the effect of adding memory alone.'),
        wp('Extension results: docs/EXPERIMENT_HISTORY.md and docs/results/summary/{next_experiments,high_score}/REPORT.md. Their raw follow-up files and checkpoints are distributed separately through the repository’s experiment-data-20261119 release.',size=9,after=0)]
    s6=[heading('6. Failure analysis and limitations',pagebreak=True),
        wp('We distinguish observed failures from possible causes. The first two examples concern the primary models; the third concerns the curriculum extension.'),
        table(['Failure mode','Evidence / example','Likely cause (hypothesis)','Next diagnostic'],[
            ['Key or door stage failure','Primary 8×8 seed 0: no-key failures fall from 18 to 5; key-without-door failures fall from 12 to 5.','Limited observation history may hinder execution of the key–door sequence.','Pair identical maps and replay key acquisition and unlocking separately.'],
            ['Door opened, goal not reached','Primary LSTM seed 2 opens the door in 83/100 8×8 episodes but succeeds in 9. Map 2000000: opens at step 6, then repeatedly turns.','Greedy action repetition or poor navigation after unlocking; memory alone is insufficient.','Compare normal, reset-state and sampled inference on the same checkpoint and maps.'],
            ['Persistent ineffective actions','Curriculum: 30/32 replayed failures stay in one cell for the last 100 steps; 9/18 post-door failures repeatedly move into a wall.','A high-probability ineffective action can sustain a loop despite visible task information.','Measure invalid actions and test local masking; track rescued and newly failed episodes.'],
        ],[1550,2900,2450,2460]),
        wp('The modification shifts failures: on 8×8, LSTM rescues 37, 38 and 5 baseline failures but loses 3, 4 and 54 successes for seeds 0–2. In the curriculum diagnostic, action masking reduces stagnant timeouts from 33 to 7 but increases alternating-turn timeouts from 6 to 7, failing the full selection rule. These outcomes motivate the separate sampling and planning tests.'),
        wp('Only three independent seeds support the primary comparison; repeated maps and checkpoints are not extra training replicates. LSTM has 2.58× as many parameters, so memory, capacity and optimization are not fully isolated. Resetting memory tests history dependence, not what is stored. Successful-episode lengths also compare different subsets unless episodes are paired.'),
        wp('Windows, WSL and macOS runs remain separate cohorts; the historical Windows baseline (65.33% on 6×6; 28.33% on 8×8) is not pooled with this comparison. Later tests change maps or inference rules. In the final extension, 91–100 of 100 6×6 test layouts per seed also occur in training, making 6×6 a familiar-size check. Zero-shot claims concern untrained 8×8 maps, not other tasks or real robots.'),
        wp('Replay evidence: docs/EXPERIMENT_HISTORY.md and docs/LIMITATIONS_AND_IMPROVEMENT_PLAN.md. Replaying trajectories requires the separately shared checkpoints.',size=9)]
    s7=[heading('7. Conclusion'),
        wp('Across three million-step runs per method, PPO-LSTM raises 6×6 success from 90.67% ± 8.08 to 99.33% ± 1.15, supporting the primary memory hypothesis. Learning is slower and training takes 3.12× longer, while 8×8 transfer remains seed-sensitive at 54.67% ± 39.58. Separate curriculum and one-hot extensions reach 99.13% ± 0.63 on 8×8 with sampling, or 99.90% ± 0.15 with local planning; these are distinct methods. The next step is to test the primary memory benefit and transfer variability with more independent training seeds under the same frozen evaluation protocol.')]
    return s3,s5,s6,s7


def preserve_root_serialization(original, root):
    # Keep original namespace declarations (including mc:Ignorable prefixes).
    for prefix, uri in re.findall(r'xmlns(?::([\w]+))?="([^"]+)"',original.decode().split('>',2)[1]):
        if prefix: E.register_namespace(prefix,uri)
    raw=E.tostring(root,encoding='unicode')
    original_tag=re.search(r'<(?:w:document|p:sld)\b[^>]*>',original.decode()).group()
    serialized_tag=re.search(r'<(?:w:document|p:sld)\b[^>]*>',raw).group()
    present=set(re.findall(r'(xmlns(?::\w+)?)=',original_tag))
    extra=[f'{k}="{v}"' for k,v in re.findall(r'(xmlns(?::\w+)?)="([^"]+)"',serialized_tag) if k not in present]
    original_tag=original_tag[:-1]+(' '+' '.join(extra) if extra else '')+'>'
    raw=re.sub(r'<(?:w:document|p:sld)\b[^>]*>',lambda m:original_tag,raw,count=1)
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'+raw).encode()


def make_report():
    src=OUT/'AIAA4220_Written_Report_Template.docx'
    with ZipFile(src) as z: files={n:z.read(n) for n in z.namelist()}
    root=E.fromstring(files['word/document.xml']);body=root.find('w:body',NS);original=list(body)
    # Retain headings/field labels outside requested sections, clear answer fields.
    s3,s5,s6,s7=document_sections()
    new=[deepcopy(original[0]),deepcopy(original[1]),wp()]
    meta=deepcopy(original[4])
    for row in meta.findall('w:tr',NS):
        cells=row.findall('w:tc',NS)
        for c in cells[1:]:
            for child in list(c):
                if child.tag!=f'{{{W}}}tcPr':c.remove(child)
            c.append(wp())
    new.extend([meta,heading('Abstract'),wp(),heading('1. Problem and hypothesis'),wp(),heading('2. Baseline reproduction'),heading('2.1 Baseline method',2),wp(),heading('2.2 Reproduction setup and sanity checks',2)])
    setup=deepcopy(original[23])
    for row in setup.findall('w:tr',NS)[1:]:
        c=row.findall('w:tc',NS)[1]
        for child in list(c):
            if child.tag!=f'{{{W}}}tcPr':c.remove(child)
        c.append(wp())
    new.extend([setup,heading('2.3 Reproduction result',2),wp(),*s3,heading('4. Experimental protocol'),wp(),*s5,*s6,*s7,heading('References',pagebreak=True),wp(),heading('Appendix A. Team contribution and AI-use disclosure')])
    contrib=deepcopy(original[60])
    for row in contrib.findall('w:tr',NS)[1:]:
        for c in row.findall('w:tc',NS):
            for child in list(c):
                if child.tag!=f'{{{W}}}tcPr':c.remove(child)
            c.append(wp())
    new.extend([contrib,heading('Generative-AI use',2),wp(),heading('Repository and result verification',2),wp(),deepcopy(original[-1])])
    for child in list(body):body.remove(child)
    body.extend(new)
    files['word/document.xml']=preserve_root_serialization(files['word/document.xml'],root)
    relationships=E.fromstring(files['word/_rels/document.xml.rels'])
    relationships.append(el(REL,'Relationship',{'Id':'rIdSelectedFigure','Type':R+'/image','Target':'media/primary_comparison.png'}))
    files['word/_rels/document.xml.rels']=E.tostring(relationships,encoding='utf-8',xml_declaration=True)
    files['word/media/primary_comparison.png']=(ASSETS/'primary_comparison.png').read_bytes()
    content=E.fromstring(files['[Content_Types].xml'])
    if not any(e.get('Extension')=='png' for e in content):content.append(el(CT,'Default',{'Extension':'png','ContentType':'image/png'}))
    files['[Content_Types].xml']=E.tostring(content,encoding='utf-8',xml_declaration=True)
    with ZipFile(REPORT,'w',ZIP_DEFLATED) as z:
        for name,data in files.items():z.writestr(name,data)
    return new


def ppt_textbox(identifier, name, x, y, width, height, lines, size=16, color=INK, bold=False, fill=None, align='l'):
    sp=el(P,'sp');nv=el(P,'nvSpPr');sp.append(nv)
    nv.extend([el(P,'cNvPr',{'id':str(identifier),'name':name}),el(P,'cNvSpPr',{'txBox':'1'}),el(P,'nvPr')])
    pr=el(P,'spPr');sp.append(pr);xf=el(A,'xfrm')
    xf.extend([el(A,'off',{'x':str(round(x*914400)),'y':str(round(y*914400))}),el(A,'ext',{'cx':str(round(width*914400)),'cy':str(round(height*914400))})]);pr.append(xf)
    geo=el(A,'prstGeom',{'prst':'rect'});geo.append(el(A,'avLst'));pr.append(geo)
    if fill:
        f=el(A,'solidFill');f.append(el(A,'srgbClr',{'val':fill.lstrip('#')}));pr.append(f)
    else:pr.append(el(A,'noFill'))
    ln=el(A,'ln');ln.append(el(A,'noFill'));pr.append(ln)
    body=el(P,'txBody');sp.append(body)
    bp=el(A,'bodyPr',{'wrap':'square','lIns':'0','rIns':'0','tIns':'0','bIns':'0','anchor':'t'});bp.append(el(A,'noAutofit'));body.append(bp);body.append(el(A,'lstStyle'))
    if isinstance(lines,str):lines=lines.split('\n')
    for value in lines:
        p=el(A,'p');pp=el(A,'pPr',{'algn':align,'marL':'0','indent':'0'})
        spacing=el(A,'lnSpc');spacing.append(el(A,'spcPct',{'val':'110000'}));pp.append(spacing)
        pp.append(el(A,'buNone'));p.append(pp)
        r=el(A,'r');rp=el(A,'rPr',{'lang':'en-US','sz':str(round(size*100)),'b':'1' if bold else '0'})
        f=el(A,'solidFill');f.append(el(A,'srgbClr',{'val':color.lstrip('#')}));rp.append(f)
        rp.append(el(A,'latin',{'typeface':'Arial'}));r.append(rp);r.append(el(A,'t',text=value));p.append(r);body.append(p)
    return sp


def ppt_image(identifier,name,rid,x,y,width,height):
    pic=el(P,'pic');nv=el(P,'nvPicPr');pic.append(nv)
    nv.extend([el(P,'cNvPr',{'id':str(identifier),'name':name,'descr':name}),el(P,'cNvPicPr'),el(P,'nvPr')])
    fill=el(P,'blipFill');fill.append(el(A,'blip',{f'{{{R}}}embed':rid}));stretch=el(A,'stretch');stretch.append(el(A,'fillRect'));fill.append(stretch);pic.append(fill)
    pr=el(P,'spPr');xf=el(A,'xfrm');xf.extend([el(A,'off',{'x':str(round(x*914400)),'y':str(round(y*914400))}),el(A,'ext',{'cx':str(round(width*914400)),'cy':str(round(height*914400))})]);pr.append(xf)
    geom=el(A,'prstGeom',{'prst':'rect'});geom.append(el(A,'avLst'));pr.append(geom);pic.append(pr)
    return pic


SLIDE_NOTES={
    3: 'Suggested speaking time: 30 seconds. MiniGrid-DoorKey-6x6-v0 is the training task; MiniGrid-DoorKey-8x8-v0 is evaluation only. The input is the ImgObsWrapper 7x7x3 symbolic observation (object, color, state), not RGB pixels or the full map. Seven actions: left, right, forward, pickup, drop, toggle, done. Reaching the goal gives reward 1 - 0.9*t/T; other steps give zero. Time limits are 360 (6x6) and 640 (8x8). The schematic illustrates the legal key-door-goal task and is not a measured model trajectory. Primary hypothesis: independent actor/critic LSTMs improve final 6x6 success at the same budget by using observation history. A non-positive paired mean difference would fail to support the outcome hypothesis; reset-each-step evaluation separately tests whether history matters. Keep later curriculum/encoding/planning extensions separate from this primary comparison. Sources: configs/ppo_baseline.json, docs/EXPERIMENT_PROTOCOL.md, src/envs.py, repos/Minigrid/minigrid/envs/doorkey.py.',
    4: 'Suggested speaking time: 1 minute. Official Farama MiniGrid SB3 tutorial: https://minigrid.farama.org/main/content/training/ . The vendored v3.1.0 reference is repos/Minigrid/docs/content/training.md. Our feature extractor is src/models/cnn.py: three 2x2 convolutions (16,32,64), ReLU, flatten and 128-unit feature layer. SB3 actor and critic each have two 64-unit MLP layers. normalize_images=False preserves symbolic integer inputs. PPO clipped objective: learning rate 3e-4, rollout 2048, batch 64, 10 epochs, gamma .99, GAE lambda .95, clip .2, entropy coefficient 0, value coefficient .5, max gradient norm .5. The actor outputs a categorical distribution over seven actions; training samples, primary evaluation is greedy. Reward 1 - .9*t/T only on goal, otherwise zero; T is 360 on 6x6 and 640 on 8x8. Six shared primary runs record macOS ARM64, 8 logical CPUs, CPU execution and one Torch thread/environment; same source commit 6a9e6000ac57e0e75fd335b7de922adc841d4548, clean tree. Versions: Python 3.11 (full snapshot in metadata), MiniGrid 3.1.0, Gymnasium 1.2.2, SB3 2.7.1, PyTorch 2.5.1, NumPy 1.26.4; recurrent comparison uses SB3-Contrib 2.7.0. Configuration: configs/ppo_baseline.json, with the actual saved config in each shared run. Handbook budget is retained. Exact-budget wrapper uses 488 full rollouts plus a final 576-step rollout; the final test follows its update. Additional step-0 evaluation and RNG isolation are bookkeeping choices, not reward/observation changes. Source attribution: Farama MiniGrid tutorial; Stable-Baselines3 PPO implementation and retained version metadata.',
    5: 'Suggested speaking time: 1 minute. Use the macOS same-host baseline cohort for comparison, not a mixture of Windows or WSL runs. Original run IDs: runs/memory_formal_20261110/baseline_seed0_1000000, baseline_seed1_1000000, baseline_seed2_1000000. Shared copies: docs/results/raw/memory_primary/baseline_seed{0,1,2}_1000000/. Figure source: each learning_curve.csv; 21 scheduled development points at 0,50k,...,1M on 100 fixed 6x6 episode seeds 1000000-1000099. Thick line = mean across three training seeds, thin lines = each seed, band = +/- one sample SD clipped to 0-100%; not a confidence interval. Final values from evaluation.csv filtered to eval_split=final_test: 100 episodes per size per training seed, episode seeds 2000000-2000099. Successes: 6x6 98,92,82; 8x8 42,45,58. Mean +/- sample SD: 90.67 +/-8.08 and 48.33 +/-8.50 percent. Sanity checks: exact 1M transitions, last rollout updated, finite changed parameters and identical checkpoint reload recorded in each summary; original timeout and reward preserved. Six primary runs share installed packages, evaluation lists and source hashes. Shared data SHA256SUMS validates 38 files. The three baseline runs provide 6900 evaluation rows including 600 final episodes. Historical Windows baseline 65.33%/28.33% differs from this same-host cohort; it is retained separately. Do not infer a specific platform cause from aggregate outcomes. There is no external official success target to reproduce; the tutorial supplies the implementation. This figure is generated from CSV, not a TensorBoard screenshot.',
}


def make_deck():
    src=OUT/'AIAA4220 Project 3 Presentation Template.pptx'
    with ZipFile(src) as z:files={n:z.read(n) for n in z.namelist()}
    for number in (3,4,5):
        path=f'ppt/slides/slide{number}.xml';original=files[path];root=E.fromstring(original);tree=root.find('p:cSld/p:spTree',NS)
        for sp in list(tree):
            ph=sp.find('p:nvSpPr/p:nvPr/p:ph',NS)
            if ph is not None and ph.get('type')=='body':tree.remove(sp)
            elif ph is not None and ph.get('type')=='title':
                title=''.join(t.text or '' for t in sp.findall('.//a:t',NS));index=list(tree).index(sp);tree.remove(sp)
                tree.insert(index,ppt_textbox(180,'Slide title',.44,.47,9.15,.48,title,26,bold=True))
        items=[];idx=200
        def text(name,x,y,w,h,lines,size=16,color=INK,bold=False,fill=None,align='l'):
            nonlocal idx
            idx+=1;items.append(ppt_textbox(idx,name,x,y,w,h,lines,size,color,bold,fill,align))
        def image(name,asset,x,y,w,h):
            nonlocal idx
            idx+=1;rid=f'rIdSelectedImage{idx}';items.append(ppt_image(idx,name,rid,x,y,w,h))
            rp=f'ppt/slides/_rels/slide{number}.xml.rels';rr=E.fromstring(files[rp]);rr.append(el(REL,'Relationship',{'Id':rid,'Type':R+'/image','Target':f'../media/{asset}.png'}));files[rp]=E.tostring(rr,encoding='utf-8',xml_declaration=True)
            files[f'ppt/media/{asset}.png']=(ASSETS/f'{asset}.png').read_bytes()
        if number==3:
            text('Task',.45,1.27,4.75,.4,'Pick up key → unlock → goal',18,bold=True,color=BLUE)
            text('Environments',.45,1.87,4.85,.68,['Train: DoorKey 6×6','Transfer: DoorKey 8×8 (test only)'],16)
            text('Observation',.45,2.64,4.85,.63,['Local 7×7×3 symbolic observation','Object • color • state'],16)
            text('Actions',.45,3.37,4.85,.65,['7 actions: turn L/R, forward,','pick up, drop, toggle, done'],15)
            image('6x6 task schematic; explanatory full map, not a rollout','doorkey_task_schematic',5.3,1.33,4.2,3.055)
            text('Hypothesis',.45,4.33,9.0,.38,'Hypothesis: recurrent history improves final 6×6 success.',17,bold=True,color=BLUE)
            text('Falsification',.45,4.83,8.9,.5,['Test: paired seeds, same 1M-step budget; no mean gain fails to support it.','Success = reach the goal before timeout. Memory reset tests history use.'],12,color=GRAY)
        elif number==4:
            pipeline=[(.45,1.35,1.65,'Local view','7×7×3'),(2.36,1.35,2.12,'Tutorial CNN','16→32→64; 128-D'),(4.74,1.35,2.10,'Actor / critic','64→64 MLPs'),(7.10,1.35,2.38,'PPO policy','7 actions + value')]
            for x,y,w,t,s in pipeline:
                text(t+' panel',x,y,w,.82,'',fill='#eef3f8')
                text(t,x+.12,y+.10,w-.24,.3,t,17,bold=True,color=BLUE)
                text(t+' detail',x+.12,y+.47,w-.24,.25,s,13)
            for x in (2.13,4.51,6.87):text('Pipeline arrow',x,1.58,.24,.35,'→',18,color=GRAY)
            text('PPO hyperparameters',.45,2.43,4.65,.32,'PPO, unchanged across methods',17,bold=True,color=BLUE)
            text('Settings',.45,2.91,4.7,.98,['lr 3×10⁻⁴ • rollout 2,048 • batch 64','10 epochs • γ=.99 • GAE λ=.95','clip=.2 • entropy coefficient=0'],14)
            text('Reward',.45,4.08,4.65,.6,['Goal reward: 1 − 0.9t/T; otherwise 0','Timeout T: 360 (6×6), 640 (8×8)'],14)
            text('Reproduction setup',5.35,2.43,4.15,.32,'Reproduction setup',17,bold=True,color=BLUE)
            text('Budget and hardware',5.35,2.91,4.15,.95,['3 seeds × 1M transitions','macOS ARM64 • CPU • 1 env / thread','Final greedy test • eval every 50k'],14)
            text('Versions',5.35,4.02,4.15,.7,['MiniGrid 3.1.0 • Gymnasium 1.2.2','SB3 2.7.1 • PyTorch 2.5.1','Exact final rollout: 576 steps'],12.5)
            text('Source',.45,4.93,9.05,.42,['Source: Farama MiniGrid SB3 tutorial (URL in notes) • recorded commit: 6a9e600','Config: configs/ppo_baseline.json • original observation/reward; normalize_images=False'],10.5,color=GRAY)
        else:
            image('Baseline development curves from raw CSV; mean, sample SD, and all seeds','baseline_learning_curve',.42,1.35,5.0,2.746)
            text('Final test heading',5.70,1.36,3.83,.34,'Final greedy test',19,bold=True,color=BLUE)
            text('Final budget',5.70,1.83,3.83,.45,'100 episodes / size / seed',13,color=GRAY)
            columns=[(5.70,1.02),(6.95,1.0),(8.13,1.15)]
            rows=[['Seed','6×6','8×8'],['0','98%','42%'],['1','92%','45%'],['2','82%','58%']]
            for ri,row in enumerate(rows):
                for (xx,ww),value in zip(columns,row):text(f'Result {ri} {xx}',xx,2.35+ri*.33,ww,.29,value,14,bold=ri==0)
            text('Mean and SD',5.70,3.86,3.87,.7,['6×6: 90.67% ± 8.08','8×8: 48.33% ± 8.50'],17,bold=True,color=BLUE)
            text('Sanity evidence',.45,4.25,4.95,.63,['Checks: exact 1M • updated final rollout','Finite weights • checkpoint reload verified'],12.5)
            text('Interpretation',5.70,4.66,3.85,.3,'Larger-map transfer remains limited.',12.5,color=GRAY)
            text('Provenance footer',.45,5.03,8.85,.38,['Raw: docs/results/raw/memory_primary/baseline_seed{0,1,2}_1000000/','Mac cohort only; Windows 65.33% / 28.33% retained separately. SD = across training seeds.'],10,color=GRAY)
        tree.extend(items)
        files[path]=preserve_root_serialization(original,root)
        notes_path=f'ppt/notesSlides/notesSlide{number}.xml';notes=E.fromstring(files[notes_path])
        for sp in notes.findall('.//p:sp',NS):
            ph=sp.find('p:nvSpPr/p:nvPr/p:ph',NS)
            if ph is not None and ph.get('type')=='body':
                body=sp.find('p:txBody',NS)
                for old in list(body):
                    if old.tag==f'{{{A}}}p':body.remove(old)
                para=el(A,'p');run=el(A,'r');run.append(el(A,'t',text=SLIDE_NOTES[number]));para.append(run);body.append(para)
        files[notes_path]=E.tostring(notes,encoding='utf-8',xml_declaration=True)
    ct=E.fromstring(files['[Content_Types].xml'])
    if not any(e.get('Extension')=='png' for e in ct):ct.append(el(CT,'Default',{'Extension':'png','ContentType':'image/png'}))
    files['[Content_Types].xml']=E.tostring(ct,encoding='utf-8',xml_declaration=True)
    with ZipFile(DECK,'w',ZIP_DEFLATED) as z:
        for name,data in files.items():z.writestr(name,data)


def preview_slides():
    """Render our explicit text/image geometry, not a PowerPoint screenshot."""
    import base64
    preview=Path('/tmp/minigrid-deliverables');preview.mkdir(exist_ok=True)
    with ZipFile(DECK) as z:
        for n in (3,4,5):
            root=E.fromstring(z.read(f'ppt/slides/slide{n}.xml'))
            relationships={r.get('Id'):r.get('Target') for r in E.fromstring(z.read(f'ppt/slides/_rels/slide{n}.xml.rels'))}
            content=svg_rect(0,0,1280,720,'white')+svg_line(52,135,1230,135,BLUE,3)
            for sp in root.findall('p:cSld/p:spTree/p:sp',NS):
                name=sp.find('p:nvSpPr/p:cNvPr',NS).get('name')
                if name.startswith('Google Shape'):continue
                xf=sp.find('p:spPr/a:xfrm',NS)
                if xf is None:continue
                off,ext=xf.find('a:off',NS),xf.find('a:ext',NS)
                x,y,w,h=[int(value)/914400*128 for value in (off.get('x'),off.get('y'),ext.get('cx'),ext.get('cy'))]
                fill=sp.find('p:spPr/a:solidFill/a:srgbClr',NS)
                if fill is not None:content+=svg_rect(x,y,w,h,'#'+fill.get('val'))
                yy=y
                for para in sp.findall('p:txBody/a:p',NS):
                    rp=para.find('a:r/a:rPr',NS);size=float(rp.get('sz','1600'))/100*128/72
                    color=rp.find('a:solidFill/a:srgbClr',NS).get('val');value=''.join(t.text or '' for t in para.findall('.//a:t',NS))
                    yy+=size*.95
                    content+=svg_text(x,yy,value,size,'#'+color,'bold' if rp.get('b')=='1' else 'normal')
                    yy+=size*.15
            for pic in root.findall('p:cSld/p:spTree/p:pic',NS):
                xf=pic.find('p:spPr/a:xfrm',NS);off,ext=xf.find('a:off',NS),xf.find('a:ext',NS)
                x,y,w,h=[int(value)/914400*128 for value in (off.get('x'),off.get('y'),ext.get('cx'),ext.get('cy'))]
                rid=pic.find('p:blipFill/a:blip',NS).get(f'{{{R}}}embed');target='ppt/'+relationships[rid].removeprefix('../')
                b64=base64.b64encode(z.read(target)).decode();content+=f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="data:image/png;base64,{b64}"/>'
            content+=svg_text(1220,695,n,17,GRAY,anchor='end')
            p=preview/f'slide{n}.svg';p.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720">{content}</svg>');rasterize(p,p.with_suffix('.png'),1)


def register_fonts():
    fc=C.CDLL('libfontconfig.so.1');fc.FcConfigAppFontAddFile.argtypes=[C.c_void_p,C.c_char_p];fc.FcConfigAppFontAddFile.restype=C.c_int
    for filename in ('arial.ttf','arialbd.ttf','calibri.ttf','calibrib.ttf'):
        path=Path('/mnt/c/Windows/Fonts')/filename
        if path.is_file():fc.FcConfigAppFontAddFile(None,str(path).encode())


def preview_report():
    """Conservative font-metric layout check; does not replace Word pagination."""
    import base64
    cairo=C.CDLL('libcairo.so.2');ptr=C.c_void_p;dbl=C.c_double
    class Extents(C.Structure):
        _fields_=[(x,dbl) for x in ('x_bearing','y_bearing','width','height','x_advance','y_advance')]
    cairo.cairo_image_surface_create.argtypes=[C.c_int,C.c_int,C.c_int];cairo.cairo_image_surface_create.restype=ptr
    cairo.cairo_create.argtypes=[ptr];cairo.cairo_create.restype=ptr
    cairo.cairo_select_font_face.argtypes=[ptr,C.c_char_p,C.c_int,C.c_int]
    cairo.cairo_set_font_size.argtypes=[ptr,dbl]
    cairo.cairo_text_extents.argtypes=[ptr,C.c_char_p,C.POINTER(Extents)]
    surface=cairo.cairo_image_surface_create(0,1,1);context=cairo.cairo_create(surface)
    def wrap(value,width,size,bold=False):
        cairo.cairo_select_font_face(context,b'Calibri',0,1 if bold else 0);cairo.cairo_set_font_size(context,size)
        def measure(s):
            extent=Extents();cairo.cairo_text_extents(context,s.encode(),C.byref(extent));return extent.x_advance
        lines=[]
        for part in value.split('\n'):
            words=part.split();line=''
            for word in words:
                proposed=(line+' '+word).strip()
                if line and measure(proposed)>width:lines.append(line);line=word
                else:line=proposed
            lines.append(line)
        return lines
    with ZipFile(REPORT) as z:
        root=E.fromstring(z.read('word/document.xml'));image64=base64.b64encode(z.read('word/media/primary_comparison.png')).decode()
    pages=[];blocks=[];y=72;page=1;page_heights=[]
    def flush():
        nonlocal blocks,y,page
        if not blocks:return
        body=''.join(blocks)+svg_text(534,757,str(page),9,GRAY,anchor='end')
        target=Path('/tmp/minigrid-deliverables')/f'report-page{page}.svg'
        target.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="612" height="792"><rect width="100%" height="100%" fill="white"/>{body}</svg>')
        rasterize(target,target.with_suffix('.png'),1.5)
        pages.append(str(target.with_suffix('.png')));page_heights.append(round(y,1));blocks=[];y=72;page+=1
    def text_line(x,baseline,text,size=11,bold=False,color=INK):
        return svg_text(x,baseline,text,size,color,'bold' if bold else 'normal').replace('Arial, DejaVu Sans, sans-serif','Calibri, DejaVu Sans, sans-serif')
    for node in root.find('w:body',NS):
        if node.tag==f'{{{W}}}sectPr':continue
        if node.tag==f'{{{W}}}p':
            if node.find('w:pPr/w:pageBreakBefore',NS) is not None:flush()
            extent=node.find('.//{'+WP+'}extent')
            if extent is not None:
                h=int(extent.get('cy'))/12700
                if y+h>720:flush()
                blocks.append(f'<image x="72" y="{y}" width="468" height="{h}" href="data:image/png;base64,{image64}"/>');y+=h+3;continue
            text=''.join(''.join(r.itertext()) for r in node.findall('.//w:t',NS))
            pp=node.find('w:pPr',NS);style=node.find('w:pPr/w:pStyle',NS)
            sty=style.get(f'{{{W}}}val') if style is not None else ''
            sr=node.find('w:r/w:rPr/w:sz',NS);size=float(sr.get(f'{{{W}}}val'))/2 if sr is not None else {'Title':28,'Subtitle':13}.get(sty,11)
            bold=node.find('w:r/w:rPr/w:b',NS) is not None or sty=='Title'
            spacing=node.find('w:pPr/w:spacing',NS)
            before=float(spacing.get(f'{{{W}}}before','0'))/20 if spacing is not None else 0
            after=float(spacing.get(f'{{{W}}}after','100'))/20 if spacing is not None else 5
            lines=wrap(text,468,size,bold);h=before+max(1,len(lines))*size*1.16+after
            if y+h>720:flush()
            y+=before
            for line in lines:blocks.append(text_line(72,y+size,line,size,bold,'#2e74b5' if sty.startswith('Heading') else INK));y+=size*1.16
            y+=after
        elif node.tag==f'{{{W}}}tbl':
            widths=[int(c.get(f'{{{W}}}w'))/20 for c in node.findall('w:tblGrid/w:gridCol',NS)]
            for ri,row in enumerate(node.findall('w:tr',NS)):
                cells=row.findall('w:tc',NS);render=[];maxh=0
                for ci,c in enumerate(cells):
                    para=c.find('w:p',NS);sz=para.find('w:r/w:rPr/w:sz',NS) if para is not None else None
                    size=float(sz.get(f'{{{W}}}val'))/2 if sz is not None else 10
                    vals=[]
                    for rr in c.findall('w:p/w:r',NS):
                        for item in rr:
                            if item.tag==f'{{{W}}}t':vals.append(item.text or '')
                            elif item.tag==f'{{{W}}}br':vals.append('\n')
                    lines=wrap(''.join(vals),widths[ci]-9,size,ri==0);rh=len(lines)*size*1.16+7
                    maxh=max(maxh,rh);render.append((lines,size))
                if y+maxh>720:flush()
                xx=72
                for ci,(lines,size) in enumerate(render):
                    blocks.append(svg_rect(xx,y,widths[ci],maxh,'#e8eef5' if ri==0 else 'white','#b9c6d3'))
                    for li,line in enumerate(lines):blocks.append(text_line(xx+4,y+4+size+li*size*1.16,line,size,ri==0))
                    xx+=widths[ci]
                y+=maxh
            y+=3
    flush()
    return {'approximate_pages':len(pages),'page_bottom_points':page_heights,'previews':pages,'renderer':'font-metric preview, not Microsoft Word'}


if __name__=='__main__':
    register_fonts()
    make_figures()
    make_report()
    make_deck()
    preview_slides()
    print(json.dumps(preview_report(),indent=2))
