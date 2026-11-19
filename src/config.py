"""Load experiment settings and fixed evaluation episode lists."""

import json
from pathlib import Path

from src.algorithms import canonical_method

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_config(args, root=PROJECT_ROOT):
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
    config["method"] = canonical_method(config.get("method", "baseline"))
    if config["method"] not in {"baseline", "recurrent", "frame_stack", "recurrent_mixed", "capacity_control"}:
        raise ValueError("Unknown policy method")
    if config["method"] == "recurrent_mixed" and config.get("training_sizes") != [6, 7]:
        raise ValueError("The mixed-size experiment requires training_sizes=[6, 7]")
    if "training_sizes" in config and (
        config["training_sizes"] != [6, 7]
        or config["method"] not in {"baseline", "recurrent_mixed"}
        or config["train_env_id"] != "MiniGrid-DoorKey-6x6-v0"
    ):
        raise ValueError("Mixed-size training requires DoorKey 6x6 and training_sizes=[6, 7]")
    warmup = config.get("training_warmup_steps", 0)
    if type(warmup) is not int or warmup < 0:
        raise ValueError("training_warmup_steps must be a nonnegative integer")
    if warmup and "training_sizes" not in config:
        raise ValueError("Warmup applies only to mixed-size training")
    if config["method"] == "frame_stack" and config.get("frame_stack", 4) != 4:
        raise ValueError("The frame-stack comparison uses exactly four frames")
    encoding = config.get("observation_encoding", "ordinal")
    if encoding not in {"ordinal", "one_hot"} or (
        encoding == "one_hot" and (config["method"] == "frame_stack" or config["normalize_images"])
    ):
        raise ValueError("One-hot encoding requires unstacked and unnormalized MiniGrid observations")
    if config.get("mask_training") and (
        config["method"] != "recurrent_mixed" or config["normalize_images"] or config["ppo"]["use_sde"]
    ):
        raise ValueError("Training masks require unnormalized recurrent DoorKey inputs and categorical sampling")

    if getattr(args, "eval_episodes", None) is not None:
        config["purpose"] = "validation"
        config["eval_episodes"] = args.eval_episodes

    if config["method"] in {"recurrent", "recurrent_mixed"}:
        recurrent = config["recurrent"]
        for name in ("lstm_hidden_size", "n_lstm_layers"):
            if type(recurrent[name]) is not int or recurrent[name] <= 0:
                raise ValueError(f"recurrent.{name} must be a positive integer")
        if (
            recurrent["shared_lstm"] is not False
            or recurrent["enable_critic_lstm"] is not True
        ):
            raise ValueError("Recurrent methods require independent actor and critic LSTMs")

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

    # Contrib normalizes advantages in every minibatch. A singleton minibatch
    # has undefined sample standard deviation, even in a larger rollout.
    if config["method"] in {"recurrent", "recurrent_mixed"}:
        batch_size = config["ppo"]["batch_size"]
        if type(batch_size) is not int or batch_size < 2:
            raise ValueError("Recurrent batch_size must be an integer >= 2")
        rollout_sizes = [n_steps]
        if config["exact_budget"] and remainder:
            rollout_sizes.append(remainder)
        if any(size % batch_size == 1 for size in rollout_sizes):
            raise ValueError("A recurrent rollout would leave a singleton minibatch")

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
