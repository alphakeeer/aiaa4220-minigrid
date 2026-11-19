"""Fixed-seed evaluations, memory diagnostics and checkpoint callbacks."""

import random
import time

import numpy as np
import torch
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.vec_env import VecEnv

from src.algorithms import canonical_method
from src.behavior import EpisodeBehavior, constrained_recurrent_action, local_action_mask
from src.envs import make_env, make_policy_env
from src.experiments.control import TrainingInterrupted
from src.outputs import append_csv


def evaluate(model, env_id, seeds, deterministic, memory_mode="normal", control=None,
             *, behavior=False, mask_inference=False, traces=None, action_override=None, action_seeds=None):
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
        method = canonical_method(getattr(model, "experiment_method", "baseline"))
        env = make_policy_env(env_id, method) if method == "frame_stack" else make_env(env_id)
        vector = isinstance(env, VecEnv)
        if (behavior or traces is not None or mask_inference) and vector:
            raise ValueError("DoorKey behavior diagnostics require a single unstacked observation")
        if mask_inference and (not deterministic or not hasattr(model.policy, "lstm_actor")):
            raise ValueError("Frozen masking requires a deterministic recurrent policy")
        if action_override is not None and (vector or mask_inference):
            raise ValueError("Action overrides require an unstacked, unmasked policy")
        if mask_inference:
            model.policy.set_training_mode(False)

        for seed in seeds:
            if action_seeds is not None:
                torch.manual_seed(action_seeds[seed])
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
            trace = traces.get(seed) if traces is not None else None
            episode = EpisodeBehavior(env, trace) if behavior or trace is not None or mask_inference else None

            while not (terminated or truncated):
                if memory_mode == "reset_each_step":
                    state = None
                    episode_start[:] = True
                mask = local_action_mask(obs) if episode is not None else None
                if mask_inference:
                    action, state, proposed = constrained_recurrent_action(model, obs, state, episode_start, mask)
                else:
                    action, state = model.predict(
                        obs, state=state, episode_start=episode_start,
                        deterministic=deterministic,
                    )
                    proposed = int(np.asarray(action).item())
                if action_override is not None:
                    action = action_override(obs, proposed, bool(episode_start[0]))
                episode_start[:] = False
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
                if episode is not None:
                    episode.record(int(np.asarray(action).item()), proposed, mask, info["diagnostics"], float(reward))

            row = {
                "env_id": env_id,
                "episode_seed": seed,
                "success": int(terminated and total_return > 0),
                "return": total_return,
                "steps": steps,
                "terminated": bool(terminated),
                "truncated": bool(truncated),
                "first_key_step": info.get("diagnostics", {}).get("first_key_step"),
                "first_door_step": info.get("diagnostics", {}).get("first_door_step"),
            }
            if episode is not None:
                row.update(episode.summarize(row["success"], truncated))
            if hasattr(action_override, "planned_steps"):
                row["planning_steps"] = action_override.planned_steps
            if trace is not None:
                trace["outcome"] = {**row, "length": steps}
            rows.append(row)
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
