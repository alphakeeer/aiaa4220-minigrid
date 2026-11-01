# AIAA 4220 MiniGrid Simulation Project

A shared workspace for the AIAA 4220 final simulation project. The current track is **MiniGrid**. The repository is intentionally method agnostic: the baseline, primary modification, and final hypothesis will be recorded after the team completes the setup and confirms the course constraints.

## Project scope

The repository will hold:

- reproducible training and evaluation code;
- pinned environment and experiment configuration;
- raw per-episode results and derived summaries;
- plots, rollout videos, report files, and presentation files;
- contribution and generative-AI use records.

The course handbook is stored at [`docs/AIAA4220_Final_Simulation_Project_Handbook.docx.pdf`](docs/AIAA4220_Final_Simulation_Project_Handbook.docx.pdf).

## Planned MiniGrid track baseline

The handbook specifies:

- `MiniGrid-DoorKey-6x6-v0` for training;
- partial image observations wrapped with `ImgObsWrapper`;
- Stable-Baselines3 PPO and the official MiniGrid feature extractor;
- 1,000,000 environment steps per seed and three seeds;
- evaluation on 6x6 and zero-shot on 8x8;
- checkpoints and evaluation every 50,000 steps.

The shared software environment is documented in
[`docs/ENVIRONMENT.md`](docs/ENVIRONMENT.md). The final environment, experiment
configuration, seeds, and modification will be frozen before the reported runs.

## Environment setup

Install Conda or Miniforge, clone this repository, and run from its root:

```bash
conda env create --file environment.yml
```

That single command installs Python 3.11, CPU PyTorch 2.5.1, MiniGrid 3.1.0,
Gymnasium 1.2.2, Stable-Baselines3 2.7.1, the analysis/video tools, and the local
project package. The YAML is the complete environment definition, with no fixed
Ubuntu release or CUDA requirement. No C++ compilation is needed.

Activate the environment:

```bash
conda activate aiaa4220-minigrid
```

See [`docs/ENVIRONMENT.md`](docs/ENVIRONMENT.md) for compatibility and
reproducibility details. `pyproject.toml` only describes the local Python package.

## Run the baseline smoke experiment

After activating the environment, run:

```bash
python -m aiaa_minigrid.train --config configs/ppo_baseline_smoke.json
```

This trains seed 0 for 10,240 environment steps on DoorKey 6x6, using the official
MiniGrid CNN with 128 output features, `ImgObsWrapper`, `normalize_images=False`,
and SB3 PPO's default optimization settings. It runs on CPU with one PyTorch
thread. The smoke configuration evaluates and saves a checkpoint every 2,048
steps, then evaluates the reloaded final policy on five fixed episodes each of
6x6 and 8x8.

Each invocation creates a new directory under `runs/` containing the effective
configuration, package/source metadata, training CSV/TensorBoard logs,
checkpoints, `final_model.zip`, per-episode `evaluation.csv`, and `summary.json`.
Use `--seed`, `--total-steps`, or `--output-dir` to override those settings; an
existing output directory is never overwritten.

This configuration checks that the baseline runs; it is not the required
three-seed, 1,000,000-step reproduction. Stock SB3 finishes complete rollouts and
can exceed an arbitrary requested step count; the summary records actual steps.
The smoke budget is exactly five full rollouts. Exact course-budget scheduling
and the frozen full evaluation protocol still need to be completed before
reported experiments.

## Repository map

```text
configs/       Experiment configurations and fixed evaluation episode seeds
repos/         Upstream source snapshots included in this repository
src/           Reusable training, evaluation, metrics, and rollout code
results/       Raw results, summaries, and generated figures
artifacts/     Videos and optional large checkpoints
report/        Written report source and exports
slides/        Presentation source and exports
docs/          Protocol, decisions, contributions, and AI-use records
```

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

The repository contains the initial scaffold, third-party source conventions,
and a complete shared environment definition. See
[`docs/ENVIRONMENT_VALIDATION.md`](docs/ENVIRONMENT_VALIDATION.md) for installation
and compatibility evidence. The official CNN/PPO baseline has completed a
10,240-step smoke run, including checkpoint reload and final evaluation.
Full-budget reproduction and three-seed reporting remain pending.

## Official references

- [MiniGrid repository](https://github.com/Farama-Foundation/Minigrid)
- [MiniGrid training tutorial](https://minigrid.farama.org/main/content/training/)
- [DoorKey environment](https://minigrid.farama.org/main/environments/minigrid/DoorKeyEnv/)
