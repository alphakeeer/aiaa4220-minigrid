# AIAA 4220 MiniGrid Simulation Project

A shared workspace for the AIAA 4220 final simulation project, **MiniGrid** track.
The baseline is the official-tutorial CNN with Stable-Baselines3 PPO on DoorKey.
The team has selected a **recurrent policy** as the primary improvement, under
the handbook's memory option. Both training paths are implemented. The recurrent
method adds separate actor/critic LSTMs; full-budget recurrent results are pending.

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
- [`configs/ppo_lstm.json`](configs/ppo_lstm.json): primary memory modification.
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
python train.py --config configs/ppo_lstm.json --seed 0 --total-steps 4672
```

For the formal comparison, run once per training seed:

```bash
python train.py --config configs/ppo_lstm.json --seed 0
python train.py --config configs/ppo_lstm.json --seed 1
python train.py --config configs/ppo_lstm.json --seed 2
```

The recurrent configuration keeps the baseline's one-million-step budget, PPO
hyperparameters, environments and fixed evaluation seeds. It starts a fresh
model; it does not continue training a baseline checkpoint. Commit the final
configuration before reported runs, and compare both methods on the same
machine and environment. Short validation runs are not evidence of improvement.

Outputs use `runs/ppo_lstm_<UTC_timestamp>_seedN/` and `method: ppo_lstm`.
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

The `eval_seeds_file` inside a configuration is resolved relative to that
configuration's directory. The current CLI has no resume option: rerunning a
command starts a new model and a new run, not a continuation of a checkpoint.

## Inspect and retain outputs

By default, each invocation writes a unique directory under the repository's
`runs/`, for example:

```text
runs/ppo_<UTC_timestamp>_seed0/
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
new experiments. See the [seed-1 example report](results/summary/seed1_comparison/REPORT.md)
and [results instructions](results/README.md). Other seeds require their own
matching completed run directories; three-seed aggregation is still pending.

The root `.gitignore` excludes `runs/`, logs, and generated files under
`results/` and `artifacts/`. README files and `.gitkeep` placeholders in those
directories remain tracked. Source, configuration, environment, and documentation
files are shared through Git. A push does not back up or share the ignored
outputs: retain them locally and arrange a separate transfer for teammates and
the course submission.

## Repository map

```text
train.py       Command-line entry point: parse arguments and start training
analyze.py     Compare a completed baseline/LSTM pair and regenerate its figures
src/           Reusable experiment code
  models/      Neural networks (cnn.py: the tutorial feature extractor)
  algorithms/  Exact-budget PPO and RecurrentPPO adapters
  envs.py      MiniGrid creation and observation/monitor wrappers
  config.py    Configuration and evaluation-seed loading/validation
  training.py  Training workflow, final checks, and result summaries
  evaluation.py  Episode evaluation, metrics, and periodic callbacks
  checkpoints.py  Method-aware loading, including pre-refactor baseline models
  outputs.py   JSON/CSV output and reproducibility metadata
  analysis.py  Raw-result validation, paired comparisons, exports and plots
configs/       Experiment configurations and fixed evaluation episode seeds
tests/         Memory-state, exact-budget and controlled-comparison checks
repos/         Upstream source snapshots included in this repository
runs/          Complete per-run outputs (local, ignored)
results/       Exported results, summaries, and figures (generated files ignored)
artifacts/     Videos and model artifacts (generated files ignored)
report/        Written report source and exports
slides/        Presentation source and exports
docs/          Protocol, decisions, contributions, and AI-use records
```

The root `train.py` is a small executable entry point; implementation lives in
`src/` and is imported as `src.models`, `src.algorithms`, etc. The former
`src/aiaa_minigrid/` package has been removed. The obsolete `train_old.py` copy is
available in Git history rather than maintained alongside the active pipeline.

After pulling this layout change into an existing environment, refresh the
editable project installation once (new environments already do this via YAML):

```bash
python -m pip install --no-deps --no-build-isolation -e .
```

For a saved baseline, including one created with the former module paths, use:

```python
from src.checkpoints import load_baseline_checkpoint

model = load_baseline_checkpoint("runs/<run_id>/final_model.zip")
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

Baseline results checked on 2026-11-06; implementation status updated 2026-11-12:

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
  [its case-study report](results/summary/seed1_comparison/REPORT.md); the complete
  three-seed recurrent comparison remains pending.
- Reusable cross-seed aggregation/plotting and trajectory/video export commands
  remain to be implemented. The documented statistics have been recomputed
  from the existing runs; this does not mean those reporting tools are complete.

See [`docs/ENVIRONMENT_VALIDATION.md`](docs/ENVIRONMENT_VALIDATION.md) for the
recorded validation evidence and local run identifiers. Generated artifacts are
ignored and are not included in a clone.

## Official references

- [MiniGrid repository](https://github.com/Farama-Foundation/Minigrid)
- [MiniGrid training tutorial](https://minigrid.farama.org/main/content/training/)
- [DoorKey environment](https://minigrid.farama.org/main/environments/minigrid/DoorKeyEnv/)
- [SB3-Contrib 2.7.0 RecurrentPPO](https://sb3-contrib.readthedocs.io/en/v2.7.0/modules/ppo_recurrent.html)
