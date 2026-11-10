"""Audit the fresh common benchmark and export numerical and graphical evidence."""

import argparse
import csv
import hashlib
import json
import math
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from aiaa_minigrid.aggregate import read_csv, validate_run
from aiaa_minigrid.control import write_json
from aiaa_minigrid.train import summarize


METHODS = ("baseline", "recurrent", "frame_stack", "capacity_control", "recurrent_mixed")
LABELS = ("CNN/PPO", "LSTM", "4 frames", "Capacity control", "LSTM mixed 6/7")
ENVS = ("MiniGrid-DoorKey-6x6-v0", "MiniGrid-DoorKey-8x8-v0")


def write_csv(path, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def outcome_stage(row):
    if int(row["success"]):
        return "success"
    if not row["first_key_step"]:
        return "no_key"
    if not row["first_door_step"]:
        return "key_no_open"
    return "open_no_goal"


def collect(suite, reference):
    seeds_path = suite / "recurrent_mixed_seed0_1000000" / "eval_seeds.json"
    seeds = json.loads(seeds_path.read_text())["final_test"]
    assert seeds == list(range(5000000, 5000100))
    combined, metrics, sources = [], [], []
    new_provenance = []
    for method in METHODS:
        for seed in range(3):
            fresh = method in {"capacity_control", "recurrent_mixed"}
            source = (suite if fresh else reference) / f"{method}_seed{seed}_1000000"
            summary = json.loads((source / "summary.json").read_text())
            status = json.loads((source / "status.json").read_text())
            assert status["status"] == summary["status"] == "completed"
            if fresh:
                validate_run(source)
                steps_by_size = summary["training_steps_by_grid_size"]
                assert sum(steps_by_size.values()) == 1000000
                assert set(steps_by_size) == ({"6", "7"} if method == "recurrent_mixed" else {"6"})
                evaluation = source
                metadata = json.loads((source / "metadata.json").read_text())
                new_provenance.append((metadata["source_sha256"], metadata["installed_packages"], metadata["git_commit"]))
            else:
                evaluation = suite / f"reference_{method}_seed{seed}"
                assert json.loads((evaluation / "status.json").read_text())["status"] == "completed"
                provenance = json.loads((evaluation / "provenance.json").read_text())
                assert provenance["checkpoint_sha256"] == hashlib.sha256((source / "final_model.zip").read_bytes()).hexdigest()
                assert json.loads((evaluation / "eval_seeds.json").read_text())["final_test"] == seeds
            raw = read_csv(evaluation / "evaluation.csv")
            for env_id in ENVS:
                episodes = [row for row in raw if row["env_id"] == env_id and row["eval_split"] in {"final_test", "confirmatory"}]
                assert [int(row["episode_seed"]) for row in episodes] == seeds
                assert all(row["memory_mode"] == "normal" and row["method"] == method and int(row["train_seed"]) == seed for row in episodes)
                numeric = []
                for row in episodes:
                    assert int(row["success"]) == int(row["terminated"] == "True" and float(row["return"]) > 0)
                    assert row["terminated"] == "True" or row["truncated"] == "True"
                    numeric.append({**row, "success": int(row["success"]), "steps": int(row["steps"]), "return": float(row["return"])})
                computed = summarize(numeric)
                expected = summary["final_evaluation"][env_id] if fresh else json.loads((evaluation / "summary.json").read_text())["evaluation"][env_id]
                assert computed == expected
                metrics.append({"method": method, "train_seed": seed, "env_id": env_id, **computed,
                                "parameter_count": summary["parameter_count"], "training_seconds": summary["training_seconds"],
                                "development_auc_normalized": summary["development_auc_normalized"],
                                "steps_to_first_80_percent": summary["steps_to_first_80_percent"]})
                combined.extend({**row, "failure_stage": outcome_stage(row)} for row in episodes)
            sources.append({"method": method, "train_seed": seed, "run_dir": str(source.resolve())})
    assert all(item == new_provenance[0] for item in new_provenance)
    assert len(combined) == 3000
    return combined, metrics, sources


def export_charts(output, raw, metrics, sources, methods=METHODS, labels=LABELS):
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    colors = plt.get_cmap("tab10").colors
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), constrained_layout=True)
    for axis, env_id in zip(axes, ENVS):
        for index, method in enumerate(methods):
            values = [100 * row["success_rate"] for row in metrics if row["method"] == method and row["env_id"] == env_id]
            axis.errorbar(index, statistics.mean(values), yerr=statistics.stdev(values), fmt="o", color=colors[index], capsize=5)
            axis.scatter(np.array([index-.1, index, index+.1]), values, color=colors[index], alpha=.6, marker="x")
        axis.set_xticks(range(len(methods)), labels, rotation=25, ha="right")
        axis.set_title("6x6" if "6x6" in env_id else "8x8 zero-shot")
        axis.set_ylabel("Success (%)")
        axis.grid(axis="y", alpha=.2)
    fig.suptitle("Fresh common test seeds | dots = means, crosses = training seeds, bars = sample SD")
    fig.savefig(output / "fresh_success.png", dpi=220)
    fig.savefig(output / "fresh_success.svg")
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(9, 4.8), constrained_layout=True)
    for index, method in enumerate(methods):
        curves = []
        for source in sources:
            if source["method"] != method:
                continue
            rows = read_csv(Path(source["run_dir"]) / "learning_curve.csv")
            x = np.array([int(row["checkpoint_step"]) for row in rows]) / 1000000
            y = np.array([float(row["success_rate"]) for row in rows])
            axis.plot(x, y, color=colors[index], alpha=.2, linewidth=.8)
            curves.append(y)
        values = np.array(curves)
        mean, std = values.mean(axis=0), values.std(axis=0, ddof=1)
        axis.plot(x, mean, color=colors[index], label=labels[index])
        axis.fill_between(x, mean-std, mean+std, color=colors[index], alpha=.08)
    axis.set(xlabel="Training transitions (millions)", ylabel="6x6 development success", title="Individual seeds and mean +/- sample SD")
    if "recurrent_curriculum" in methods:
        axis.axvline(.5, color="#5b6573", linestyle="--", alpha=.7, label="Staged warmup boundary")
    axis.legend(ncol=2, fontsize=9)
    axis.grid(alpha=.2)
    fig.savefig(output / "learning_curves.png", dpi=220)
    fig.savefig(output / "learning_curves.svg")
    plt.close(fig)

    stages = ("success", "open_no_goal", "key_no_open", "no_key")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), constrained_layout=True)
    for axis, env_id in zip(axes, ENVS):
        bottom = np.zeros(len(methods))
        for stage in stages:
            counts = [sum(row["method"] == method and row["env_id"] == env_id and row["failure_stage"] == stage for row in raw) / 3 for method in methods]
            axis.bar(range(len(methods)), counts, bottom=bottom, label=stage.replace("_", " "))
            bottom += counts
        axis.set_xticks(range(len(methods)), labels, rotation=25, ha="right")
        axis.set_title("6x6" if "6x6" in env_id else "8x8")
        axis.set_ylabel("Episodes (%) across three seeds")
    axes[1].legend(fontsize=8)
    fig.suptitle("Observed task stages on the fresh common test set")
    fig.savefig(output / "failure_stages.png", dpi=220)
    fig.savefig(output / "failure_stages.svg")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite-dir", type=Path, required=True)
    parser.add_argument("--reference-suite", type=Path, required=True)
    args = parser.parse_args()
    raw, metrics, sources = collect(args.suite_dir, args.reference_suite)
    aggregate, differences = [], []
    for method in METHODS:
        for env_id in ENVS:
            group = [row for row in metrics if row["method"] == method and row["env_id"] == env_id]
            for metric in ("success_rate", "mean_return", "training_seconds", "development_auc_normalized"):
                values = [row[metric] for row in group]
                aggregate.append({"method": method, "env_id": env_id, "metric": metric,
                                  "mean": statistics.mean(values), "sample_std": statistics.stdev(values), "n_seeds": 3})
            if method != "baseline":
                for row in group:
                    base = next(item for item in metrics if item["method"] == "baseline" and item["train_seed"] == row["train_seed"] and item["env_id"] == env_id)
                    differences.append({"method": method, "train_seed": row["train_seed"], "env_id": env_id,
                                        "success_difference": row["success_rate"] - base["success_rate"]})
    output = args.suite_dir / "analysis"
    output.mkdir(exist_ok=True)
    write_csv(output / "fresh_episodes.csv", raw)
    write_csv(output / "per_seed.csv", metrics)
    write_csv(output / "aggregate.csv", aggregate)
    write_csv(output / "paired_differences.csv", differences)
    export_charts(output, raw, metrics, sources)
    write_json(output / "results.json", {"status": "completed", "test_seeds": [5000000, 5000099],
               "episode_count": len(raw), "per_seed": metrics, "aggregate": aggregate,
               "paired_differences": differences, "sources": sources})
    print(json.dumps(aggregate, indent=2))


if __name__ == "__main__":
    main()
