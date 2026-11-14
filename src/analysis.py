"""Recompute a single-seed comparison from raw episodes; never train a policy."""

import csv
import hashlib
import json
import math
import shutil
from collections import defaultdict
from pathlib import Path
from statistics import mean, median, pstdev

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, MultipleLocator

from src.checkpoints import load_checkpoint
from src.algorithms import canonical_method
from src.outputs import write_json


def read_csv(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def episode_metrics(rows):
    successes = [row for row in rows if int(row["success"])]
    return {
        "episodes": len(rows),
        "successes": len(successes),
        "success_rate": len(successes) / len(rows),
        "mean_return": mean(float(row["return"]) for row in rows),
        "median_successful_steps": (
            median(int(row["steps"]) for row in successes) if successes else None
        ),
    }


def check_metrics(actual, recorded):
    for key, value in actual.items():
        if key == "successes":
            continue
        saved = recorded[key]
        if value is None:
            if saved not in (None, ""):
                raise ValueError(f"Unexpected recorded {key}: {saved}")
        elif not math.isclose(value, float(saved), rel_tol=1e-10, abs_tol=1e-10):
            raise ValueError(f"Recomputed {key} differs: {value} vs {saved}")


def load_run(path, method):
    path = path.resolve()
    documents = {
        name: json.loads((path / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("config", "metadata", "summary", "eval_seeds")
    }
    config, summary, metadata = (documents[name] for name in ("config", "summary", "metadata"))
    if canonical_method(config.get("method", "baseline")) != canonical_method(method):
        raise ValueError(f"Unexpected method in {path}")
    if config["total_steps"] != 1000000 or summary["actual_steps"] != 1000000:
        raise ValueError("This comparison requires completed million-step runs")
    if summary["policy_update_step"] != 1000000:
        raise ValueError("The final rollout has not been updated")
    if summary["update_rollout_sizes"] != [2048] * 488 + [576]:
        raise ValueError("Unexpected update schedule")
    for flag in ("policy_parameters_finite", "policy_parameters_changed", "checkpoint_reload_verified"):
        if not summary[flag]:
            raise ValueError(f"Run verification failed: {flag}")
    for name, hash_key in (("config", "config_sha256"), ("eval_seeds", "eval_seeds_sha256")):
        digest = hashlib.sha256(json.dumps(documents[name], sort_keys=True).encode()).hexdigest()
        if digest != metadata[hash_key]:
            raise ValueError(f"Saved {name} differs from recorded provenance")

    episodes = read_csv(path / "evaluation.csv")
    curve = read_csv(path / "learning_curve.csv")
    if len(episodes) != 2300 or [int(row["checkpoint_step"]) for row in curve] != list(range(0, 1000001, 50000)):
        raise ValueError("Incomplete evaluation records or development curve")
    groups = defaultdict(list)
    for row in episodes:
        if canonical_method(row["method"]) != canonical_method(method) or int(row["train_seed"]) != config["seed"]:
            raise ValueError("Evaluation method/seed mismatch")
        expected_success = int(row["terminated"] == "True" and float(row["return"]) > 0)
        if int(row["success"]) != expected_success:
            raise ValueError("Success flag disagrees with termination and return")
        groups[(row["eval_split"], row["env_id"], int(row["checkpoint_step"]))].append(row)
    for (split, _, step), group in groups.items():
        if len(group) != 100 or [int(row["episode_seed"]) for row in group] != documents["eval_seeds"][split]:
            raise ValueError("Wrong evaluation episode count/order")
        expected_update = step if step == 1000000 else step // 2048 * 2048
        if any(int(row["policy_update_step"]) != expected_update for row in group):
            raise ValueError("Incorrect evaluation policy-update step")
    for row in curve:
        group = groups[("development", config["train_env_id"], int(row["checkpoint_step"]))]
        check_metrics(episode_metrics(group), row)
    final = {
        env: episode_metrics(groups[("final_test", env, 1000000)])
        for env in config["eval_env_ids"]
    }
    for env, metrics in final.items():
        check_metrics(metrics, summary["final_evaluation"][env])
    points = [(int(row["checkpoint_step"]), float(row["success_rate"])) for row in curve]
    auc = sum((x1 - x0) * (y0 + y1) / 2 for (x0, y0), (x1, y1) in zip(points, points[1:])) / 1000000
    first80 = next((step for step, value in points if value >= .8), None)
    if not math.isclose(auc, summary["development_auc_normalized"], abs_tol=1e-10) or first80 != summary["steps_to_first_80_percent"]:
        raise ValueError("AUC or first-80% step differs from raw curve")
    late = [value * 100 for step, value in points if step >= 500000]
    model = load_checkpoint(path / "final_model.zip")
    parameters = sum(parameter.numel() for parameter in model.policy.parameters())
    del model
    training = {
        "method": config.get("method", "baseline"), "train_seed": config["seed"], "parameters": parameters,
        "development_auc_normalized": auc, "steps_to_first_80_percent": first80,
        "late_checkpoints": len(late), "late_mean_success_percent": mean(late),
        "late_min_success_percent": min(late), "late_max_success_percent": max(late),
        "late_checkpoint_population_sd_pp": pstdev(late),
        **{key: summary[key] for key in ("training_seconds", "evaluation_seconds", "workflow_wall_seconds")},
        "training_steps_per_second": 1000000 / summary["training_seconds"],
    }
    return {"path": path, **documents, "episodes": episodes, "curve": curve, "final": final, "training": training}


def paired_results(baseline, recurrent):
    counts, paired = [], []
    for env in baseline["config"]["eval_env_ids"]:
        maps = [
            {int(row["episode_seed"]): row for row in run["episodes"]
             if row["eval_split"] == "final_test" and row["env_id"] == env}
            for run in (baseline, recurrent)
        ]
        if maps[0].keys() != maps[1].keys():
            raise ValueError("Unmatched final-test episode seeds")
        count = {"env_id": env, "both_success": 0, "baseline_only": 0, "lstm_only": 0, "both_failure": 0}
        common = []
        for seed in sorted(maps[0]):
            a, b = maps[0][seed], maps[1][seed]
            sa, sb = int(a["success"]), int(b["success"])
            category = "both_success" if sa and sb else "baseline_only" if sa else "lstm_only" if sb else "both_failure"
            count[category] += 1
            if sa and sb:
                common.append((int(a["steps"]), int(b["steps"])))
            paired.append({
                "env_id": env, "episode_seed": seed, "outcome": category,
                "baseline_success": sa, "lstm_success": sb,
                "baseline_return": float(a["return"]), "lstm_return": float(b["return"]),
                "baseline_steps": int(a["steps"]), "lstm_steps": int(b["steps"]),
                "steps_delta_if_both_success": int(b["steps"]) - int(a["steps"]) if sa and sb else None,
            })
        count.update(
            common_success_baseline_median_steps=median(a for a, b in common) if common else None,
            common_success_lstm_median_steps=median(b for a, b in common) if common else None,
            common_success_median_paired_steps_delta=median(b - a for a, b in common) if common else None,
        )
        counts.append(count)
    return counts, paired


def save_figure(fig, stem):
    for extension in ("png", "svg"):
        fig.savefig(stem.with_suffix(f".{extension}"), dpi=180, facecolor="white")
    plt.close(fig)


def curve_axes(title):
    fig, ax = plt.subplots(figsize=(11, 4.8), layout="constrained")
    ax.set(xlim=(-18000, 1020000), ylim=(-4, 110),
           xlabel="Training environment steps (thousands)", ylabel="Success rate (%)", title=title)
    ax.xaxis.set_major_locator(MultipleLocator(100000))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value / 1000:,.0f}"))
    ax.set_yticks(range(0, 101, 20))
    ax.grid(axis="y", alpha=.18)
    ax.spines[["top", "right"]].set_visible(False)
    ax.axhline(80, color="#64748b", linewidth=1, linestyle="--", label="80% threshold", zorder=0)
    return fig, ax


def plot_results(baseline, recurrent, directory, seed):
    labels = ("Baseline PPO", "PPO + LSTM")
    colors = ("#2563eb", "#ea580c")
    for run, label, color, prefix in zip((baseline, recurrent), labels, colors, ("baseline", "ppo_lstm")):
        x = [int(row["checkpoint_step"]) for row in run["curve"]]
        y = [float(row["success_rate"]) * 100 for row in run["curve"]]
        fig, ax = curve_axes(f"{label} — training seed {seed}")
        ax.plot(x, y, color=color, linewidth=2, marker="o", markersize=4.5, label="6×6 development success")
        for step, rate in zip(x, y):
            ax.annotate(f"{rate:.0f}", (step, rate), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=8, color=color)
        threshold = run["training"]["steps_to_first_80_percent"]
        if threshold is not None:
            rate = y[x.index(threshold)]
            ax.annotate(f"First ≥80%: {threshold:,} steps", (threshold, rate), xytext=(threshold + 30000, 46),
                        arrowprops={"arrowstyle": "->", "color": "#475569"}, fontsize=10, color="#334155")
        ax.legend(loc="lower right", frameon=False)
        final6 = run["final"]["MiniGrid-DoorKey-6x6-v0"]["success_rate"] * 100
        fig.supxlabel(f"100 fixed DoorKey 6×6 development episodes per checkpoint · deterministic actions\n"
                      f"Final development: {y[-1]:.0f}% · Separate final test: {final6:.0f}% · One training seed", fontsize=9, color="#475569")
        save_figure(fig, directory / f"{prefix}_seed{seed}_development")

    fig, ax = curve_axes(f"Baseline vs LSTM — training seed {seed}")
    ax.axvspan(500000, 1000000, color="#64748b", alpha=.05, zorder=0)
    for run, label, color in zip((baseline, recurrent), labels, colors):
        ax.plot([int(row["checkpoint_step"]) for row in run["curve"]],
                [float(row["success_rate"]) * 100 for row in run["curve"]],
                color=color, linewidth=2, marker="o", markersize=4, label=label)
    ax.legend(loc="lower right", frameon=False)
    fig.supxlabel("Same 100 development episode seeds at each checkpoint · One training seed per method\n"
                  "Shaded region: exploratory late-training window (500k–1M); no across-seed uncertainty is available.", fontsize=9, color="#475569")
    save_figure(fig, directory / f"seed{seed}_comparison_development")

    fig, ax = plt.subplots(figsize=(7.5, 4.3), layout="constrained")
    envs = baseline["config"]["eval_env_ids"]
    for offset, run, label, color in zip((-.18, .18), (baseline, recurrent), labels, colors):
        bars = ax.bar([index + offset for index in range(len(envs))],
                      [run["final"][env]["success_rate"] * 100 for env in envs], width=.34, color=color, label=label)
        ax.bar_label(bars, fmt="%.0f%%", padding=3)
    ax.set(xticks=[0, 1], xticklabels=["6×6 final test", "8×8 zero-shot final test"], ylim=(0, 125),
           ylabel="Success rate (%)", title=f"Final policy comparison — training seed {seed}")
    ax.set_yticks(range(0, 101, 20))
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper center", ncol=2, frameon=False)
    fig.supxlabel("100 identical final-test episode seeds per environment · No 8×8 training\n"
                  "One trained model per method; bars do not represent a three-seed estimate.", fontsize=9, color="#475569")
    save_figure(fig, directory / f"seed{seed}_comparison_final_success")


def compare_runs(baseline_path, recurrent_path, output_root):
    baseline = load_run(baseline_path, "baseline")
    recurrent = load_run(recurrent_path, "recurrent")
    ignored = {"method", "purpose", "recurrent"}
    for key in baseline["config"].keys() | recurrent["config"].keys():
        if key not in ignored and baseline["config"].get(key) != recurrent["config"].get(key):
            raise ValueError(f"Unmatched experimental control: {key}")
    if baseline["eval_seeds"] != recurrent["eval_seeds"]:
        raise ValueError("Different evaluation seed lists")
    for key in ("platform", "python", "device", "torch_threads", "logical_cpus"):
        if baseline["metadata"][key] != recurrent["metadata"][key]:
            raise ValueError(f"Unmatched runtime metadata: {key}")
    for package, version in baseline["metadata"]["packages"].items():
        if recurrent["metadata"]["packages"].get(package) != version:
            raise ValueError(f"Unmatched core package: {package}")
    aliases = {"src/models/cnn.py": "model.py", "src/envs.py": "environments.py",
               "src/algorithms/ppo.py": "budgeted_ppo.py"}
    left, right = [run["metadata"]["source_sha256"] for run in (baseline, recurrent)]
    for source, legacy in aliases.items():
        a, b = left.get(source, left.get(legacy)), right.get(source, right.get(legacy))
        if a is None or b is None or a != b:
            raise ValueError(f"Changed shared source: {source}")
    if left.get("src/algorithms/budget.py") != right.get("src/algorithms/budget.py"):
        raise ValueError("Changed shared source: src/algorithms/budget.py")

    seed = baseline["config"]["seed"]
    name = f"seed{seed}_comparison"
    raw = output_root / "raw" / name
    summary = output_root / "summary" / name
    figures = output_root / "figures"
    for path in (raw, summary, figures):
        path.mkdir(parents=True, exist_ok=True)
    manifest = {}
    final_rows, curve_rows = [], []
    for run in (baseline, recurrent):
        method = run["training"]["method"]
        target = raw / method
        target.mkdir(exist_ok=True)
        hashes = {}
        for filename in ("config.json", "metadata.json", "summary.json", "eval_seeds.json", "evaluation.csv", "learning_curve.csv"):
            source = run["path"] / filename
            shutil.copy2(source, target / filename)
            hashes[filename] = hashlib.sha256(source.read_bytes()).hexdigest()
        manifest[method] = {"source_run": str(run["path"]), "files_sha256": hashes}
        for env, metrics in run["final"].items():
            final_rows.append({"method": method, "train_seed": seed, "env_id": env, **metrics})
        curve_rows.extend(run["curve"])
    paired_counts, paired = paired_results(baseline, recurrent)
    training = [run["training"] for run in (baseline, recurrent)]
    write_csv(summary / "final_metrics.csv", final_rows)
    write_csv(summary / "training_metrics.csv", training)
    write_csv(summary / "learning_curves.csv", curve_rows)
    write_csv(summary / "paired_outcomes.csv", paired_counts)
    write_csv(summary / "paired_episodes.csv", paired)
    write_json(raw / "manifest.json", manifest)
    write_json(summary / "analysis.json", {
        "train_seed": seed, "independent_training_runs_per_method": 1,
        "late_window": {"start": 500000, "end": 1000000, "interpretation": "exploratory, correlated checkpoints"},
        "final_metrics": final_rows, "training_metrics": training, "paired_outcomes": paired_counts,
        "timing_ratios_lstm_over_baseline": {
            key: recurrent["summary"][key] / baseline["summary"][key]
            for key in ("training_seconds", "evaluation_seconds", "workflow_wall_seconds")
        },
    })
    plot_results(baseline, recurrent, figures, seed)
    return output_root
