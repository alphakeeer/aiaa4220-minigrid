# Environment validation

Initial installation validation: 2026-11-01. Additional Windows training
validation: 2026-11-05. Three-seed formal-run inspection completed: 2026-11-06.
Local environment recreated as `minigrid`: 2026-11-11.

## Scope

The initial shared target was Linux x86_64. Installation and runtime validation
passed on the available Ubuntu 24.04 / WSL2 host. This host is a test machine,
not a requirement in `environment.yml`. The original checks, subsequent Windows
Conda runtime evidence, and local environment recreation are recorded below.

Historical entries preserve the module names and commands used at the time.
After the source-layout refactor, the current entry point is `python train.py`;
use `src.checkpoints.load_baseline_checkpoint` to load older baseline models.

## Older Linux dependency checks

- The Conda dependencies resolved successfully with `CONDA_OVERRIDE_GLIBC=2.31`,
  simulating the glibc version used by Ubuntu 20.04. The override was used only
  for a dry run; it is not part of installation or the shared YAML.
- The pip dependencies, together with CPU PyTorch 2.5.1 and NumPy 1.26.4,
  resolved using binary distributions only for CPython 3.11 on
  `x86_64-manylinux_2_31` (uv 0.9.7).
- These are dependency-availability checks, not execution on an Ubuntu 20.04
  machine. Runtime behavior on the partner's host has not yet been verified.

## Local runtime check

Created a fresh named environment successfully using:

```bash
conda env create --file environment.yml --yes --quiet
```

The command installed both the Conda and pip sections, including the editable
project package. It did not require a separate pip install command or a native
source build.

One-off runtime checks were completed after installation. The standalone check
script was subsequently removed at the user's request; the results below record
the checks already performed.

The restricted test process used a temporary `MPLCONFIGDIR` for Matplotlib's
cache. This is not necessary for a normal writable user account and is not part
of the shared environment configuration.

Observed core versions: Python 3.11.18, PyTorch 2.5.1 (CUDA runtime `None`),
NumPy 1.26.4, MiniGrid 3.1.0, Gymnasium 1.2.2, and Stable-Baselines3 2.7.1.

All checks passed:

- `pip check`: no broken requirements;
- editable `aiaa_minigrid` package import;
- CPU NumPy/tensor interoperability, convolution, and backward pass;
- DoorKey 6x6 and 8x8 reset, step, observation shape, and headless rendering;
- SB3 environment validation and a 16-step PPO installation probe;
- Matplotlib PNG export, TensorBoard event writing, and MP4 round-trip.

The installation probe produced no retained training results or checkpoints.
That initial installation probe did not use the official CNN baseline.

## CNN/PPO baseline smoke run

The official feature extractor and a training entry point have since been added.
After activating the then-named `aiaa4220-minigrid` Conda environment (the shared
environment is now named `minigrid`), executed:

```bash
python -m aiaa_minigrid.train --config configs/ppo_baseline_smoke.json --output-dir runs/baseline_smoke_seed0
```

- Environment: `MiniGrid-DoorKey-6x6-v0`, partial observations via `ImgObsWrapper`.
- Policy: official MiniGrid CNN, 128 output features, no image normalization;
  SB3 PPO default optimization parameters, CPU, one PyTorch thread.
- Seed: 0; requested and actual environment steps: 10,240.
- Training plus periodic evaluation: 12.46 seconds on the local host.
- Policy parameters changed and remained finite; final model reload restored
  identical policy parameters and the training step count.
- Five checkpoints and five intermediate evaluation points were produced.
- Final deterministic evaluation used episode seeds 1000000 through 1000004:
  success was 0/5 on 6x6 and 0/5 on zero-shot 8x8, with mean return 0 on both.
- The final model, raw episode results, logs, and metadata are local artifacts
  under `runs/baseline_smoke_seed0/`, excluded from normal Git history.

This establishes that the baseline training and evaluation path runs. It does
not establish task convergence or complete the course's required three-seed
million-step comparison. The smoke run was made from an uncommitted working tree;
its metadata records that fact, the effective configuration, and source hashes.

## Windows Conda validation and formal baseline

On 2026-11-05 and 2026-11-06, the user ran the baseline from Windows PowerShell in a Conda
environment named `minigrid`. Run metadata records Python 3.11.18, PyTorch 2.5.1,
MiniGrid 3.1.0, Gymnasium 1.2.2, Stable-Baselines3 2.7.1, NumPy 1.26.4, and
TensorBoard 2.20.0. Training used CPU, one environment, and one PyTorch thread.
These are runtime observations; the exact Windows environment-creation command
was not captured, and this does not establish a fresh Windows installation test
of the complete YAML.

The user's completed runs were inspected from their local output files:

| Purpose | Local run directory under `runs/` | Evidence |
|---|---|---|
| Final short rollout | `ppo_20261105T030710728731Z_seed0` | Exactly 4,672 steps; update sizes `[2048, 2048, 576]`; 400 evaluation records; final-model reload verified. |
| Periodic checkpoint and short rollout | `ppo_20261105T031113624624Z_seed0` | Exactly 51,776 steps; 25 full rollouts plus 576; checkpoint at step 50,000 with `policy_update_step=49152`; 500 evaluation records. |
| Formal baseline, seed 0 | `ppo_20261105T151501213639Z_seed0` | Exactly 1,000,000 steps; 488 full rollouts plus 576; 20 checkpoints; 21 learning-curve points; 2,300 evaluation records. |
| Formal baseline, seed 1 | `ppo_20261105T154844375209Z_seed1` | Same exact budget and artifact counts; all 21 development evaluations and both final tests had zero successes. |
| Formal baseline, seed 2 | `ppo_20261105T161923499229Z_seed2` | Same exact budget and artifact counts; final-test successes were 97/100 on 6x6 and 20/100 on 8x8. |

For these runs, inspection checked the saved step counters, configuration and
seed hashes, explicit per-episode seeds, raw episode outcomes, and checkpoint
archive integrity. The training program also verified finite changed policy
parameters and exact parameter restoration after final-model reload.

### Three-seed baseline results

The following results were checked on 2026-11-06 against the three formal runs
above. They use the final, post-update policies and the same 100 final-test
episode seeds per environment. There are 6,900 evaluation records across the
three runs, including development evaluations; only 600 are final-test records.

| Training seed | Test environment | Success | Mean return | Median successful steps |
|---|---|---:|---:|---:|
| 0 | 6x6 | 99/100 (99%) | 0.959725 | 12 |
| 1 | 6x6 | 0/100 (0%) | 0.000000 | N/A |
| 2 | 6x6 | 97/100 (97%) | 0.939450 | 12 |
| 0 | 8x8 | 65/100 (65%) | 0.634377 | 16 |
| 1 | 8x8 | 0/100 (0%) | 0.000000 | N/A |
| 2 | 8x8 | 20/100 (20%) | 0.194895 | 17 |

`N/A` represents the saved JSON `null`: no successful episode exists for that
seed/environment. It is not a zero-step success and is not imputed as zero.

| Training seed | Normalized development AUC | First >=80% development success | Training time (s) | Evaluation time (s) | Workflow time (s) |
|---|---:|---|---:|---:|---:|
| 0 | 0.7285 | 200,000 steps | 1202.79 | 100.43 | 1303.42 |
| 1 | 0.0000 | Not reached within budget | 1223.99 | 326.88 | 1551.04 |
| 2 | 0.6370 | 300,000 steps | 1139.47 | 131.80 | 1271.43 |

The 80% threshold was reached in **2 of 3 runs**. These are first observed
crossings at 50,000-step resolution, not evidence that performance subsequently
stayed above 80%. AUC is the trapezoidal area under the 6x6 development success
curve from 0 to 1,000,000 steps, divided by 1,000,000. Training time excludes
evaluation but includes training-loop logging/checkpoint overhead; workflow
time also includes final saving/reloading and other surrounding work.

### Aggregate statistics

Each seed contributes one equally weighted metric. Values below are the mean
and sample standard deviation across **three training seeds**, computed from
unrounded values with `ddof=1` (Python `statistics.stdev`). Success-rate means
are percentages; their standard deviations are percentage points. These are
not confidence intervals, and evaluation episodes are not treated as independent
training runs. The failed seed 1 is retained in every applicable aggregate.

| Metric | Three-seed mean | Sample standard deviation |
|---|---:|---:|
| Final 6x6 success (%) | 65.33 | 56.59 |
| Final 8x8 success (%) | 28.33 | 33.29 |
| Final 6x6 mean return | 0.633058 | 0.548338 |
| Final 8x8 mean return | 0.276424 | 0.324952 |
| Normalized development AUC | 0.455167 | 0.396832 |
| Training time (s) | 1188.75 | 43.98 |
| Evaluation time (s) | 186.37 | 122.69 |
| Workflow time (s) | 1375.30 | 153.03 |

Successful-step medians and threshold-crossing times remain per-seed values
above, with missing outcomes explicitly shown. No three-seed mean is reported
by silently excluding the failed run for those metrics.

### Observations and interpretation

- **Learning varies strongly with training seed.** Seeds 0 and 2 achieved high
  final 6x6 success; seed 1 did not. The best run's 99% does not represent the
  three-seed baseline result.
- **Seed 1 did not establish reliable task completion.** Its training monitor
  contains 2,778 completed episodes and only three successes, ending at training
  steps 20,500, 73,413, and 119,401. None succeeded afterward. Every scheduled
  development evaluation had zero successes. All final-test episodes timed out:
  360 steps on 6x6 and 640 on 8x8. There is no observed period of high evaluation
  performance followed by collapse.
- **High 6x6 success did not ensure similar transfer.** Seeds 0 and 2 differ by
  only 2 percentage points on 6x6, but by 45 percentage points on 8x8. Seed 2
  also learned later: development success was 13% at 250,000 steps and 88% at
  300,000, versus seed 0's 83% at 200,000 steps.
- **Mechanism remains a hypothesis.** Seed 1's scarce positive rewards and
  decreasing policy entropy are consistent with exploration/learning difficulty
  under sparse rewards. They do not establish a specific failed action pattern,
  prove that missing memory is the cause, or show that recurrence will solve it.
  Representative trajectories and the planned controlled recurrent comparison
  are still needed.

### Comparability and remaining work

The three recorded source-hash dictionaries, core package versions, and
evaluation seed lists match. Effective configurations differ only in the
training seed. Git commits and dirty flags differ and are preserved in
[`REPRODUCIBILITY.md`](REPRODUCIBILITY.md#formal-baseline-run-provenance);
matching source hashes support the code comparison despite those Git-state
differences.

These tables document checked numerical results. Reusable aggregation and
plot-generation commands, trajectory/video export, and the recurrent experiments
remain pending. This is completion of baseline training and evaluation, not
completion of the entire course submission.

The local run directories are ignored by Git; a clone does not include their
logs, raw results, or model files. Preserve the originals and transfer the
required artifacts separately. Reproduction commands are in the root README.

## Local recreation with the shared environment name

On 2026-11-11, removed the old `aiaa4220-minigrid` Conda environment and created
`minigrid` from the unchanged shared dependency specification:

```bash
conda env create --file environment.yml --yes --quiet
conda activate minigrid
```

The new interpreter is `/home/ryson/miniconda3/envs/minigrid/bin/python`;
the old environment directory no longer exists. All directly pinned package
versions match the YAML, and Python remains 3.11.18. Compared with the removed
environment's package inventory, the resolver selected these transitive updates:

| Package | Previous version / build | Recreated version / build |
|---|---|---|
| filelock | 4.2.4 / pyhd8ed1ab_0 | 4.2.9 / pyh5ded981_0 |
| llvm-openmp | 23.1.4 / h7148c6a_0 | 23.1.5 / h7148c6a_0 |
| markdown | 3.11.2 / pypi_0 | 3.11.3 / pypi_0 |
| libuuid | 2.42.4 / hcfc3c73_0 | 2.42.4 / hcfc3c73_1 |
| markupsafe | 3.0.4 / py311h364832d_3 | 3.0.4 / py311h364832d_4 |
| tbb | 2021.13.0 / h7148c6a_8 | 2021.13.0 / h7148c6a_9 |

Both inventories contain 91 packages. The YAML pins shared direct dependencies,
not every transitive version or native build. The installed snapshot, pip freeze,
Conda package inventory, and current commit are retained locally under
`docs/results/raw/environment/minigrid_20261111/` (ignored by Git).

Validation passed: `pip check`, editable project import, CPU-only PyTorch, and
DoorKey 6x6/8x8 reset and step with 7x7x3 observations, seven actions, and the
expected 360/640-step episode limits. After activation, also executed:

```bash
python -m aiaa_minigrid.train --config configs/ppo_baseline_smoke.json --output-dir runs/environment_recreated_minigrid_20261111_smoke
```

The run completed 10,240 training steps, verified finite changed parameters and
exact checkpoint reload, and finished in 13.72 seconds overall. Final smoke
evaluation was 0/5 successes on each map size. This checks the recreated
environment and current training code; it is not another formal baseline run.


## Source-layout refactor validation

On 2026-11-11, moved the CLI to root `train.py` and split the former
`src/aiaa_minigrid/train.py` into configuration, environment, evaluation,
training, output, and checkpoint modules under `src/`. CNN/PPO implementations
now live in `src/models/cnn.py` and `src/algorithms/ppo.py`. Updated setuptools
package discovery and refreshed the editable installation without changing
runtime dependencies.

Validation passed:

- `pip check`, CLI help, and editable imports from outside the repository.
- Source comparison confirmed unchanged CNN, PPO, environment, evaluation, and
  JSON/CSV helper logic.
- Loaded the pre-refactor checkpoint from
  `runs/environment_recreated_minigrid_20261111_smoke/` through
  `src.checkpoints.load_baseline_checkpoint`, with identical weights and step
  counters after the original package directory was removed.
- Ran `python train.py --config configs/ppo_baseline_smoke.json --output-dir
  runs/layout_refactor_20261111_smoke`. Its 10,240-step result has bit-for-bit
  identical final policy weights, training-episode rewards/lengths, evaluation
  rows, learning-curve rows, and non-timing summary values to the pre-refactor
  run. Loading the newly saved checkpoint also passed.
- Ran the formal configuration from `/tmp` using the installed entry point:
  `python -m train --config configs/ppo_baseline.json --seed 0 --total-steps 4672
  --output-dir /home/ryson/code/aiaa4220-minigrid/runs/layout_refactor_20261111_exact`.
  Project-relative configuration resolution worked; the run completed exactly
  4,672 steps with update sizes `[2048, 2048, 576]`, 400 evaluation rows, and
  successful checkpoint reload.
- Checked that new run metadata hashes root `train.py` and all 11 Python modules
  under `src/`, using repository-relative keys.

These are refactor checks, not new formal baseline results. Earlier models and
raw run records were not rewritten; their original source paths and commands
remain part of their provenance.

## Recurrent implementation validation

On 2026-11-12, added the pure-Python wheel `sb3-contrib==2.7.0` to the existing
`minigrid` environment using pip with `--only-binary=:all: --no-deps`. No existing
dependency was upgraded; `pip check` passed. The shared YAML now includes this
pin. An installed environment snapshot is retained under
`docs/results/raw/environment/minigrid_recurrent_20261112/` (ignored).

The primary configuration is `configs/ppo_lstm.json`: shared tutorial CNN,
separate single-layer 128-unit actor/critic LSTMs, unchanged `[64, 64]` heads and
baseline PPO hyperparameters. The actual parameter counts are 431,288 for the
recurrent policy and 167,096 for the baseline.

Functional checks:

- `python -m pytest -q tests/test_recurrent.py`: five cases passed. These check
  matching baseline/recurrent experimental controls; updates to the CNN, both
  LSTMs and both heads; final short-rollout state-buffer sizes; memory continuity
  across rollout resizing; checkpoint weights and predictions; evaluation
  memory reset on termination and truncation; and unchanged RNGs, training
  memory and final weights when evaluating during a rollout. Test-only reduced
  rollouts and five-step episodes do not change the formal configuration.
- Baseline regression: `runs/recurrent_20261112_baseline_regression/`, using the
  unchanged 10,240-step smoke configuration. Final policy weights,
  training-episode rewards/lengths, evaluation rows and learning-curve rows are
  bit-for-bit identical to `runs/layout_refactor_20261111_smoke/`. Both current
  and pre-refactor archives load through the shared checkpoint loader.
- Exact-budget CLI check: `runs/recurrent_20261112_exact/`, from
  `python train.py --config configs/ppo_lstm.json --seed 0 --total-steps 4672
  --output-dir runs/recurrent_20261112_exact`. Completed updates
  `[2048, 2048, 576]`, finite changed parameters, model reload, and 400 fixed-seed
  evaluation episodes. Development points are 0 and 4,672; final evaluations
  use the updated policy. Labels and saved source hashes were verified. Recorded
  training time was 12.25 seconds, evaluation 90.79 seconds, workflow 103.08
  seconds. This overlapped other functional checks and is not a controlled
  speed comparison.
- Periodic-checkpoint CLI check: `runs/recurrent_20261112_periodic/`, using the
  same recurrent configuration with `--total-steps 51776`. The 50,000-step
  checkpoint records `policy_update_step=49152`; training then continues to
  51,776 with update sizes `[2048] * 25 + [576]`. Final counters match the
  requested budget, parameters are finite and changed, and checkpoint reload
  passes. Verified 500 evaluation rows and development points at 0, 50,000 and
  51,776, with update steps 0, 49,152 and 51,776. Recorded training time was
  142.09 seconds, evaluation 112.72 seconds, workflow 254.85 seconds. Source
  hashes match the implementation. Both recurrent checks returned zero final
  successes at these short budgets; no configuration was tuned from them.

These runs are marked `purpose: validation` (the baseline regression is
`smoke`), retain their actual Git dirty state, and are not formal comparison
results. No million-step recurrent experiment was launched for these checks.
They establish code functionality, not improved success or generalization.
The subsequently completed user-run seed-1 experiment is analyzed separately
in [the case-study report](results/summary/seed1_comparison/REPORT.md).


## Experiment branch integration

Validated on 2026-11-14 in the existing Linux `minigrid` environment. The merge
retains the root CLI / `src` structure, canonical method name `recurrent`, and
support for `ppo_lstm` configs and archives from either branch. No dependency
pins, CNN layers, experiment settings, or existing raw results were changed.

- All 38 regression and integration tests passed: 28 retained from the branches
  and 10 covering old module-path checkpoints, the method alias and relocated
  validation/formal suite commands.
- `ExactBudget`, `BudgetedPPO` and `BudgetedRecurrentPPO` have identical class ASTs
  to `origin/experiments` at `a1e9ba9`; only their module locations/imports changed.
- A fresh 4,672-step LSTM CLI run with seed 0 and two evaluation episodes per
  split matched the original partner implementation exactly in all policy
  weights, `evaluation.csv`, and `learning_curve.csv`. Both updated on
  `[2048, 2048, 576]` transitions.
- Baseline, frame stack, capacity control, mixed-size recurrent and legacy LSTM
  configuration CLI runs completed 38 steps, including save/reload and final
  evaluation. These are functional checks, not performance experiments.
- The relocated curriculum runner completed its 4,672-step validation with a
  2,048-step warmup: 3,202 transitions on 6x6 and 1,470 on 7x7. Its formal config
  retains the original 500,000-step warmup and 1,000,000-step budget.
- The original main-branch seed-1 recurrent checkpoint reproduced its saved
  final metrics on all 200 test episodes (99% on 6x6, 89% on 8x8). The original
  paired analysis command regenerated the existing seed-1 tables and plots
  into a temporary output directory, without changing the source artifacts.
- The standalone memory-reset evaluation command completed against the short
  recurrent run. Existing tests cover state lifetime, padding, RNG isolation,
  frame ordering, exact budgets and cooperative stops.

No full-budget training was performed for the merge. Partner experiment data
remain outside Git; their reported full-budget results were not re-audited here.
