# Results

- `raw/`: per-episode and per-checkpoint results exported by evaluation scripts.
- `summary/`: derived tables regenerated from raw results.
- `figures/`: plots regenerated from scripts.

Raw results should be machine-readable CSV or JSON. Keep the Git commit, configuration hash, package versions, hardware, method, and seed in the result metadata.

Generated results are kept locally and excluded from normal Git commits by the
root `.gitignore`, as are run logs, model checkpoints, figures, and videos in
`runs/` and `artifacts/`. README files and `.gitkeep` placeholders remain tracked.
Keep these local outputs for analysis and the course submission; pushing code
does not back them up or share them with teammates. Share the required result
files separately when preparing the submission.

The [shared data guide](raw/memory_primary/README.md) links the six primary
run CSVs tracked in Git and the release attachments with final checkpoints.

The checked three-seed baseline metrics and analysis are recorded in
[`docs/ENVIRONMENT_VALIDATION.md`](../ENVIRONMENT_VALIDATION.md#three-seed-baseline-results).
Run identifiers and Git-state provenance are recorded in
[`docs/REPRODUCIBILITY.md`](../REPRODUCIBILITY.md#formal-baseline-run-provenance).
The original data remain under the three listed `runs/` directories. Three-seed
memory-suite aggregation is available through `python analyze.py memory
--suite-dir runs/memory_formal`; the single-seed comparison command is below.

## Current Linux/WSL seed-1 example

See the [seed-1 baseline versus LSTM report](summary/seed1_comparison/REPORT.md).
It includes complete curves, final 6x6/8x8 metrics, paired episode outcomes,
late-training stability and computation costs, with explicit single-seed limits.

Regenerate its data and figures from the repository root:

```bash
python analyze.py --baseline runs/ppo_20261111T171514113271Z_seed1 --recurrent runs/ppo_lstm_20261111T174334863441Z_seed1
```

The default output root is `docs/results/`. The command writes copies of the
original records plus a hash manifest under
`raw/seed1_comparison/`, numeric tables under `summary/seed1_comparison/`, and
PNG/SVG figures under `figures/`. The written report is maintained separately
from generated tables. For seed 0 or 2, pass that seed's matching completed run
pair; the output names follow the seed. The tool does not launch training or
new evaluation episodes.
