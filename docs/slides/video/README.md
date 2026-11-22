# Presentation intro video

60-second ASCII-terminal explainer played before the slides (Chinese captions, no voice-over,
synthesized 8-bit music and sound effects). Each improvement opens with a module card (the problem
it targets and a diff of what changed), and a module stack under the header shows what has been
added so far. Output: `artifacts/videos/explainer_zh.mp4` (ignored by Git).

## Rebuild

```bash
# 1. replay the shown episodes from saved checkpoints (project environment)
python docs/slides/video/export_video_traces.py
# 2. render (needs ffmpeg and a Python with numpy + skia-python)
python docs/slides/video/ascii_explainer.py            # full video
python docs/slides/video/ascii_explainer.py --stills   # key frames only
```

`export_video_traces.py` picks every clip by a fixed rule and checks the replay against the saved
evaluation CSV (the 7x7 curriculum clip has no saved test list and is marked as an illustration).
`artifacts/videos/traces/manifest.json` records checkpoint hashes, map seeds and selection rules.

## Where the on-screen numbers come from

| Numbers | Source |
|---|---|
| 6x6 91% → 99%, 8x8 48%, LSTM 8x8 per seed 76/79/9, memory wiped 18% | `runs/memory_formal_20261110/comparison/` (3 seeds, same machine) |
| mixed sizes from step 0 → 6x6 10% | `runs/followup_formal_20261110/analysis/aggregate.csv` |
| 8x8 CNN 42.3, CNN+curriculum 60.7, LSTM 55.3, LSTM+curriculum 88.7, +one-hot 92.0, seed 1 98 → 81 | `docs/results/summary/next_experiments/REPORT.md` (same held-out maps) |
| greedy 91.2, sampled 99.1, +planner 99.9, greedy per seed 98/85/96.5/80.5/96 | `docs/results/summary/high_score/REPORT.md` (5 seeds × 200 maps) |
| LSTM ≈ 40 min vs CNN ≈ 13 min per run | training-audit table in `next_experiments/REPORT.md` |

Numbers are only compared within the same evaluation set; sampling and the planner are labelled
as test-time changes. Earlier design drafts (`make_intro_video.py`, `style_sample.py`,
`ascii_sample.py`) are kept because the explainer reuses their trace parsing and ASCII renderer.
