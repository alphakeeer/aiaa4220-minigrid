# Shared MiniGrid experiment data

## Primary comparison

This directory contains the six macOS runs used for the course comparison.
CNN/PPO and single-size PPO-LSTM each trained seeds 0, 1 and 2 on 6×6 DoorKey
for exactly 1,000,000 steps. Both used the same deterministic evaluation
protocol and 100 final episodes per seed on each of 6×6 and zero-shot 8×8.

- Use each run's `evaluation.csv` and filter `eval_split == final_test` for
  final metrics. For paired analysis, match `train_seed`, `env_id` and
  `episode_seed`.
- Use `learning_curve.csv` for the 21 fixed 6×6 development points per run.
  The run's configuration, episode lists, metadata and summary are included.
- [Aggregate metrics](aggregate.csv) and [memory reset results](memory_reset.csv)
  cover the broader macOS memory experiment. Frame stacking and memory reset
  are supporting comparisons.
- Each run directory retains its original name from
  `runs/memory_formal_20261110/`. The [experiment history](../../../EXPERIMENT_HISTORY.md)
  explains the separate Windows, WSL and macOS cohorts.

## Checkpoints and follow-up datasets

Download both attachments from the [experiment data release](https://github.com/alphakeeer/aiaa4220-minigrid/releases/tag/experiment-data-20261119).
Teammates need access to the private repository.

| Attachment | Use |
|---|---|
| `minigrid-followup-experiments.tar.gz` | Three-seed curriculum and encoding comparisons, diagnostic trajectories and final checkpoints for all five methods, including all six primary models. |
| `minigrid-five-seed-evaluation.tar.gz` | Final five-seed evaluation, frozen map and checkpoint manifests, and all five final one-hot checkpoints. |

Extract each archive into its own directory. Each contains its own source
snapshot and run tree. For primary analyses that need both raw rows and final
checkpoints, copy the six run folders from this directory into
`runs/memory_formal_20261110/` within the extracted follow-up archive,
merging them with its existing run folders. The CSVs can also be analyzed
directly from this directory without downloading any models.

Verify the tracked data with `shasum -a 256 -c SHA256SUMS` from this directory.
The release notes list SHA-256 checksums for the compressed attachments.
