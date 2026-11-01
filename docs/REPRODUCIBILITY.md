# Reproducibility Record

The complete shared installation specification is `environment.yml`; see
[`ENVIRONMENT.md`](ENVIRONMENT.md) for instructions and
[`ENVIRONMENT_VALIDATION.md`](ENVIRONMENT_VALIDATION.md) for validation evidence.
`pyproject.toml` is package metadata only. Upstream source provenance is recorded
below.

Keep the shared YAML portable. Save platform-specific installed snapshots with
reported runs instead of replacing it with a local Conda export. The final
reported-run metadata below are still pending.

Before the final runs, record:

- Python version;
- operating system and hardware;
- exact package versions and lockfile;
- MiniGrid upstream repository and commit;
- Git commit for this repository;
- training and evaluation seeds;
- commands used to train, evaluate, and generate figures;
- any deviation from the course handbook and the reason.

## Upstream sources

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
