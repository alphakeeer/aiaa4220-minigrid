"""Export deterministic primary-comparison cases and paired failure diagnostics."""

import argparse
import hashlib
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
import numpy as np
import torch
from stable_baselines3.common.vec_env import VecEnv

from aiaa_minigrid.aggregate import read_csv
from aiaa_minigrid.budgeted_ppo import BudgetedRecurrentPPO, model_class_for
from aiaa_minigrid.control import RunControl, TrainingInterrupted, parse_deadline, write_json
from aiaa_minigrid.environments import make_policy_env


def select_cases(reference):
    candidates = []
    for method in ("baseline", "recurrent", "frame_stack"):
        for size in (6, 8):
            for seed in range(3):
                source = reference / f"{method}_seed{seed}_1000000"
                rows = read_csv(source / "evaluation.csv")
                candidates.extend({"method": method, "train_seed": seed, "source_run": str(source.resolve()), **row}
                                  for row in rows if row["eval_split"] == "final_test" and row["env_id"] == f"MiniGrid-DoorKey-{size}x{size}-v0")
    selected = []
    for success in ("1", "0"):
        selected.extend({**row, "selection_reason": "first_two_successes" if success == "1" else "first_two_failures"}
                        for row in [item for item in candidates if item["success"] == success][:2])
    diagnostic = next(row for row in candidates if row["method"] == "recurrent" and int(row["train_seed"]) == 2
                      and "8x8" in row["env_id"] and row["success"] == "0" and row["first_door_step"])
    selected.append({**diagnostic, "selection_reason": "first_recurrent_seed2_8x8_failure_after_door"})
    paired = next(row for row in candidates if row["method"] == "recurrent" and int(row["train_seed"]) == 0
                  and row["env_id"] == diagnostic["env_id"] and row["episode_seed"] == diagnostic["episode_seed"])
    selected.append({**paired, "selection_reason": "same_episode_recurrent_seed0_comparison"})
    return selected


def rollout_case(case, control):
    source = Path(case["source_run"])
    method = case["method"]
    model = model_class_for(method).load(source / "final_model.zip", device="cpu")
    env = make_policy_env(case["env_id"], method)
    vector = isinstance(env, VecEnv)
    base = env.envs[0].unwrapped if vector else env.unwrapped
    trace = {"method": method, "train_seed": int(case["train_seed"]), "env_id": case["env_id"],
             "episode_seed": int(case["episode_seed"]), "selection_reason": case["selection_reason"],
             "source_run": str(source),
             "checkpoint_sha256": hashlib.sha256((source / "final_model.zip").read_bytes()).hexdigest(), "steps": []}
    try:
        if vector:
            env.seed(trace["episode_seed"])
            obs = env.reset()
        else:
            obs, _ = env.reset(seed=trace["episode_seed"])
        trace["initial_grid"] = base.grid.encode().tolist()
        trace["initial_position"] = list(map(int, base.agent_pos))
        state = None
        episode_start = np.ones(1, dtype=bool)
        terminated = truncated = False
        total_return = 0.
        while not (terminated or truncated):
            if control.stop_reason():
                raise TrainingInterrupted(control.stop_reason())
            before = {"observation": np.asarray(obs).tolist(), "agent_position": list(map(int, base.agent_pos)),
                      "agent_direction": int(base.agent_dir), "carrying": base.carrying.type if base.carrying else None}
            objects = np.asarray(obs)[0, 9] if vector else np.asarray(obs)[..., 0]
            before["goal_visible"] = bool(np.any(objects == 8))
            if isinstance(model, BudgetedRecurrentPPO):
                action, state = model.predict(obs, state=state, episode_start=episode_start, deterministic=True)
                episode_start[:] = False
            else:
                action, _ = model.predict(obs, deterministic=True)
            if vector:
                obs, _, _, infos = env.step(np.asarray(action).reshape(1))
                info = infos[0]
                reward = info["diagnostics"]["original_reward"]
                terminated, truncated = info["diagnostics"]["terminated"], info["diagnostics"]["truncated"]
            else:
                obs, reward, terminated, truncated, info = env.step(int(np.asarray(action).item()))
            total_return += float(reward)
            trace["steps"].append({**before, "action": int(np.asarray(action).item()), "reward": float(reward),
                                   "terminated": bool(terminated), "truncated": bool(truncated),
                                   "next_agent_position": info["diagnostics"]["agent_position"],
                                   "next_agent_direction": info["diagnostics"]["agent_direction"],
                                   "first_key_step": info["diagnostics"]["first_key_step"],
                                   "first_door_step": info["diagnostics"]["first_door_step"]})
        actual = {"success": int(terminated and total_return > 0), "return": total_return,
                  "length": len(trace["steps"]), "terminated": bool(terminated), "truncated": bool(truncated)}
        assert actual["success"] == int(case["success"])
        assert actual["length"] == int(case["steps"])
        assert np.isclose(actual["return"], float(case["return"]), atol=1e-12)
        assert str(actual["terminated"]) == case["terminated"] and str(actual["truncated"]) == case["truncated"]
        trace["outcome"] = actual
        trace["behavior"] = {
            "unique_positions": len({tuple(step["agent_position"]) for step in trace["steps"]}),
            "last_100_turn_fraction": sum(step["action"] in (0, 1) for step in trace["steps"][-100:]) / min(100, len(trace["steps"])),
            "first_key_step": trace["steps"][-1]["first_key_step"],
            "first_door_step": trace["steps"][-1]["first_door_step"],
        }
        return trace
    finally:
        env.close()


def draw_trace(trace, path):
    grid = np.array(trace["initial_grid"])
    size = grid.shape[0]
    fig, axis = plt.subplots(figsize=(6, 6), constrained_layout=True)
    tile_colors = {2: "#394657", 4: "#e7983b", 5: "#f3d046", 8: "#52b788"}
    for x in range(size):
        for y in range(size):
            axis.add_patch(Rectangle((x-.5, y-.5), 1, 1, facecolor=tile_colors.get(int(grid[x,y,0]), "#eef2f6"), edgecolor="white"))
    positions = np.array([trace["initial_position"], *[step["next_agent_position"] for step in trace["steps"]]])
    axis.plot(positions[:,0], positions[:,1], color="#2357a5" if trace["outcome"]["success"] else "#b83d48", linewidth=1.5, alpha=.75)
    unique, visits = np.unique(positions, axis=0, return_counts=True)
    for (x,y), count in zip(unique, visits):
        if count > 1:
            axis.text(x+.25,y-.25,str(count),ha="center",va="center",fontsize=9,color="#151b26",
                      bbox={"facecolor":"white","alpha":.6,"edgecolor":"none","pad":1})
    axis.scatter(*positions[0], marker="o", s=85, facecolors="white", edgecolors="black", label="start")
    axis.scatter(*positions[-1], marker="X", s=85, c="black", label="end")
    axis.set(xlim=(-.6,size-.4),ylim=(size-.4,-.6),aspect="equal")
    axis.set_xticks(range(size))
    axis.set_yticks(range(size))
    axis.set_title(f"{trace['method']} seed {trace['train_seed']} | episode {trace['episode_seed']}\n"
                   f"{'success' if trace['outcome']['success'] else 'failure'}, {trace['outcome']['length']} steps | numbers = position visits",fontsize=11)
    axis.legend(loc="upper right", fontsize=8)
    fig.savefig(path.with_suffix(".png"), dpi=180)
    fig.savefig(path.with_suffix(".svg"))
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-suite", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--deadline", type=parse_deadline, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    args.output_dir.mkdir(parents=True, exist_ok=False)
    control = RunControl(args.output_dir, deadline=args.deadline)
    manifest = {"status": "running", "cases": []}
    write_json(args.output_dir / "manifest.json", manifest)
    try:
        for index, case in enumerate(select_cases(args.reference_suite)):
            trace = rollout_case(case, control)
            name = f"case_{index+1}_{trace['method']}_seed{trace['train_seed']}_{trace['episode_seed']}"
            write_json(args.output_dir / f"{name}.json", trace)
            draw_trace(trace, args.output_dir / name)
            manifest["cases"].append({"name": name, "selection_reason": trace["selection_reason"], **trace["outcome"]})
            write_json(args.output_dir / "manifest.json", manifest)
        manifest["status"] = "completed"
        write_json(args.output_dir / "manifest.json", manifest)
    except TrainingInterrupted as error:
        manifest.update(status="interrupted", reason=str(error))
        write_json(args.output_dir / "manifest.json", manifest)
        raise SystemExit(2) from error


if __name__ == "__main__":
    main()
