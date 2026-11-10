"""Validate complete experiment artifacts and recompute numerical comparisons."""

import argparse
import csv
import json
import math
import statistics
import zipfile
from pathlib import Path

import numpy as np

from aiaa_minigrid.control import write_json
from aiaa_minigrid.train import append_csv, summarize


def read_csv(path):
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def validate_run(path, formal=True):
    config = json.loads((path / "config.json").read_text())
    summary = json.loads((path / "summary.json").read_text())
    status = json.loads((path / "status.json").read_text())
    seeds = json.loads((path / "eval_seeds.json").read_text())
    budget = config["total_steps"]
    assert status["status"] == summary["status"] == "completed", path
    assert summary["requested_steps"] == summary["actual_steps"] == summary["policy_update_step"] == budget, path
    expected_sizes = [config["ppo"]["n_steps"]] * (budget // config["ppo"]["n_steps"])
    if budget % config["ppo"]["n_steps"]:
        expected_sizes.append(budget % config["ppo"]["n_steps"])
    assert summary["update_rollout_sizes"] == expected_sizes, path
    assert summary["checkpoint_reload_verified"] and summary["policy_parameters_finite"] and summary["policy_parameters_changed"], path
    boundaries = list(range(config["checkpoint_interval"], budget, config["checkpoint_interval"]))
    checkpoints = [*boundaries, budget]
    assert len(list((path / "checkpoints").glob("*.zip"))) == len(checkpoints), path
    for step in checkpoints:
        with zipfile.ZipFile(path / "checkpoints" / f"ppo_{step}.zip") as archive:
            assert archive.testzip() is None, path
    with zipfile.ZipFile(path / "final_model.zip") as archive:
        assert archive.testzip() is None, path
    rows = read_csv(path / "evaluation.csv")
    curve = read_csv(path / "learning_curve.csv")
    expected_points = [0, *boundaries, budget]
    assert [int(row["checkpoint_step"]) for row in curve] == expected_points, path
    assert len(rows) == (len(expected_points) + 2) * config["eval_episodes"], path
    keys = [(row["eval_split"], row["env_id"], row["checkpoint_step"], row["episode_seed"]) for row in rows]
    assert len(keys) == len(set(keys)), path
    for point in curve:
        step = int(point["checkpoint_step"])
        updated = int(point["policy_update_step"])
        expected_updated = 0
        if step == budget:
            expected_updated = budget
        elif step:
            expected_updated = ((step - 1) // config["ppo"]["n_steps"]) * config["ppo"]["n_steps"]
        assert updated == expected_updated, path
        episodes = [row for row in rows if row["eval_split"] == "development" and int(row["checkpoint_step"]) == step]
        assert [int(row["episode_seed"]) for row in episodes] == seeds["development"], path
        assert math.isclose(float(point["success_rate"]), statistics.mean(int(row["success"]) for row in episodes)), path
    for row in rows:
        assert row["method"] == config["method"] and int(row["train_seed"]) == config["seed"], path
        assert row["memory_mode"] == "normal", path
        assert row["terminated"] == "True" or row["truncated"] == "True", path
        assert int(row["success"]) == int(row["terminated"] == "True" and float(row["return"]) > 0), path
    auc = float(np.trapz([float(row["success_rate"]) for row in curve], expected_points) / budget)
    first_80 = next((int(row["checkpoint_step"]) for row in curve if float(row["success_rate"]) >= .8), None)
    assert math.isclose(auc, summary["development_auc_normalized"], abs_tol=1e-12), path
    assert first_80 == summary["steps_to_first_80_percent"], path
    metrics = []
    for env_id in config["eval_env_ids"]:
        episodes = [row for row in rows if row["eval_split"] == "final_test" and row["env_id"] == env_id]
        assert [int(row["episode_seed"]) for row in episodes] == seeds["final_test"], path
        episodes = [{**row, "steps": int(row["steps"]), "success": int(row["success"]), "return": float(row["return"])} for row in episodes]
        computed = summarize(episodes)
        assert computed == summary["final_evaluation"][env_id], path
        metrics.append({"method": config["method"], "train_seed": config["seed"], "env_id": env_id,
                        **computed, "development_auc_normalized": auc,
                        "steps_to_first_80_percent": first_80,
                        "training_seconds": summary["training_seconds"],
                        "evaluation_seconds": summary["evaluation_seconds"],
                        "parameter_count": summary["parameter_count"],
                        "run_dir": str(path.resolve())})
    if formal:
        assert budget == 1000000 and config["eval_episodes"] == 100, path
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite-dir", type=Path, required=True)
    args = parser.parse_args()
    rows = []
    provenance = []
    for method in ("baseline", "recurrent", "frame_stack"):
        for seed in range(3):
            path = args.suite_dir / f"{method}_seed{seed}_1000000"
            rows.extend(validate_run(path))
            metadata = json.loads((path / "metadata.json").read_text())
            provenance.append((metadata["source_sha256"], metadata["installed_packages"], metadata["eval_seeds_sha256"], metadata["platform"]))
    assert all(value == provenance[0] for value in provenance), "Run provenance differs"
    aggregate = []
    differences = []
    for method in ("baseline", "recurrent", "frame_stack"):
        for env_id in sorted({row["env_id"] for row in rows}):
            group = [row for row in rows if row["method"] == method and row["env_id"] == env_id]
            for metric in ("success_rate", "mean_return", "development_auc_normalized", "training_seconds", "evaluation_seconds"):
                values = [row[metric] for row in group]
                aggregate.append({"method": method, "env_id": env_id, "metric": metric,
                                  "n_seeds": len(values), "mean": statistics.mean(values),
                                  "sample_std": statistics.stdev(values)})
            if method != "baseline":
                for row in group:
                    base = next(item for item in rows if item["method"] == "baseline" and item["env_id"] == env_id and item["train_seed"] == row["train_seed"])
                    differences.append({"method": method, "train_seed": row["train_seed"], "env_id": env_id,
                                        "success_rate_difference": row["success_rate"] - base["success_rate"],
                                        "mean_return_difference": row["mean_return"] - base["mean_return"]})
    diagnostics = []
    for seed in range(3):
        path = args.suite_dir / f"memory_reset_seed{seed}"
        summary = json.loads((path / "summary.json").read_text())
        assert summary["status"] == "completed" and summary["memory_mode"] == "reset_each_step"
        diagnostic_rows = read_csv(path / "evaluation.csv")
        assert len(diagnostic_rows) == 200
        original_seeds = json.loads((args.suite_dir / f"recurrent_seed{seed}_1000000" / "eval_seeds.json").read_text())["final_test"]
        for env_id in summary["evaluation"]:
            episodes = [row for row in diagnostic_rows if row["env_id"] == env_id]
            assert [int(row["episode_seed"]) for row in episodes] == original_seeds
            computed = summarize([{**row, "steps": int(row["steps"]), "success": int(row["success"]), "return": float(row["return"])} for row in episodes])
            assert computed == summary["evaluation"][env_id]
            diagnostics.append({"train_seed": seed, "env_id": env_id, "memory_mode": "reset_each_step", **computed})
    output = args.suite_dir / "comparison"
    output.mkdir(exist_ok=True)
    for name, values in (("per_seed", rows), ("aggregate", aggregate), ("paired_differences", differences), ("memory_reset", diagnostics)):
        append_csv(output / f"{name}.csv", values, overwrite=True)
    write_json(output / "results.json", {"status": "completed", "per_seed": rows,
               "aggregate": aggregate, "paired_differences": differences, "memory_reset": diagnostics})
    print(json.dumps(aggregate, indent=2), flush=True)


if __name__ == "__main__":
    main()
