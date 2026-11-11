# Reproducibility Record

The complete shared installation specification is `environment.yml`; see
[`ENVIRONMENT.md`](ENVIRONMENT.md) for instructions and
[`ENVIRONMENT_VALIDATION.md`](ENVIRONMENT_VALIDATION.md) for validation evidence.
`pyproject.toml` is package metadata only. Upstream source provenance is recorded
below.

Keep the shared YAML portable. Save platform-specific installed snapshots with
reported runs instead of replacing it with a local Conda export. The three
formal baseline runs have been inspected and are recorded below; complete
three-seed recurrent results and final reporting artifacts remain pending. The
[local seed-1 case study](../results/summary/seed1_comparison/REPORT.md) records
the completed Linux/WSL pair, including its actual commits and dirty flags. Short recurrent
validation runs are recorded separately in `ENVIRONMENT_VALIDATION.md`.

Before the final runs, record:

- Python version;
- operating system and hardware;
- exact package versions and lockfile;
- MiniGrid upstream repository and commit;
- Git commit for this repository;
- training and evaluation seeds;
- commands used to train, evaluate, and generate figures;
- any deviation from the course handbook and the reason.

## Formal baseline run provenance

Checked on 2026-11-06. Each directory below is under the ignored local `runs/`
folder. The timestamps in directory names are UTC. Retain the original
`metadata.json`, `config.json`, `eval_seeds.json`, CSV files, and model files
together; they are not included in a repository clone.

| Training seed | Local run directory | Recorded Git commit | Recorded `git_dirty` |
|---|---|---|---|
| 0 | `ppo_20261105T151501213639Z_seed0` | `add2878fc33bce85720ea1102f6647f56fc0ca43` | `true` |
| 1 | `ppo_20261105T154844375209Z_seed1` | `89f0464ea41df637bbc084d16d10169a22f02688` | `false` |
| 2 | `ppo_20261105T161923499229Z_seed2` | `89f0464ea41df637bbc084d16d10169a22f02688` | `true` |

The recorded source-hash dictionaries are identical across all three runs,
including `train.py`, `budgeted_ppo.py`, and `model.py`. Effective configurations
differ only in `seed`; core package versions, device/thread settings, and
evaluation lists match. For seed 0, inspection additionally verified source
content against its recorded commit after line-ending normalization and the
configuration against the committed formal configuration. Preserve the actual
dirty flags rather than rewriting them as clean runs.

Shared execution metadata:

- Platform string: `Windows-10-10.0.26200-SP0`; native Windows Conda environment
  named `minigrid`, rather than WSL execution.
- Python: 3.11.18, conda-forge, 64-bit.
- Processor string: `Intel64 Family 6 Model 183 Stepping 1, GenuineIntel`;
  32 logical CPUs reported. Training used CPU, one environment, and one PyTorch
  thread. The processor string is not a verified retail CPU model name.
- Core packages: MiniGrid 3.1.0, Gymnasium 1.2.2, Stable-Baselines3 2.7.1,
  PyTorch 2.5.1, NumPy 1.26.4, TensorBoard 2.20.0.
- Configuration: `configs/ppo_baseline.json`, with one invocation for each
  training seed 0, 1, and 2; commands are in the
  [root README](../README.md#run-the-full-baseline).
- Budget: exactly 1,000,000 transitions per run, including the final 576-step
  update. Each run has 20 checkpoints, 21 development curve points, and 2,300
  per-episode evaluation records.
- Evaluation lists: development `1000000-1000099`; final test
  `2000000-2000099`, used separately for 6x6 and 8x8. Every episode is explicitly
  reset with its seed and evaluated with deterministic actions.
- Recorded evaluation-seed hash:
  `3abc179ad1564c7da065ba0beb944a6121ec0f3890d9dce4d8fb4219446ebc00`.

The recorded core-package list is not a complete transitive dependency lock.
Retain a full installed-environment export for the submission, as described in
`ENVIRONMENT.md`. Reusable cross-seed aggregation, plot-generation, and
trajectory/video commands remain to be added. The checked numerical results,
statistical definitions, and initial interpretation are in
[`ENVIRONMENT_VALIDATION.md`](ENVIRONMENT_VALIDATION.md#three-seed-baseline-results).

## Source-layout change

The 2026-11-11 layout refactor changed the entry point to `python train.py` and
moved reusable modules under `src/`. The formal baseline provenance above
continues to describe the original runs and their original source layout.

New run metadata uses repository-relative source paths and covers the root CLI
plus all Python modules under `src/`. Hash dictionaries therefore differ from
pre-refactor runs even though baseline behavior was preserved. The
[refactor validation](ENVIRONMENT_VALIDATION.md#source-layout-refactor-validation)
records exact smoke weight/result parity and old-checkpoint restoration.
Load earlier baseline models with `src.checkpoints.load_baseline_checkpoint`;
the saved architectures, parameters, and archives are preserved.

## Upstream sources

### Recurrent training implementation

Install `sb3-contrib==2.7.0` from PyPI as specified in `environment.yml`.
This is the MIT-licensed Stable-Baselines3 contrib package, not a MiniGrid
checkpoint or task-specific solution. We use its `RecurrentPPO`,
`CnnLstmPolicy`, recurrent rollout buffer, masked sequence losses and timeout
handling. PyTorch supplies the LSTM layers. No upstream checkout or source
modification is required. Our adapter in `src/algorithms/recurrent_ppo.py`
adds exact-budget collection and update-step accounting.

- [Documentation](https://sb3-contrib.readthedocs.io/en/v2.7.0/modules/ppo_recurrent.html)
- [Versioned source](https://github.com/Stable-Baselines-Team/stable-baselines3-contrib/tree/v2.7.0)
- [License](https://github.com/Stable-Baselines-Team/stable-baselines3-contrib/blob/v2.7.0/LICENSE)

Recurrent run metadata records the SB3-Contrib version in addition to the core
package versions. Saved models carry `experiment_method` so the shared loader
chooses the correct algorithm. Earlier baseline archives without this field
still load as baseline models. Recurrent evaluation passes actor hidden/cell
state explicitly; critic state is used during training and value prediction,
not needed for selecting actions in evaluation.

### MiniGrid reference snapshot

The MiniGrid source snapshot is included as ordinary files in the main repository
under `repos/Minigrid/`. It has no nested Git repository and requires no separate
clone or submodule initialization after pulling this project.

- Upstream: <https://github.com/Farama-Foundation/Minigrid>
- Release: `v3.1.0`
- Commit: `90928729376741a41222a257911343b97103b548`
- License: Apache-2.0, as stated in the retained
  [`LICENSE`](../repos/Minigrid/LICENSE) at that commit.
- Source changes: none; only the upstream `.git` metadata was excluded.
- Relevant tutorial: `repos/Minigrid/docs/content/training.md`.

The environment installs the pinned `minigrid==3.1.0` package from PyPI. The
included source is the reference snapshot; changes to it do not automatically
change the installed package. Record any later source modifications and changes
to the installation method here.
