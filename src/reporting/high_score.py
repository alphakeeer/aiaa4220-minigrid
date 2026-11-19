"""Audit and summarize the five-seed zero-shot DoorKey evaluation."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, median, stdev

from src.config import PROJECT_ROOT
from src.experiments.high_score import action_seed, checkpoint_for, digest
from src.experiments.next_experiments import read_json, read_rows, write_rows
from src.outputs import write_json
from src.reporting.next_experiments import audit_training_layouts


def audit(root, previous, maps, frozen, rows):
    variants = tuple(dict.fromkeys(("greedy", "sample", frozen["selection"]["selected"])))
    checkpoints = {seed: checkpoint_for(root, previous, seed) for seed in range(5)}
    if frozen["map_sha256"] != digest(root / "maps.json"):
        raise ValueError("Map manifest differs from the frozen input")
    if frozen["development_sha256"] != digest(root / "development_episodes.csv"):
        raise ValueError("Development data differ from the frozen input")
    if any(digest(Path(file)) != sha for file, sha in frozen["sources"].items()):
        raise ValueError("Evaluation source differs from the frozen input")
    reference_config = None
    for seed, checkpoint in checkpoints.items():
        summary = read_json(checkpoint.parent / "summary.json")
        config = read_json(checkpoint.parent / "config.json")
        curve = read_rows(checkpoint.parent / "learning_curve.csv")
        sizes = summary["training_steps_by_grid_size"]
        if set(sizes) != {"6", "7"} or sum(sizes.values()) != 1_000_000:
            raise ValueError(f"Unexpected training size counts for seed {seed}: {sizes}")
        comparable = {name: value for name, value in config.items()
                      if name not in {"seed", "training_seeds"}}
        if reference_config is None:
            reference_config = comparable
        if comparable != reference_config or config["observation_encoding"] != "one_hot":
            raise ValueError(f"Training protocol differs for seed {seed}")
        if [int(row["checkpoint_step"]) for row in curve] != list(range(0, 1_000_001, 50_000)):
            raise ValueError(f"Evaluation intervals differ for seed {seed}")
        if digest(checkpoint) != frozen["checkpoints"][str(seed)] or (
            digest(checkpoint.parent / "config.json") != frozen["configurations"][str(seed)]
        ):
            raise ValueError(f"Training artifacts changed for seed {seed}")
    expected = {
        (size, seed, variant, repeat, item["seed"])
        for size, layouts in maps["final"].items() for seed in checkpoints
        for variant in variants for repeat in range(3 if variant.startswith("sample") else 1)
        for item in layouts
    }
    observed = set()
    for row in rows:
        size, variant = row["size"], row["variant"]
        seed, repeat, episode = (int(row[key]) for key in ("train_seed", "repeat", "episode_seed"))
        key = size, seed, variant, repeat, episode
        expected_rng = str(action_seed(seed, episode, repeat)) if variant.startswith("sample") else ""
        if key in observed or key not in expected or row["action_seed"] != expected_rng or (
            row["checkpoint_sha256"] != frozen["checkpoints"][str(seed)]
        ) or not 1 <= int(row["steps"]) <= 10 * int(size) ** 2:
            raise ValueError(f"Invalid or duplicate evaluation row: {key}")
        observed.add(key)
    if observed != expected:
        raise ValueError("Incomplete evaluation matrix")
    return variants


def metrics(rows):
    cells = defaultdict(list)
    reference = {}
    for row in rows:
        cells[row["size"], row["variant"], row["train_seed"]].append(row)
        if row["variant"] == "greedy":
            reference[row["size"], row["train_seed"], row["episode_seed"]] = row
    summary = []
    for (size, variant, seed), episodes in sorted(cells.items()):
        outcomes = Counter(row["success"] for row in episodes)
        opened = [row for row in episodes if row["first_door_step"]]
        pairs = [(reference[size, seed, row["episode_seed"]], row) for row in episodes]
        same_success = [int(b["steps"]) - int(a["steps"]) for a, b in pairs if a["success"] == b["success"] == "1"]
        summary.append({
            "size": size, "variant": variant, "seed": seed, "episodes": len(episodes),
            "success_pp": 100 * outcomes["1"] / len(episodes),
            "mean_return": mean(float(row["return"]) for row in episodes),
            "median_success_steps": median(int(row["steps"]) for row in episodes if row["success"] == "1")
            if outcomes["1"] else None,
            "opened": len(opened), "opened_failed": sum(row["success"] == "0" for row in opened),
            "stagnant": sum(int(row["stagnant_timeout"]) for row in episodes),
            "alternating": sum(int(row["alternating_timeout"]) for row in episodes),
            "rescued_vs_greedy": sum(a["success"] == "0" and b["success"] == "1" for a, b in pairs),
            "lost_vs_greedy": sum(a["success"] == "1" and b["success"] == "0" for a, b in pairs),
            "shared_success_steps_delta": mean(same_success) if same_success else None,
            "overridden_actions": sum(int(row["mask_interventions"]) for row in episodes),
            "episodes_with_override": sum(int(row["mask_interventions"]) > 0 for row in episodes),
            "episodes_with_plan": sum(int(row.get("planning_steps") or 0) > 0 for row in episodes),
        })
    return summary


def paired_planning(rows, variant):
    reference = {(row["size"], row["train_seed"], row["episode_seed"], row["repeat"]): row
                 for row in rows if row["variant"] == "sample"}
    result = defaultdict(list)
    for row in rows:
        if row["variant"] == variant:
            size, seed, episode, repeat = (row[key] for key in ("size", "train_seed", "episode_seed", "repeat"))
            for comparator_repeat in (repeat,) if variant.startswith("sample") else ("0", "1", "2"):
                result[size, seed].append((reference[size, seed, episode, comparator_repeat], row))
    summaries = []
    for (size, seed), pairs in sorted(result.items()):
        rescued = sum(a["success"] == "0" and b["success"] == "1" for a, b in pairs)
        lost = sum(a["success"] == "1" and b["success"] == "0" for a, b in pairs)
        steps = [int(b["steps"]) - int(a["steps"]) for a, b in pairs if a["success"] == b["success"] == "1"]
        summaries.append({"size": size, "train_seed": seed, "variant": variant, "pairs": len(pairs),
                          "rescued": rescued, "lost": lost, "delta_pp": 100 * (rescued - lost) / len(pairs),
                          "shared_successes": len(steps), "shared_steps_delta": mean(steps) if steps else None})
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--previous", type=Path, required=True)
    args = parser.parse_args()
    root, previous = args.root.resolve(), args.previous.resolve()
    maps, frozen = (read_json(root / name) for name in ("maps.json", "frozen.json"))
    rows = read_rows(root / "final_episodes.csv")
    variants = audit(root, previous, maps, frozen, rows)
    per_seed = metrics(rows)
    write_rows(root / "final_metrics_by_seed.csv", per_seed)
    audits = {
        seed: audit_training_layouts(
            checkpoint_for(root, previous, seed).parent, {"development": maps["development"], "holdout": maps["final"]}
        ) for seed in range(5)
    }
    write_json(root / "training_audit.json", audits)
    aggregates = {}
    for variant in variants:
        for size in ("6", "8"):
            parts = [row for row in per_seed if row["size"] == size and row["variant"] == variant]
            scores = [row["success_pp"] for row in parts]
            aggregates[variant, size] = float(mean(scores)), float(stdev(scores)), min(scores)
    sample, _, worst = aggregates["sample", "8"]
    delta_six = aggregates["sample", "6"][0] - aggregates["greedy", "6"][0]
    outcome = {"pass_96": sample >= 96, "pass_worst_seed": worst >= 94, "pass_6x6": delta_six >= -2,
               "sample_mean_8x8": sample, "sample_worst_8x8": worst, "sample_6x6_delta_pp": delta_six}
    write_json(root / "acceptance.json", outcome)

    lines = [
        "# DoorKey 五种子零样本 8×8 确认实验", "",
        f"使用五个独立训练种子和 {len(maps['final']['8'])} 张新 8×8 布局。"
        f"共核验 {len(rows):,} 次运行。学习策略的 8×8 平均成绩为 **{sample:.2f}%**，"
        f"最差种子为 **{worst:.2f}%**，采样相对贪心的 6×6 平均变化为 **{delta_six:+.2f} 个百分点**。", "",
        "| 推理 | 尺寸 | 五种子成功率 | 均值 ± 跨种子标准差 |",
        "|---|---|---|---|",
    ]
    for (variant, size), (average, spread, _) in aggregates.items():
        scores = [row["success_pp"] for row in per_seed if row["size"] == size and row["variant"] == variant]
        lines.append(f"| {variant} | {size}×{size} | {', '.join(f'{score:.2f}%' for score in scores)} | "
                     f"{average:.2f}% ± {spread:.2f} |")
    lines += ["", "随机推理每张图以三个登记的动作种子重复，先在训练种子内平均，再给五个训练种子等权。"
              "局部规划仅消费局部观测，并在原 LSTM 继续推进时覆盖部分动作。", "",
              "## 8×8 配对行为", "",
              "| 推理 | 救回／丢失对贪心 | 停滞超时／局数 | 开门后到达／开门 | 触发规划的局数 |",
              "|---|---:|---:|---:|---:|"]
    for variant in variants:
        subset = [row for row in per_seed if row["size"] == "8" and row["variant"] == variant]
        count = {key: sum(row[key] for row in subset) for key in
                 ("rescued_vs_greedy", "lost_vs_greedy", "stagnant", "episodes",
                  "opened", "opened_failed", "episodes_with_plan")}
        lines.append(f"| {variant} | {count['rescued_vs_greedy']}／{count['lost_vs_greedy']} | "
                     f"{count['stagnant']}／{count['episodes']} | "
                     f"{count['opened'] - count['opened_failed']}／{count['opened']} | {count['episodes_with_plan']} |")
    selected = frozen["selection"]["selected"]
    if selected != "sample":
        paired = paired_planning(rows, selected)
        write_rows(root / "final_planner_pairs.csv", paired)
        eight = [row for row in paired if row["size"] == "8"]
        deltas = ", ".join(f"{row['delta_pp']:+.2f}" for row in eight)
        step_delta = mean(row["shared_steps_delta"] for row in eight if row["shared_steps_delta"] is not None)
        lines.extend(["", f"最终集上，混合推理相对采样的 8×8 逐种子成功率变化为 {deltas} 个百分点。"
                           f"在共同成功的配对中，逐种子的平均步数差等权平均为 {step_delta:+.2f} 步。"])
    report = PROJECT_ROOT / "docs/results/summary/high_score/REPORT.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    run_path = root.relative_to(PROJECT_ROOT)
    previous_path = previous.relative_to(PROJECT_ROOT)
    overlap = ", ".join(str(row["holdout_size6_overlap"]) for row in audits.values())
    lines += ["", "逐种子回报、成功步数、停滞率和配对步数保存在运行目录的 `final_metrics_by_seed.csv`。"
              f"各训练种子的 6×6 评测地图和训练地图重合数为 {overlap} 张。8×8 地图仅用于评测。", "",
              "## 复现", "", "```bash",
              f"python -m src.experiments.high_score final --root {run_path} --previous {previous_path}",
              f"python -m src.reporting.high_score --root {run_path} --previous {previous_path}",
              "```", ""]
    report.write_text("\n".join(lines), encoding="utf-8")
    print(outcome, flush=True)


if __name__ == "__main__":
    main()
