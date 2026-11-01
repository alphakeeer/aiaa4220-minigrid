# Environment validation

Validation date: 2026-11-01.

## Scope

The shared target is Linux x86_64. Actual installation and runtime validation
passed on the available Ubuntu 24.04 / WSL2 host. This host is a
test machine, not a requirement in `environment.yml`.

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
After activating the `aiaa4220-minigrid` Conda environment, executed:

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
