"""Run training, checkpoint verification, and final evaluation for both methods."""

import json
import time
from datetime import datetime, timezone

import numpy as np
import torch
from stable_baselines3.common.logger import configure

from src.algorithms.ppo import BudgetedPPO
from src.checkpoints import load_checkpoint
from src.config import PROJECT_ROOT
from src.envs import make_env
from src.evaluation import FixedEvaluation
from src.models.cnn import MinigridFeaturesExtractor
from src.outputs import write_json, write_metadata


def run_training(config, seeds, output_dir=None):
    torch.set_num_threads(config["torch_threads"])
    method = config.get("method", "baseline")
    algorithm = BudgetedPPO
    policy = "CnnPolicy"
    prefix = "ppo"
    policy_kwargs = {
        "features_extractor_class": MinigridFeaturesExtractor,
        "features_extractor_kwargs": {"features_dim": config["features_dim"]},
        "normalize_images": config["normalize_images"],
    }
    if method == "ppo_lstm":
        from src.algorithms.recurrent_ppo import BudgetedRecurrentPPO

        algorithm = BudgetedRecurrentPPO
        policy = "CnnLstmPolicy"
        prefix = "ppo_lstm"
        policy_kwargs.update(
            share_features_extractor=True,
            net_arch={"pi": [64, 64], "vf": [64, 64]},
            **config["recurrent"],
        )
    elif method != "baseline":
        raise ValueError(f"Unknown method: {method}")

    stamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )
    output = output_dir or (
        PROJECT_ROOT / "runs" / f"{prefix}_{stamp}_seed{config['seed']}"
    )
    output.mkdir(parents=True, exist_ok=False)
    (output / "checkpoints").mkdir()

    write_json(output / "config.json", config)
    write_json(output / "eval_seeds.json", seeds)

    write_metadata(output, config, seeds, stamp)

    train_env = make_env(
        config["train_env_id"],
        output / "train.monitor.csv",
    )
    model = None

    try:
        model = algorithm(
            policy,
            train_env,
            seed=config["seed"],
            device=config["device"],
            exact_budget=config["exact_budget"],
            policy_kwargs=policy_kwargs,
            verbose=1,
            **config["ppo"],
        )
        model.experiment_method = method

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

        restored = load_checkpoint(
            output / "final_model.zip", device="cpu"
        )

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
            "method": method,
            "purpose": config["purpose"],
            "seed": config["seed"],
            "requested_steps": config["total_steps"],
            "actual_steps": model.num_timesteps,
            "policy_update_step": model.policy_update_step,
            "update_rollout_sizes": model.update_rollout_sizes,
            "policy_parameters_finite": finite,
            "policy_parameters_changed": changed,
            "policy_parameter_count": sum(p.numel() for p in model.policy.parameters()),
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
        print(
            json.dumps(summary, indent=2, allow_nan=False),
            flush=True,
        )

    finally:
        train_env.close()
        if model is not None and hasattr(model, "_logger"):
            model.logger.close()

    return output
