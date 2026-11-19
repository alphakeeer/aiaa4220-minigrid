# AIAA 4220 MiniGrid Simulation Project

A shared workspace for the AIAA 4220 final simulation project, **MiniGrid** track.
The baseline is the official-tutorial CNN with Stable-Baselines3 PPO on DoorKey.
The team has selected a **recurrent policy** as the primary improvement, under
the handbook's memory option. Training, memory diagnostics, and controlled follow-up experiments are implemented.
The recurrent method adds separate actor/critic LSTMs; completed experiments
from different hosts are documented separately below.

The [experiment history](docs/EXPERIMENT_HISTORY.md) traces the project from
repository setup through the final five-seed zero-shot evaluation.
For report analysis, see the [shared data and checkpoint guide](docs/results/raw/memory_primary/README.md).

The comparison rules and working hypothesis are recorded in
[`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md).

## Project scope

The repository will hold:

- reproducible training and evaluation code;
- pinned environment and experiment configuration;
- raw per-episode results and derived summaries;
- plots, rollout videos, report files, and presentation files;
- contribution and generative-AI use records.

The course handbook is stored at [`docs/AIAA4220_Final_Simulation_Project_Handbook.docx.pdf`](docs/AIAA4220_Final_Simulation_Project_Handbook.docx.pdf).

## Baseline protocol

The handbook specifies:

- `MiniGrid-DoorKey-6x6-v0` for training;
- partial image observations wrapped with `ImgObsWrapper`;
- Stable-Baselines3 PPO and the official MiniGrid feature extractor;
- 1,000,000 environment steps per seed and three seeds;
- final evaluation on 100 episodes each of 6x6 and zero-shot 8x8 per seed;
- checkpoints and evaluation every 50,000 steps.

Our formal configuration uses training seeds **0, 1, and 2**, CPU execution,
one training environment, and one PyTorch thread. It also evaluates the initial
policy and uses 100 development episodes at each scheduled 6x6 evaluation.
Development episode seeds are `1000000-1000099`; final-test seeds are
`2000000-2000099`, shared across methods and training seeds. These are protocol
choices in addition to the handbook requirements.

Configuration files:

- [`configs/ppo_baseline.json`](configs/ppo_baseline.json): formal baseline.
- [`configs/ppo_recurrent.json`](configs/ppo_recurrent.json): primary memory modification.
- [`configs/eval_seeds.json`](configs/eval_seeds.json): fixed evaluation lists.
- [`configs/ppo_baseline_smoke.json`](configs/ppo_baseline_smoke.json): short
  installation check.

See [`configs/README.md`](configs/README.md) for field definitions. Commit the
configuration, relevant code, and protocol before reported experiments; retain
the actual installed environment and run metadata.

## Environment setup

Use a terminal with Conda available and enter the repository root (the directory
containing this README and `environment.yml`). For a new project environment:

```bash
conda env create --file environment.yml
```

That single command installs Python 3.11, CPU PyTorch 2.5.1, MiniGrid 3.1.0,
Gymnasium 1.2.2, Stable-Baselines3 2.7.1, the analysis/video tools, and the local
project package. The YAML is the complete environment definition, with no fixed
Ubuntu release or CUDA requirement. No C++ compilation is needed.

Activate the `minigrid` environment created by the YAML:

```bash
conda activate minigrid
```

See [`docs/ENVIRONMENT.md`](docs/ENVIRONMENT.md) for compatibility and
reproducibility details. `pyproject.toml` only describes the local Python package.

Check that the terminal uses the intended interpreter:

```bash
python --version
python -c "import sys; print(sys.executable)"
python -m pip check
```

The target Python version is 3.11.x. Linux/WSL installation validation and
Windows Conda runtime evidence are documented in
[`docs/ENVIRONMENT_VALIDATION.md`](docs/ENVIRONMENT_VALIDATION.md). The Windows
checks validate the installed runtime; they do not establish that every
platform's installation procedure is identical.

The Python commands below work in PowerShell or Bash after environment
activation. Run them from the repository root. Quote paths containing spaces;
use Windows paths in PowerShell and Linux paths in WSL.

## Run the baseline smoke experiment

After activating the environment, run:

```bash
python train.py --config configs/ppo_baseline_smoke.json
```

This trains seed 0 for 10,240 environment steps on DoorKey 6x6, using the official
MiniGrid CNN with 128 output features, `ImgObsWrapper`, `normalize_images=False`,
and SB3 PPO's default optimization settings. It runs on CPU with one PyTorch
thread. The smoke configuration evaluates and saves a checkpoint every 2,048
steps, then evaluates the reloaded final policy on five fixed episodes each of
6x6 and 8x8.

Running `python train.py` without arguments selects this same
smoke configuration. A zero success rate in a short check does not itself
indicate an installation failure. Check that the run completes, parameters
remain finite and change, and checkpoint reload succeeds.

### Validate the formal training path

When validating a new installation or changes to budget/evaluation code, use:

```bash
python train.py --config configs/ppo_baseline.json --seed 0 --total-steps 4672
python train.py --config configs/ppo_baseline.json --seed 0 --total-steps 51776
```

The first command checks two 2,048-step rollouts plus a final 576-step update.
The second additionally exercises the 50,000-step checkpoint and evaluation:
at that boundary, `policy_update_step` should be 49,152. At the end of each
run, `actual_steps` and `policy_update_step` should equal the requested budget.
Both runs retain 100 episodes per evaluation, so evaluation can take longer
than the short training itself.

Changing the budget with `--total-steps` labels the run `purpose: validation`.
These checks do not count toward the three formal baseline runs.

## Run the full baseline

Run the following commands sequentially, checking each finishes successfully
before starting the next:

```bash
python train.py --config configs/ppo_baseline.json --seed 0
python train.py --config configs/ppo_baseline.json --seed 1
python train.py --config configs/ppo_baseline.json --seed 2
```

Each command starts a fresh model and trains exactly 1,000,000 steps. The
`training_seeds` list in the JSON does not automatically launch all three runs.
Keep the same configuration for all seeds, and retain any completed formal
run rather than selecting the best of repeated attempts.

`BudgetedPPO` preserves the baseline PPO settings and handles the final short
rollout: `488 * 2048 + 576 = 1000000`. At intermediate evaluation boundaries,
the current policy may not yet incorporate all collected transitions; both
`checkpoint_step` and `policy_update_step` are logged. The final checkpoint and
evaluations occur after the final parameter update.

For one completed formal run, expect:

- `requested_steps = actual_steps = policy_update_step = 1000000`.
- 20 checkpoints at 50,000-step intervals, plus `final_model.zip`.
- 21 development curve points, including step 0 and step 1,000,000.
- 2,300 evaluation rows: 2,100 development episodes and 200 final-test episodes.
- Final success rates, mean returns, successful-step medians, normalized
  development AUC, and steps to first 80% development success in `summary.json`.

Final tests use the final policy, not the best intermediate checkpoint. A
missing successful-step median or unreached 80% threshold is stored as `null`.
Evaluate all three training seeds before reporting a mean and sample standard
deviation. The full metric definitions are in the experiment protocol.

## Run the recurrent method

The primary modification adds two independent, single-layer LSTMs with 128
hidden units after the shared 128-feature CNN: one for the actor and one for the
critic. Both retain their `[64, 64]` MLP heads. SB3-Contrib 2.7.0 provides the
recurrent policy and PPO sequence training; the existing baseline remains
available with its original configuration. This is a controlled application of
an existing algorithm, not a new PPO implementation or a pretrained policy.

Fresh installations include SB3-Contrib through `environment.yml`. To add it to
an existing environment without changing any baseline dependency:

```bash
conda activate minigrid
python -m pip install --index-url https://pypi.org/simple --only-binary=:all: --no-deps sb3-contrib==2.7.0
python -m pip check
```

Validate the recurrent path before full experiments:

```bash
python -m pytest -q tests/test_recurrent.py
python train.py --config configs/ppo_recurrent.json --seed 0 --total-steps 4672
```

For the formal comparison, run once per training seed:

```bash
python train.py --config configs/ppo_recurrent.json --seed 0
python train.py --config configs/ppo_recurrent.json --seed 1
python train.py --config configs/ppo_recurrent.json --seed 2
```

The recurrent configuration keeps the baseline's one-million-step budget, PPO
hyperparameters, environments and fixed evaluation seeds. It starts a fresh
model; it does not continue training a baseline checkpoint. Commit the final
configuration before reported runs, and compare both methods on the same
machine and environment. Short validation runs are not evidence of improvement.

Outputs use `runs/recurrent_<UTC_timestamp>_seedN/` and `method: recurrent`.
The original `configs/ppo_lstm.json` remains a supported alias, with identical
network settings. Existing `ppo_lstm` runs and both branches' checkpoints load
through `src.checkpoints.load_checkpoint`; saved artifacts are not rewritten.
`summary.json` also records the parameter count (431,288 for the recurrent
method; 167,096 for the baseline). For either method, load new models with
`src.checkpoints.load_checkpoint(path)`. Existing pre-refactor baseline archives
remain supported. When calling a recurrent model's `predict()` yourself, pass
the returned `state` to the next step and reset it at episode boundaries;
the shared evaluator already handles this. See the
[recurrent protocol](docs/EXPERIMENT_PROTOCOL.md#primary-modification) for
sequence length, memory state and comparison limitations.

### Command-line options and paths

| Option | Behavior |
|---|---|
| `--config PATH` | Select a configuration; the default is the smoke configuration. Relative paths are tried from the working directory, then the repository root. |
| `--seed N` | Select one training seed; the formal configuration permits 0, 1, and 2. |
| `--total-steps N` | Override the training budget for validation. Exact-budget runs reject a final rollout containing only one transition. |
| `--output-dir PATH` | Select a new output directory. Relative output paths use the working directory. Existing directories are never overwritten. |
| `--eval-episodes N` | Use the first N fixed seeds for validation only; marks the run as validation. |
| `--heartbeat`, `--stop-file`, `--deadline` | Optional cooperative run controls; interruption retains a checkpoint after a completed policy update. |

The `eval_seeds_file` inside a configuration is resolved relative to that
configuration's directory. The current CLI has no resume option: rerunning a
command starts a new model and a new run, not a continuation of a checkpoint.

## Inspect and retain outputs

By default, each invocation writes a unique directory under the repository's
`runs/`, for example:

```text
runs/baseline_<UTC_timestamp>_seed0/
  config.json              Effective configuration, including CLI overrides
  eval_seeds.json          Exact evaluation episode lists used
  metadata.json            Versions, hardware, Git state, and source/config hashes
  train.monitor.csv        Training-episode rewards and lengths
  progress.csv             PPO training diagnostics
  events.out.tfevents.*     TensorBoard training logs
  evaluation.csv           All development and final-test episode results
  learning_curve.csv       Per-checkpoint development metrics
  summary.json             Per-run metrics and verification flags
  final_model.zip          Final model after the last update
  checkpoints/             Periodic and final model checkpoints
```

Read `summary.json` for a quick result check. Filter `evaluation.csv` by
`eval_split` and `env_id` to distinguish development results from final 6x6 and
8x8 tests. `learning_curve.csv` is the source for success-rate curves;
TensorBoard currently contains the PPO training diagnostics:

```bash
tensorboard --logdir runs
```

Open the local address printed by TensorBoard. Training time excludes evaluation
but includes training-loop logging/checkpoint overhead; the summary records
evaluation time and overall workflow time separately.

Compare a completed baseline/LSTM pair for one training seed:

```bash
python analyze.py --baseline runs/ppo_20261111T171514113271Z_seed1 --recurrent runs/ppo_lstm_20261111T174334863441Z_seed1
```

This validates raw episode metrics, exports source records, and regenerates
full curves, final-test comparisons and paired episode tables. It does not run
new experiments. See the [seed-1 example report](docs/results/summary/seed1_comparison/REPORT.md)
and [results instructions](docs/results/README.md). Other seeds require their own
matching completed run directories. Use `python analyze.py memory --suite-dir
runs/memory_formal` for a completed three-method, three-seed memory suite.

The root `.gitignore` excludes `runs/`, logs, and generated files under
`docs/results/` and `artifacts/`. README files and `.gitkeep` placeholders in those
directories remain tracked. Source, configuration, environment, and documentation
files are shared through Git. A push does not back up or share the ignored
outputs: retain them locally and arrange a separate transfer for teammates and
the course submission.

## Repository map

```text
train.py       Command-line entry point: parse arguments and start training
evaluate.py    Re-evaluate a checkpoint, optionally resetting memory each step
analyze.py     Analyze a seed pair or aggregate memory/followup/curriculum suites
run_experiments.py  Launch validation or formal experiment queues
export_trajectories.py  Replay and export verified episode traces
src/           Reusable experiment code
  models/      Neural networks (cnn.py: the tutorial feature extractor)
  algorithms/  PPO/RecurrentPPO adapters and shared exact-budget scheduling
  experiments/ Batch runners and cooperative stop/deadline controls
  reporting/   Suite statistics, plots and trajectory exports
  envs.py      MiniGrid creation and observation/monitor wrappers
  config.py    Configuration and evaluation-seed loading/validation
  training.py  Training workflow, final checks, and result summaries
  evaluation.py  Episode evaluation, metrics, and periodic callbacks
  evaluate_run.py  Saved-run evaluation workflow and provenance
  checkpoints.py  Method-aware loading, including models saved by either branch
  outputs.py   JSON/CSV output and reproducibility metadata
  analysis.py  Raw-result validation, paired comparisons, exports and plots
configs/       Experiment configurations and fixed evaluation episode seeds
tests/         Memory-state, exact-budget and controlled-comparison checks
repos/         Upstream source snapshots included in this repository
runs/          Complete per-run outputs (local, ignored)
artifacts/     Videos and model artifacts (generated files ignored)
docs/          Protocol, decisions, contributions, and AI-use records
  report/      Written report source and exports
  results/     Exported results, summaries, and figures (generated files ignored)
  slides/      Presentation source and exports
```

The root `train.py` is a small executable entry point; implementation lives in
`src/` and is imported as `src.models`, `src.algorithms`, etc. The former
`src/aiaa_minigrid/` package has been removed. The obsolete `train_old.py` copy is
available in Git history rather than maintained alongside the active pipeline.

Root scripts parse command-line arguments and call the reusable implementation:
`train.py` calls `src.training.run_training`, `evaluate.py` calls
`src.evaluate_run.run`, and `analyze.py` calls `src.analysis` or `src.reporting`.
`run_experiments.py` delegates to `src.experiments`; `export_trajectories.py`
delegates to `src.reporting.trajectories`. Training logic is implemented once,
in `src/training.py`; the root entry point does not duplicate it.

Single-seed comparison exports default to `docs/results/`. Suite analyses keep
their generated outputs inside the selected `runs/<suite>/` directory. Final
report and slide sources belong in `docs/report/` and `docs/slides/`.

After pulling this layout change into an existing environment, refresh the
editable project installation once (new environments already do this via YAML):

```bash
python -m pip install --no-deps --no-build-isolation -e .
```

For a saved policy from either branch, including former module paths, use:

```python
from src.checkpoints import load_checkpoint

model = load_checkpoint("runs/<run_id>/final_model.zip")
```

The loader preserves the saved policy settings and weights. New metadata hashes
`train.py` and every Python module under `src/`, using repository-relative paths.
Older run metadata and checkpoint files retain their original contents.

`repos/Minigrid/` includes the official MiniGrid v3.1.0 source snapshot, including
its README and license. It is stored as ordinary files in this repository, so a
normal clone includes it without a separate checkout or submodule command.
The upstream URL and commit are recorded in
[`docs/REPRODUCIBILITY.md`](docs/REPRODUCIBILITY.md#upstream-sources).

## Collaboration rules

1. Keep `main` reviewable and use short feature branches.
2. A reported result must include its configuration, seed, environment metadata, and Git commit.
3. Do not edit raw results by hand. Regenerate summaries and figures from scripts.
4. Record material AI assistance and verify generated content before submission.
5. Do not commit caches, TensorBoard logs, or large checkpoints to normal Git history.

## Current status

Baseline history checked on 2026-11-06; integration status updated 2026-11-14:

- Baseline smoke and exact-budget validation runs have completed.
- The recorded Windows baseline completed all three formal million-step runs
  (seeds 0, 1, and 2); raw evaluations, step counts, and checkpoints were checked.
- Final 6x6 success rates are 99%, 0%, and 97%; final 8x8 success rates are 65%,
  0%, and 20%. The three-seed means are **65.33% on 6x6** and **28.33% on 8x8**,
  with sample standard deviations of **56.59** and **33.29 percentage points**,
  respectively. Seed 1 remains part of the reported baseline.
- Per-seed metrics, aggregate statistics, and initial failure observations are
  recorded in [the baseline results](docs/ENVIRONMENT_VALIDATION.md#three-seed-baseline-results).
- The recurrent method uses two independent 128-unit LSTMs and SB3-Contrib
  RecurrentPPO. Training, state-aware evaluation and checkpoint loading are
  implemented; validation is recorded in `docs/ENVIRONMENT_VALIDATION.md`.
  The local seed-1 full-budget comparison is recorded in
  [its case-study report](docs/results/summary/seed1_comparison/REPORT.md); the complete
  three-seed recurrent comparison on that host remains pending. The partner's
  separate macOS cohort and follow-ups are documented below.
- Cross-seed aggregation, plots, memory-reset diagnostics and JSON/PNG/SVG
  trajectory export are implemented. Root scripts dispatch to `src/experiments/`
  and `src/reporting/`; the obsolete package is not restored. Demonstration video
  production and final report/presentation remain separate work.

See [`docs/ENVIRONMENT_VALIDATION.md`](docs/ENVIRONMENT_VALIDATION.md) for the
recorded validation evidence and local run identifiers. Generated artifacts are
ignored and are not included in a clone.

## Official references

- [MiniGrid repository](https://github.com/Farama-Foundation/Minigrid)
- [MiniGrid training tutorial](https://minigrid.farama.org/main/content/training/)
- [DoorKey environment](https://minigrid.farama.org/main/environments/minigrid/DoorKeyEnv/)
- [SB3-Contrib 2.7.0 RecurrentPPO](https://sb3-contrib.readthedocs.io/en/v2.7.0/modules/ppo_recurrent.html)

## Memory experiment commands

The environment includes `sb3-contrib==2.7.0`. On macOS ARM64, a Python 3.11
virtual environment installed with uv can use the same pinned Python package
versions and the PyPI CPU Torch 2.5.1 wheel. Record the complete installed
package snapshot alongside the experiment outputs.

Run one formal method/seed from an activated project environment:

```bash
python train.py --config configs/ppo_recurrent.json --seed 0
python train.py --config configs/ppo_frame_stack.json --seed 0
```

Repeat for seeds 1 and 2, retaining all runs. The baseline config remains the
feed-forward comparison. `--eval-episodes N` is a validation-only override and
marks outputs as validation. Regression checks run with `python -m pytest -q`.

For a supervised sequential suite, create a heartbeat and select a new output
directory for each invocation. Renew the heartbeat with `touch` at least every
five minutes while supervising. Its ten-minute expiry stops the suite safely.

```bash
mkdir -p runs/control
touch runs/control/heartbeat
python run_experiments.py memory --phase validation --output-dir runs/memory_validation --heartbeat runs/control/heartbeat --stop-file runs/control/STOP
python run_experiments.py memory --phase formal --output-dir runs/memory_formal --heartbeat runs/control/heartbeat --stop-file runs/control/STOP
```

Create `runs/control/STOP` to request stopping after a completed update. Remove
that file deliberately before starting a later suite. Completed jobs and partial
outputs are preserved. The suite stops on a failed or interrupted job. A new
suite uses a fresh output directory and fresh models.

The formal suite runs nine training jobs, three inference diagnostics, and
artifact validation/aggregation. Numerical outputs are under its `comparison/`.
`manifest.json` records queue progress and `logs/` retains job console output.
The comparison contains per-seed values, mean/sample-standard-deviation values,
paired differences against the local baseline and separate memory-reset results.

To reproduce an independent diagnostic using a completed recurrent run:

```bash
python evaluate.py --run-dir runs/memory_formal/recurrent_seed0_1000000 --output-dir runs/independent_reset_seed0 --memory-mode reset_each_step
```

The design, state-handling rules and stopping conditions are documented in
[the memory experiment specification](docs/MEMORY_EXPERIMENTS.md).

## Capacity and generalization follow-up

The frozen follow-up in [FOLLOWUP_PROTOCOL.md](docs/FOLLOWUP_PROTOCOL.md) adds
`configs/ppo_recurrent_mixed.json` and `configs/ppo_capacity_control.json`.
The former trains on uniformly sampled 6x6/7x7 episodes. The latter uses
319-unit feed-forward actor/critic layers to approximate the LSTM parameter
count. Final tests use the new 5000000-5000099 lists for all five methods.

The supervised runner accepts `--phase validation` or `--phase formal` with
the following interface. Choose a future deadline with an explicit timezone.
Renew the heartbeat while supervising and use a fresh output directory.

```bash
python run_experiments.py followup --phase formal --output-dir runs/followup_formal --reference-suite runs/memory_formal_20261110 --heartbeat runs/followup_control/heartbeat --stop-file runs/followup_control/STOP --deadline 2026-11-10T18:00:00+08:00
```

The queue trains six models, reevaluates nine frozen reference models, and
exports the fresh common benchmark under `analysis/`. That directory contains
raw episode records, per-seed and aggregate tables, paired differences,
learning curves, success plots and observed-stage breakdowns. Training summaries
record `training_steps_by_grid_size` for complete transition accounting.

Verified primary-comparison rollouts can be exported separately.

```bash
python export_trajectories.py --reference-suite runs/memory_formal_20261110 --output-dir runs/trajectory_evidence --deadline 2026-11-10T18:00:00+08:00
```

Trajectory JSON files retain the actual policy input and every action/reward.
PNG/SVG maps display diagnostic global state. Their manifest records selection
rules and outcomes checked against the original evaluation CSVs.

## Staged size exposure

The optional staged follow-up is defined in
[CURRICULUM_PROTOCOL.md](docs/CURRICULUM_PROTOCOL.md). Its configuration is
`configs/ppo_recurrent_curriculum.json`. It preserves the original recurrent
policy while adding a 500,000-step size-6 warmup before size-6/7 mixing.
The independent common benchmark uses episode seeds 6000000-6000099.

```bash
mkdir -p runs/curriculum_control
touch runs/curriculum_control/heartbeat
python run_experiments.py curriculum --phase formal --output-dir runs/curriculum_formal --reference-suite runs/memory_formal_20261110 --followup-suite runs/followup_formal_20261110 --heartbeat runs/curriculum_control/heartbeat --stop-file runs/curriculum_control/STOP --deadline 2026-11-10T18:00:00+08:00
```

The runner requires at least 80 minutes before the specified future deadline.
Use `--phase validation` with a new output directory for the short warmup check.
Formal training uses three independent CPU processes, each with one Torch thread
and one environment. Its manifest records this parallel context. The resulting
`analysis/` compares all six methods on 3,600 fresh common episodes and records
actual 500,000-step checkpoint matches against the original LSTM models.

## Completed local experiments, 2026-11-10

The latest independent common benchmark uses episode seeds 6000000-6000099
on standard 6x6 and zero-shot 8x8. Each cell reports the mean success percentage
and sample standard deviation in percentage points across three training seeds.
Each model trained for exactly 1,000,000 environment transitions.

| Method | 6x6 success | 8x8 success |
|---|---:|---:|
| CNN/PPO baseline | 88.33% +/- 7.23 | 48.00% +/- 7.55 |
| LSTM | 98.67% +/- 1.53 | 58.00% +/- 37.27 |
| Four frames | 63.67% +/- 55.16 | 29.67% +/- 30.01 |
| Capacity control | 83.67% +/- 6.43 | 19.33% +/- 8.50 |
| LSTM mixed 6/7 from scratch | 10.33% +/- 9.07 | 1.33% +/- 2.31 |
| LSTM staged 6 to 6/7 | 97.67% +/- 1.53 | 91.67% +/- 5.51 |

The staged models' 8x8 successes were 88/100, 98/100 and 89/100. Their
500,000-step policy weights matched the corresponding original LSTM checkpoints
exactly for all three seeds. First size-7 training episodes began at steps
500001, 500062 and 500034. All training-size counters sum to 1,000,000.

The original LSTM remains the designated primary memory comparison. Capacity,
mixed-size and staged results are exploratory extensions. Staged training used
three independent concurrent CPU processes. Its wall time is recorded with that
context and is descriptive. The dataset has three independent training seeds.

The local outputs are under `runs/curriculum_formal_20261110/analysis/`, with
3,600 fresh common test rows, per-seed tables, paired differences, plots and
source/checkpoint provenance. The earlier 3,000-episode follow-up benchmark is
retained under `runs/followup_formal_20261110/analysis/`. Six verified primary
trajectories and PNG/SVG maps are under `runs/followup_evidence_20261110/`.
These generated directories are ignored by Git and require separate retention.

Regenerate numerical summaries and scientific figures directly from retained
raw outputs with these commands. They do not launch training.

```bash
python analyze.py memory --suite-dir runs/memory_formal_20261110
python analyze.py followup --suite-dir runs/followup_formal_20261110 --reference-suite runs/memory_formal_20261110
python analyze.py curriculum --suite-dir runs/curriculum_formal_20261110 --reference-suite runs/memory_formal_20261110 --followup-suite runs/followup_formal_20261110
```

## Limitations and improvement plan, 2026-11-12

[The detailed analysis and plan](docs/LIMITATIONS_AND_IMPROVEMENT_PLAN.md)
records failure-stage statistics, all 32 replay-verified curriculum failures,
limitations of each method, research references, proposed interventions,
evaluation criteria and a staged experiment budget. Proposed improvements await
implementation and evaluation.
