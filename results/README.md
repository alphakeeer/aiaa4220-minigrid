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

The checked three-seed baseline metrics and analysis are recorded in
[`docs/ENVIRONMENT_VALIDATION.md`](../docs/ENVIRONMENT_VALIDATION.md#three-seed-baseline-results).
Run identifiers and Git-state provenance are recorded in
[`docs/REPRODUCIBILITY.md`](../docs/REPRODUCIBILITY.md#formal-baseline-run-provenance).
The original data currently remain under the three listed `runs/` directories;
reusable export, aggregation, and plot-generation commands are still pending.
