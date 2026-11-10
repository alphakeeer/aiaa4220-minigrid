"""Train and evaluate the MiniGrid baseline and memory policies."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import random
import subprocess
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import distributions, version
from pathlib import Path

import gymnasium as gym
import minigrid  # Registers environment IDs.
import numpy as np
import torch
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.logger import configure
from stable_baselines3.common.vec_env import VecEnv

from aiaa_minigrid.budgeted_ppo import BudgetedPPO, BudgetedRecurrentPPO, model_class_for
from aiaa_minigrid.control import RunControl, TrainingInterrupted, parse_deadline, write_json
from aiaa_minigrid.environments import make_env, make_policy_env
from aiaa_minigrid.model import MinigridFeaturesExtractor


def append_csv(path, rows, *, overwrite=False):
    if not rows:
        return

    new_file = overwrite or not path.exists()
    with path.open("w" if overwrite else "a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        if new_file:
            writer.writeheader()
        writer.writerows(rows)


def evaluate(model, env_id, seeds, deterministic, memory_mode="normal", control=None):
    # This entry point is CPU-only; preserve training RNGs across evaluation.
    rng = (
        random.getstate(),
        np.random.get_state(),
        torch.get_rng_state(),
    )
    was_training = model.policy.training
    env = None
    rows = []

    try:
        method = getattr(model, "experiment_method", "baseline")
        recurrent = isinstance(model, BudgetedRecurrentPPO)
        env = make_policy_env(env_id, method)
        vector = isinstance(env, VecEnv)

        for seed in seeds:
            if control is not None and control.stop_reason():
                raise TrainingInterrupted(control.stop_reason())
            if vector:
                env.seed(seed)
                obs = env.reset()
            else:
                obs, _ = env.reset(seed=seed)
            state = None
            episode_start = np.ones(1, dtype=bool)
            total_return, steps = 0.0, 0
            terminated = truncated = False

            while not (terminated or truncated):
                if recurrent:
                    if memory_mode == "reset_each_step":
                        state = None
                        episode_start[:] = True
                    action, state = model.predict(
                        obs, state=state, episode_start=episode_start,
                        deterministic=deterministic,
                    )
                    episode_start[:] = False
                else:
                    action, _ = model.predict(obs, deterministic=deterministic)
                if vector:
                    obs, rewards, _, infos = env.step(np.asarray(action).reshape(1))
                    info = infos[0]
                    reward = info["diagnostics"]["original_reward"]
                    terminated = info["diagnostics"]["terminated"]
                    truncated = info["diagnostics"]["truncated"]
                else:
                    obs, reward, terminated, truncated, info = env.step(
                        int(np.asarray(action).item())
                    )
                total_return += float(reward)
                steps += 1

            rows.append({
                "env_id": env_id,
                "episode_seed": seed,
                "success": int(terminated and total_return > 0),
                "return": total_return,
                "steps": steps,
                "terminated": bool(terminated),
                "truncated": bool(truncated),
                "first_key_step": info["diagnostics"]["first_key_step"],
                "first_door_step": info["diagnostics"]["first_door_step"],
            })
    finally:
        if env is not None:
            env.close()

        random.setstate(rng[0])
        np.random.set_state(rng[1])
        torch.set_rng_state(rng[2])
        model.policy.set_training_mode(was_training)

    return rows


def summarize(rows):
    successful_steps = [
        row["steps"] for row in rows if row["success"]
    ]
    return {
        "episodes": len(rows),
        "success_rate": float(
            np.mean([row["success"] for row in rows])
        ),
        "mean_return": float(
            np.mean([row["return"] for row in rows])
        ),
        "median_successful_steps": (
            float(np.median(successful_steps))
            if successful_steps else None
        ),
    }


class FixedEvaluation(BaseCallback):
    def __init__(self, config, seeds, output):
        super().__init__()
        self.config = config
        self.seeds = seeds
        self.output = output
        self.evaluation_seconds = 0.0
        self.curve = []

    def record(self, model, env_id, split):
        started = time.perf_counter()

        context = {
            "method": self.config["method"],
            "memory_mode": "normal",
            "train_seed": self.config["seed"],
            "checkpoint_step": model.num_timesteps,
            "policy_update_step": model.policy_update_step,
            "eval_split": split,
        }

        episodes = evaluate(
            model,
            env_id,
            self.seeds[split],
            self.config["eval_deterministic"],
            control=model.run_control,
        )

        append_csv(
            self.output / "evaluation.csv",
            [{**context, **episode} for episode in episodes],
        )

        summary = summarize(episodes)

        if split == "development":
            point = {
                **context,
                "env_id": env_id,
                **summary,
            }
            self.curve.append(point)
            append_csv(
                self.output / "learning_curve.csv", [point]
            )

        print(
            f"Eval step={model.num_timesteps}, "
            f"updated={model.policy_update_step}, "
            f"split={split}, env={env_id}, "
            f"success={summary['success_rate']:.3f}",
            flush=True,
        )

        self.evaluation_seconds += time.perf_counter() - started
        return summary

    def _on_training_start(self):
        if self.config["eval_at_start"]:
            self.record(
                self.model,
                self.config["train_env_id"],
                "development",
            )

    def _on_step(self):
        step = self.model.num_timesteps
        if self.model.run_control is not None and self.model.run_control.stop_reason():
            # Finish the current rollout and update before the cooperative stop.
            return True

        # The final checkpoint must wait until the final PPO update.
        if (
            step < self.config["total_steps"]
            and step % self.config["checkpoint_interval"] == 0
        ):
            self.model.save(
                self.output / "checkpoints" / f"ppo_{step}.zip"
            )
            self.record(
                self.model,
                self.config["train_env_id"],
                "development",
            )

        return True


def load_config(args, root):
    path = args.config

    # First try the working directory, then the repository root.
    if not path.is_absolute() and not path.is_file():
        path = root / path

    path = path.resolve()
    config = json.loads(path.read_text(encoding="utf-8"))

    if args.seed is not None:
        config["seed"] = args.seed

    if args.total_steps is not None:
        if args.total_steps != config["total_steps"]:
            config["purpose"] = "validation"
        config["total_steps"] = args.total_steps

    # Defaults preserve compatibility with the old smoke configuration.
    config.setdefault("exact_budget", False)
    config.setdefault("eval_at_start", False)
    config.setdefault("eval_deterministic", True)
    config.setdefault("n_envs", 1)
    config.setdefault("method", "baseline")
    if config["method"] not in {"baseline", "recurrent", "frame_stack", "recurrent_mixed", "capacity_control"}:
        raise ValueError("Unknown policy method")
    if config["method"] == "recurrent_mixed" and config.get("training_sizes") != [6, 7]:
        raise ValueError("The mixed-size experiment requires training_sizes=[6, 7]")
    if "training_sizes" in config and config["method"] != "recurrent_mixed":
        raise ValueError("training_sizes belongs to the mixed-size experiment")
    warmup = config.get("training_warmup_steps", 0)
    if type(warmup) is not int or warmup < 0:
        raise ValueError("training_warmup_steps must be a nonnegative integer")
    if warmup and config["method"] != "recurrent_mixed":
        raise ValueError("Warmup applies only to mixed-size recurrent training")
    if config["method"] == "frame_stack" and config.get("frame_stack", 4) != 4:
        raise ValueError("The frame-stack comparison uses exactly four frames")

    if getattr(args, "eval_episodes", None) is not None:
        config["purpose"] = "validation"
        config["eval_episodes"] = args.eval_episodes

    if config["device"] != "cpu" or config["n_envs"] != 1:
        raise ValueError(
            "This baseline supports CPU with one training environment"
        )

    for name in (
        "total_steps",
        "eval_episodes",
        "checkpoint_interval",
        "torch_threads",
    ):
        if type(config[name]) is not int or config[name] <= 0:
            raise ValueError(f"{name} must be a positive integer")

    if (
        "training_seeds" in config
        and config["seed"] not in config["training_seeds"]
    ):
        raise ValueError("--seed must belong to training_seeds")

    n_steps = config["ppo"]["n_steps"]
    if n_steps < 2 or config["total_steps"] < 2:
        raise ValueError(
            "Training and rollout budgets must be at least 2"
        )

    remainder = config["total_steps"] % n_steps
    if config["exact_budget"] and remainder == 1:
        raise ValueError(
            "Choose a budget whose last rollout has at least 2 steps"
        )

    if "eval_seeds_file" in config:
        # Resolve relative to the configuration file, not the terminal.
        seeds_path = path.parent / config["eval_seeds_file"]
        seeds = json.loads(
            seeds_path.read_text(encoding="utf-8")
        )

        if getattr(args, "eval_episodes", None) is not None:
            seeds = {split: values[:args.eval_episodes] for split, values in seeds.items()}

        if set(seeds) != {"development", "final_test"}:
            raise ValueError(
                "Seed file must contain development and final_test"
            )

        if set(seeds["development"]) & set(seeds["final_test"]):
            raise ValueError(
                "Development and final-test seed lists overlap"
            )
    else:
        start = config["eval_seed_start"]
        values = list(
            range(start, start + config["eval_episodes"])
        )
        seeds = {
            "development": values,
            "final_test": values.copy(),
        }

    for split, values in seeds.items():
        if (
            len(values) != config["eval_episodes"]
            or len(set(values)) != len(values)
        ):
            raise ValueError(
                f"Incorrect seed count or duplicate seeds: {split}"
            )

        if any(type(seed) is not int or seed < 0 for seed in values):
            raise ValueError(f"Invalid episode seed: {split}")

    return config, seeds


def main():
    root = Path(__file__).resolve().parents[2]

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=root / "configs/ppo_baseline_smoke.json",
    )
    parser.add_argument("--seed", type=int)
    parser.add_argument("--total-steps", type=int)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--eval-episodes", type=int, help="Validation-only evaluation count")
    parser.add_argument("--heartbeat", type=Path)
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--deadline", type=parse_deadline)
    args = parser.parse_args()

    config, seeds = load_config(args, root)
    torch.set_num_threads(config["torch_threads"])

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )
    output = args.output_dir or (
        root / "runs" / f"{config['method']}_{stamp}_seed{config['seed']}"
    )
    output.mkdir(parents=True, exist_ok=False)
    (output / "checkpoints").mkdir()

    write_json(output / "config.json", config)
    write_json(output / "eval_seeds.json", seeds)
    control = RunControl(output, args.heartbeat, args.stop_file, deadline=args.deadline)
    write_json(output / "status.json", {"status": "initializing"})

    def git(*arguments):
        return subprocess.check_output(
            ["git", "-C", str(root), *arguments],
            text=True,
            encoding="utf-8",
        ).strip()

    write_json(output / "metadata.json", {
        "started_at_utc": stamp,
        "purpose": config["purpose"],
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
            file.name: hashlib.sha256(file.read_bytes()).hexdigest()
            for file in sorted(
                Path(__file__).parent.glob("*.py")
            )
        },
        "packages": {
            name: version(name)
            for name in (
                "minigrid",
                "gymnasium",
                "stable-baselines3",
                "torch",
                "numpy",
                "tensorboard",
                "sb3-contrib",
            )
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

    train_env = make_policy_env(
        config["train_env_id"],
        config["method"],
        output / "train.monitor.csv",
        mixed_sizes=config["method"] == "recurrent_mixed",
        warmup_steps=config.get("training_warmup_steps", 0),
    )
    model = None

    try:
        model_class = model_class_for(config["method"])
        recurrent = model_class is BudgetedRecurrentPPO
        policy_kwargs = {
            "features_extractor_class": MinigridFeaturesExtractor,
            "features_extractor_kwargs": {"features_dim": config["features_dim"]},
            "normalize_images": config["normalize_images"],
        }
        if config["method"] == "capacity_control":
            policy_kwargs["net_arch"] = config["policy_net_arch"]
        if recurrent:
            policy_kwargs.update(config["recurrent"])
        model = model_class(
            "CnnLstmPolicy" if recurrent else "CnnPolicy",
            train_env,
            seed=config["seed"],
            device=config["device"],
            exact_budget=config["exact_budget"],
            policy_kwargs=policy_kwargs,
            verbose=1,
            **config["ppo"],
        )
        model.experiment_method = config["method"]
        model.run_control = control

        model.set_logger(
            configure(
                str(output), ["stdout", "csv", "tensorboard"]
            )
        )

        initial = {
            name: value.detach().clone()
            for name, value in model.policy.named_parameters()
        }

        callback = FixedEvaluation(config, seeds, output)

        print(
            f"Starting {config['purpose']} run: {output.resolve()}",
            flush=True,
        )

        started = time.perf_counter()
        model.learn(
            total_timesteps=config["total_steps"],
            callback=callback,
        )
        training_seconds = (
            time.perf_counter()
            - started
            - callback.evaluation_seconds
        )
        model.logger.dump(step=model.num_timesteps)

        if (
            config["exact_budget"]
            and model.num_timesteps != config["total_steps"]
        ):
            raise RuntimeError(
                "Actual training steps do not match the exact budget"
            )

        if model.policy_update_step != model.num_timesteps:
            raise RuntimeError(
                "The final rollout was not used for an update"
            )

        finite = all(
            bool(torch.isfinite(p).all())
            for p in model.policy.parameters()
        )
        changed = any(
            not torch.equal(initial[name], p)
            for name, p in model.policy.named_parameters()
        )

        if not finite or not changed:
            raise RuntimeError(
                f"Invalid policy: finite={finite}, changed={changed}"
            )

        model.save(output / "final_model.zip")
        model.save(
            output / "checkpoints"
            / f"ppo_{model.num_timesteps}.zip"
        )

        restored = model_class.load(
            output / "final_model.zip", device="cpu"
        )
        restored.run_control = control

        for name, value in model.policy.state_dict().items():
            if not torch.equal(
                value, restored.policy.state_dict()[name]
            ):
                raise RuntimeError(f"Checkpoint mismatch: {name}")

        if (
            restored.num_timesteps,
            restored.policy_update_step,
        ) != (
            model.num_timesteps,
            model.policy_update_step,
        ):
            raise RuntimeError(
                "Checkpoint step counters do not match"
            )

        # Evaluate the final policy only after its last PPO update.
        callback.record(
            restored, config["train_env_id"], "development"
        )

        final = {
            env_id: callback.record(
                restored, env_id, "final_test"
            )
            for env_id in config["eval_env_ids"]
        }

        xs = [
            point["checkpoint_step"]
            for point in callback.curve
        ]
        ys = [
            point["success_rate"]
            for point in callback.curve
        ]

        auc = (
            float(np.trapz(ys, xs) / model.num_timesteps)
            if xs[0] == 0 else None
        )
        first_80 = next(
            (x for x, y in zip(xs, ys) if y >= 0.8),
            None,
        )

        summary = {
            "status": "completed",
            "method": config["method"],
            "parameter_count": sum(p.numel() for p in model.policy.parameters()),
            "training_steps_by_grid_size": (
                train_env.get_attr("steps_by_size")[0] if isinstance(train_env, VecEnv)
                else train_env.get_wrapper_attr("steps_by_size")
            ),
            "purpose": config["purpose"],
            "seed": config["seed"],
            "requested_steps": config["total_steps"],
            "actual_steps": model.num_timesteps,
            "policy_update_step": model.policy_update_step,
            "update_rollout_sizes": model.update_rollout_sizes,
            "policy_parameters_finite": finite,
            "policy_parameters_changed": changed,
            "checkpoint_reload_verified": True,
            "training_seconds": training_seconds,
            "evaluation_seconds": callback.evaluation_seconds,
            "training_and_evaluation_seconds": (
                training_seconds + callback.evaluation_seconds
            ),
            "workflow_wall_seconds": time.perf_counter() - started,
            "development_auc_normalized": auc,
            "steps_to_first_80_percent": first_80,
            "final_evaluation": final,
        }

        write_json(output / "summary.json", summary)
        write_json(output / "status.json", {"status": "completed", "actual_steps": model.num_timesteps})
        print(
            json.dumps(summary, indent=2, allow_nan=False),
            flush=True,
        )

    except TrainingInterrupted as error:
        if model is not None:
            model.save(output / "interrupted_model.zip")
        write_json(output / "status.json", {
            "status": "interrupted", "reason": str(error),
            "actual_steps": model.num_timesteps if model else 0,
            "policy_update_step": model.policy_update_step if model else 0,
        })
        raise SystemExit(2) from error
    except Exception as error:
        write_json(output / "status.json", {"status": "failed", "reason": repr(error)})
        raise
    finally:
        train_env.close()
        if model is not None and hasattr(model, "_logger"):
            model.logger.close()


if __name__ == "__main__":
    main()
