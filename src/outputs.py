"""Write experiment outputs and reproducibility metadata."""

import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
from importlib.metadata import distributions, version
from pathlib import Path

import torch

from src.config import PROJECT_ROOT


def write_json(path, data):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def append_csv(path, rows, *, overwrite=False):
    if not rows:
        return

    new_file = overwrite or not path.exists()
    with path.open("w" if overwrite else "a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        if new_file:
            writer.writeheader()
        writer.writerows(rows)


def write_metadata(output, config, seeds, stamp):
    def git(*arguments):
        return subprocess.check_output(
            ["git", "-C", str(PROJECT_ROOT), *arguments],
            text=True,
            encoding="utf-8",
        ).strip()

    packages = [
        "minigrid", "gymnasium", "stable-baselines3", "torch", "numpy", "tensorboard", "sb3-contrib",
    ]

    write_json(output / "metadata.json", {
        "started_at_utc": stamp,
        "purpose": config["purpose"],
        "method": config.get("method", "baseline"),
        "command": sys.argv,
        "python": sys.version,
        "executable": sys.executable,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "logical_cpus": os.cpu_count(),
        "device": config["device"],
        "torch_threads": torch.get_num_threads(),
        "git_commit": git("rev-parse", "HEAD"),
        "git_dirty": bool(git("status", "--porcelain")),
        "config_sha256": hashlib.sha256(
            json.dumps(config, sort_keys=True).encode()
        ).hexdigest(),
        "eval_seeds_sha256": hashlib.sha256(
            json.dumps(seeds, sort_keys=True).encode()
        ).hexdigest(),
        "source_sha256": {
            file.relative_to(PROJECT_ROOT).as_posix(): hashlib.sha256(
                file.read_bytes()
            ).hexdigest()
            for file in [PROJECT_ROOT / "train.py", *sorted(
                (PROJECT_ROOT / "src").rglob("*.py")
            )]
        },
        "packages": {
            name: version(name)
            for name in packages
        },
        "installed_packages": {
            package.metadata["Name"]: package.version
            for package in sorted(distributions(), key=lambda item: item.metadata["Name"].lower())
        },
        "timing_scope": (
            "Training-loop time excludes evaluation but includes "
            "logging/checkpoint overhead."
        ),
    })
