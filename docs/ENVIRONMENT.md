# Shared environment setup

## Installation contract

`environment.yml` is the complete environment definition for the team. It
installs Python, the training and analysis dependencies, development tools, and
this repository's editable Python package in one command. Run it from the
repository root after installing Conda or Miniforge:

```bash
conda env create --file environment.yml
```

The YAML creates an environment named `minigrid`. Activate it to work:

```bash
conda activate minigrid
```

The creation command is for a new environment. If a failed installation leaves
this project environment behind, remove only that environment with
`conda env remove -n minigrid`, then repeat creation. Do not remove a
working environment containing other work.

## Python and native dependencies

Our code is a Python application. PyTorch, NumPy, pygame-ce and several other
dependencies contain C/C++ or other native components, but the shared setup
installs their precompiled binaries. Neither team member needs to build C++,
install CMake, or install a CUDA toolkit.

Conda supplies Python, the CPU PyTorch build, NumPy, and their native runtime
libraries. Its resolver chooses builds compatible with the host. Pip then
installs the remaining packages from binary wheels; `--only-binary=:all:` avoids
silently falling back to native source compilation. The local editable package
is built from our Python source and contains no native extensions.

`pyproject.toml` remains only for Python package metadata and the setuptools build
backend. It is not an alternative environment definition. There is no separate
requirements lock that a partner must apply after the YAML.

The Conda environment is named `minigrid`; the local Python distribution remains
`aiaa4220-minigrid`. Reusable code is imported from `src`, and the command-line
entry point is `python train.py` from the repository root. The distribution name
does not control the Conda environment name.

After pulling a change to the package layout into an existing environment,
refresh the editable installation with
`python -m pip install --no-deps --no-build-isolation -e .`.
A fresh YAML installation already includes this step.

## Compatibility choices

The shared target is Linux x86_64, including WSL2. The YAML contains no Ubuntu
release, absolute path, glibc pin, CUDA version, GPU driver requirement, or exact
Conda build hash. The `cpu*` selector chooses the PyTorch CPU variant, not a
machine-specific build. GPU hardware is optional and is not used by this shared
environment.

| Component | Shared version | Reason |
|---|---|---|
| Python | 3.11.x | Common interpreter line; Conda selects a compatible patch/build |
| PyTorch | 2.5.1, CPU | Precompiled CPU packages, independent of NVIDIA drivers |
| NumPy | 1.26.4 | Conservative shared numerical stack |
| MiniGrid | 3.1.0 | Course requirement: MiniGrid 3.1.x |
| Gymnasium | 1.2.2 | Within SB3's >=0.29.1,<1.3.0 range |
| Stable-Baselines3 | 2.7.1 | PPO; accepts PyTorch >=2.3,<3.0 |
| SB3-Contrib | 2.7.0 | RecurrentPPO; accepts SB3 >=2.7.0,<3.0 |
| pygame-ce | 2.5.6 | MiniGrid rendering |
| pandas / Matplotlib | 2.2.3 / 3.10.7 | Results and figures |
| TensorBoard | 2.20.0 | Training diagnostics |
| imageio / imageio-ffmpeg | 2.37.0 / 0.6.0 | Video export with a bundled FFmpeg binary |
| pytest | 8.4.2 | Development checks |

The Python patch version and native/transitive package builds can differ across
machines. This is intentional: a shared installation specification is not an
OS-specific binary snapshot. Record the actual installed environment for each
reported run. Bitwise-identical training results across operating systems or
hardware are not implied.

If GPU acceleration becomes necessary after timing the baseline, define and
validate a separate optional GPU environment. Keep the CPU installation usable
and record the chosen device consistently in all compared experiments.

## Validation

Completed installation checks are recorded in
[`ENVIRONMENT_VALIDATION.md`](ENVIRONMENT_VALIDATION.md).
The baseline training entry point and smoke configuration are described in the
[project README](../README.md#run-the-baseline-smoke-experiment).

## Reproducing reported experiments

Keep this portable YAML under version control. Before reported training, save an
installed snapshot with the run metadata, for example:

```bash
mkdir -p docs/results/raw/environment
conda env export -n minigrid > docs/results/raw/environment/installed.yml
conda run -n minigrid python -m pip freeze --all > docs/results/raw/environment/pip-freeze.txt
git rev-parse HEAD > docs/results/raw/environment/project-commit.txt
```

Use a separate snapshot for each reported environment, record hardware and
configuration alongside it, and associate runs with that snapshot. The exported
snapshot may include platform-specific builds or local paths; do not replace the
portable root YAML with that export.

## Official references

- [Conda environment files and pip dependencies](https://docs.conda.io/projects/conda/en/latest/user-guide/tasks/manage-environments.html)
- [Conda-forge PyTorch packages](https://anaconda.org/conda-forge/pytorch)
- [SB3 2.7.1 dependency metadata](https://pypi.org/pypi/stable-baselines3/2.7.1/json)
- [MiniGrid 3.1.0 dependency metadata](https://pypi.org/pypi/minigrid/3.1.0/json)
- [Upstream source provenance](REPRODUCIBILITY.md#upstream-sources)
