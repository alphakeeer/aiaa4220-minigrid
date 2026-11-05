"""Train the official CNN/PPO baseline and save a final evaluation."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import gymnasium as gym
import minigrid  # Registers MiniGrid environment IDs.
import numpy as np
import torch
from minigrid.wrappers import ImgObsWrapper
from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import CheckpointCallback, EvalCallback
from stable_baselines3.common.logger import configure
from stable_baselines3.common.monitor import Monitor
from stable_baselines3.common.vec_env import DummyVecEnv, VecTransposeImage

from aiaa_minigrid.model import MinigridFeaturesExtractor


def make_env(env_id: str, monitor_file: Path | None = None) -> Monitor:
    filename = str(monitor_file) if monitor_file is not None else None
    return Monitor(ImgObsWrapper(gym.make(env_id)), filename=filename)


def evaluate(model: PPO, env_id: str, seeds: range) -> list[dict]:
    """Evaluate each final episode from its own fixed environment seed."""
    env = make_env(env_id)
    rows = []
    try:
        for seed in seeds:
            obs, _ = env.reset(seed=seed)
            total_return, steps = 0.0, 0
            terminated = truncated = False
            while not (terminated or truncated):
                action, _ = model.predict(obs, deterministic=True)
                obs, reward, terminated, truncated, _ = env.step(int(action))
                total_return += float(reward)
                steps += 1
            rows.append({
                "env_id": env_id, "episode_seed": seed,
                "return": total_return, "steps": steps,
                "success": int(terminated and total_return > 0),
                "terminated": bool(terminated), "truncated": bool(truncated),
            })
    finally:
        env.close()
    return rows


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=root / "configs/ppo_baseline_smoke.json")
    parser.add_argument("--seed", type=int)
    parser.add_argument("--total-steps", type=int)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    for name in ("seed", "total_steps"):
        if getattr(args, name) is not None:
            config[name] = getattr(args, name)
    for name in ("total_steps", "eval_episodes", "checkpoint_interval", "torch_threads"):
        if config[name] <= 0:
            parser.error(f"{name} must be positive")
    if config["total_steps"] % config["ppo"]["n_steps"]:
        print("Note: SB3 completes full rollouts; actual steps may exceed the request.", flush=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = args.output_dir or root / "runs" / f"ppo_{stamp}_seed{config['seed']}"
    output.mkdir(parents=True, exist_ok=False)
    torch.set_num_threads(config["torch_threads"])
    write_json(output / "config.json", config)
    git_commit = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
    git_dirty = bool(subprocess.check_output(["git", "-C", str(root), "status", "--porcelain"], text=True).strip())
    write_json(output / "metadata.json", {
        "started_at_utc": stamp, "purpose": config["purpose"],
        "command": sys.argv, "python": sys.version, "executable": sys.executable,
        "platform": platform.platform(), "processor": platform.processor(),
        "logical_cpus": os.cpu_count(), "torch_threads": torch.get_num_threads(),
        "device": config["device"], "git_commit": git_commit, "git_dirty": git_dirty,
        "config_sha256": hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
        "source_sha256": {
            name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
            for name in ("train.py", "model.py")
        },
        "packages": {name: version(name) for name in (
            "minigrid", "gymnasium", "stable-baselines3", "torch", "numpy", "tensorboard"
        )},
    })

    train_env = make_env(config["train_env_id"], output / "train.monitor.csv")
    eval_env = VecTransposeImage(DummyVecEnv([lambda: make_env(config["train_env_id"])]))
    # Periodic evaluations use a reproducible stream of layouts. Final
    # evaluation below resets every episode with its explicit seed.
    eval_env.seed(config["eval_seed_start"])
    try:
        model = PPO(
            "CnnPolicy", train_env, seed=config["seed"], device=config["device"],
            policy_kwargs={
                "features_extractor_class": MinigridFeaturesExtractor,
                "features_extractor_kwargs": {"features_dim": config["features_dim"]},
                "normalize_images": config["normalize_images"],
            },
            verbose=1, **config["ppo"],
        )
        model.set_logger(configure(str(output), ["stdout", "csv", "tensorboard"]))
        initial_parameters = {name: value.detach().clone() for name, value in model.policy.named_parameters()}
        callbacks = [
            CheckpointCallback(
                save_freq=config["checkpoint_interval"],
                save_path=str(output / "checkpoints"), name_prefix="ppo",
            ),
            EvalCallback(
                eval_env, eval_freq=config["checkpoint_interval"],
                n_eval_episodes=config["eval_episodes"], deterministic=True,
                log_path=str(output / "periodic_eval"), verbose=1,
            ),
        ]
        print(f"Starting {config['purpose']} run: {output.resolve()}", flush=True)
        started = time.perf_counter()
        model.learn(total_timesteps=config["total_steps"], callback=callbacks)
        training_seconds = time.perf_counter() - started
        finite = all(bool(torch.isfinite(value).all()) for value in model.policy.parameters())
        changed = any(not torch.equal(initial_parameters[name], value) for name, value in model.policy.named_parameters())
        if not finite or not changed:
            raise RuntimeError(f"Unexpected policy state: finite={finite}, parameters_changed={changed}")

        model.save(output / "final_model.zip")
        restored = PPO.load(output / "final_model.zip", device=config["device"])
        for name, value in model.policy.state_dict().items():
            if not torch.equal(value, restored.policy.state_dict()[name]):
                raise RuntimeError(f"Checkpoint did not restore {name}")
        if restored.num_timesteps != model.num_timesteps:
            raise RuntimeError("Checkpoint did not restore the training step count")

        rows = []
        summaries = {}
        seeds = range(config["eval_seed_start"], config["eval_seed_start"] + config["eval_episodes"])
        for env_id in config["eval_env_ids"]:
            episodes = evaluate(restored, env_id, seeds)
            rows.extend(episodes)
            successful_steps = [row["steps"] for row in episodes if row["success"]]
            summaries[env_id] = {
                "episodes": len(episodes),
                "success_rate": float(np.mean([row["success"] for row in episodes])),
                "mean_return": float(np.mean([row["return"] for row in episodes])),
                "median_successful_steps": float(np.median(successful_steps)) if successful_steps else None,
            }
        with (output / "evaluation.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        metrics = {
            name: float(value) if np.isfinite(value) else None
            for name, value in model.logger.name_to_value.items() if name.startswith("train/")
        }
        summary = {
            "purpose": config["purpose"], "seed": config["seed"],
            "requested_steps": config["total_steps"], "actual_steps": model.num_timesteps,
            "training_and_periodic_evaluation_seconds": training_seconds,
            "policy_parameters_finite": finite, "policy_parameters_changed": changed,
            "checkpoint_reload_verified": True, "final_training_metrics": metrics,
            "final_evaluation": summaries,
        }
        write_json(output / "summary.json", summary)
        print(json.dumps(summary, indent=2, allow_nan=False), flush=True)
    finally:
        train_env.close()
        eval_env.close()


if __name__ == "__main__":
    main()
