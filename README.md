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

The exact package versions, upstream commit, hardware, seeds, and final modification will be frozen in the repository before the reported runs.

## Repository map

```text
configs/       Experiment configurations and fixed evaluation episode seeds
src/           Reusable training, evaluation, metrics, and rollout code
results/       Raw results, summaries, and generated figures
artifacts/     Videos and optional large checkpoints
report/        Written report source and exports
slides/        Presentation source and exports
docs/          Protocol, decisions, contributions, and AI-use records
```

## Collaboration rules

1. Keep `main` reviewable and use short feature branches.
2. A reported result must include its configuration, seed, environment metadata, and Git commit.
3. Do not edit raw results by hand. Regenerate summaries and figures from scripts.
4. Record material AI assistance and verify generated content before submission.
5. Do not commit caches, TensorBoard logs, or large checkpoints to normal Git history.

## Current status

This is the initial project scaffold. The next setup step is to confirm the Python and dependency versions, implement the official baseline, and run a short smoke test before any full-budget experiment.

## Official references

- [MiniGrid repository](https://github.com/Farama-Foundation/Minigrid)
- [MiniGrid training tutorial](https://minigrid.farama.org/main/content/training/)
- [DoorKey environment](https://minigrid.farama.org/main/environments/minigrid/DoorKeyEnv/)
