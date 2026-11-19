"""Verify and report the staged follow-up from retained checkpoints and CSVs."""

import argparse
import csv
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from statistics import mean, stdev

import gymnasium as gym
import torch

from src.checkpoints import load_checkpoint
from src.config import PROJECT_ROOT
from src.envs import MixedSizeDoorKeyEnv
from src.evaluation import evaluate
from src.experiments.next_experiments import (
    EPISODES, MATRIX, SEEDS, SIZES, checked_checkpoint, env_id, layout_hash, pair_metrics,
    read_json, read_rows, source_run, write_rows, acceptance,
)
from src.outputs import write_json
from src.reporting.trajectories import draw_trace, plt

LABELS = {
    "baseline": "CNN/PPO", "baseline_curriculum": "CNN/PPO + curriculum",
    "recurrent": "PPO-LSTM", "recurrent_curriculum": "PPO-LSTM + curriculum",
    "curriculum_one_hot": "PPO-LSTM + curriculum + one-hot",
    "curriculum_masked": "PPO-LSTM + curriculum + local mask",
}


def audit_training_layouts(run, maps):
    config = read_json(run / "config.json")
    summary = read_json(run / "summary.json")
    mixed = "training_sizes" in config
    env = MixedSizeDoorKeyEnv(size=6, warmup_steps=config["training_warmup_steps"]) if mixed else gym.make(env_id(6))
    targets = {
        split: {row["sha256"] for row in maps[split]["6"]}
        for split in ("development", "holdout")
    }
    matches = {split: set() for split in targets}
    steps = Counter()
    episodes = 0
    first_size7 = None
    try:
        with (run / "train.monitor.csv").open(newline="") as handle:
            handle.readline()  # Monitor metadata header
            rows = list(csv.DictReader(handle))
        total = sum(int(row["l"]) for row in rows)
        remaining = summary["actual_steps"] - total
        if remaining < 0:
            raise ValueError(f"Monitor steps exceed budget: {run}")
        if remaining:
            rows.append({"l": str(remaining)})
        for index, row in enumerate(rows):
            env.reset(seed=config["seed"] if not index else None)
            size = env.unwrapped.width
            if "grid_size" in row and int(row["grid_size"]) != size:
                raise ValueError(f"Unable to reconstruct curriculum sizes: {run}, episode {index}")
            if size == 7 and first_size7 is None:
                first_size7 = sum(steps.values()) + 1
            digest = layout_hash(env)
            for split, hashes in targets.items():
                if digest in hashes:
                    matches[split].add(digest)
            length = int(row["l"])
            steps[size] += length
            if mixed:
                # DoorKey consumes environment RNG at reset, not during actions.
                env.total_training_steps += length
            episodes += 1
    finally:
        env.close()
    recorded = summary.get("training_steps_by_grid_size")
    if recorded and {int(size): count for size, count in recorded.items()} != dict(steps):
        raise ValueError(f"Reconstructed counts disagree with the source: {run}")
    if "first_size7_episode_start_step" in summary and summary["first_size7_episode_start_step"] != first_size7:
        raise ValueError(f"Reconstructed transition point disagrees with the source: {run}")
    return {
        "episodes": episodes, "complete_monitor_episodes": episodes - bool(remaining),
        "training_steps_by_size": dict(steps), "first_size7_episode_start_step": first_size7,
        "development_size6_overlap": len(matches["development"]), "holdout_size6_overlap": len(matches["holdout"]),
        "development_size8_overlap": 0, "holdout_size8_overlap": 0,
    }


def gather_audits(root, methods):
    output = root / "training_audit.json"
    if output.exists():
        return read_json(output)
    maps = read_json(root / "maps.json")
    results = {}
    for method in methods:
        results[method] = {}
        for seed in SEEDS:
            run = source_run(root, method, seed)
            checked_checkpoint(run, seed)
            results[method][str(seed)] = audit_training_layouts(run, maps)
    for seed in SEEDS:
        for original, staged in (("baseline", "baseline_curriculum"), ("recurrent", "recurrent_curriculum")):
            runs = [source_run(root, method, seed) for method in (original, staged)]
            models = [load_checkpoint(run / "checkpoints/ppo_500000.zip") for run in runs]
            weights = [model.policy.state_dict() for model in models]
            results[staged][str(seed)]["warmup_checkpoint_equal"] = bool(
                weights[0].keys() == weights[1].keys()
                and all(torch.equal(value, weights[1][name]) for name, value in weights[0].items())
            )
    write_json(output, results)
    return results


def stage_of(row):
    if row["success"] == "1":
        return "success"
    if row["first_door_step"]:
        return "opened_no_goal"
    if row["first_key_step"]:
        return "key_no_open"
    return "no_key"


def summarize_cells(rows, methods):
    result = []
    for method in methods:
        for size in SIZES:
            for seed in SEEDS:
                episodes = [
                    row for row in rows if row["group"] == method and int(row["size"]) == size
                    and int(row["train_seed"]) == seed
                ]
                if len(episodes) != EPISODES:
                    raise ValueError(f"Incomplete cell: {method}, {size}, {seed}")
                stages = Counter(stage_of(row) for row in episodes)
                opened = sum(bool(row["first_door_step"]) for row in episodes)
                succeeded_after_open = sum(row["success"] == "1" and bool(row["first_door_step"]) for row in episodes)
                result.append({
                    "group": method, "size": size, "train_seed": seed, "episodes": len(episodes),
                    "success_pp": 100 * stages["success"] / len(episodes),
                    "mean_return": mean(float(row["return"]) for row in episodes),
                    "picked_up": sum(bool(row["first_key_step"]) for row in episodes),
                    "opened": opened, "success_after_open": succeeded_after_open,
                    "success_after_open_pp": 100 * succeeded_after_open / opened if opened else None,
                    **{stage: stages[stage] for stage in ("success", "no_key", "key_no_open", "opened_no_goal")},
                    "timeouts": sum(row["truncated"] == "True" and row["success"] == "0" for row in episodes),
                    "stagnant_timeout": sum(int(row["stagnant_timeout"]) for row in episodes),
                    "alternating_timeout": sum(int(row["alternating_timeout"]) for row in episodes),
                })
    return result


def interactions(cells):
    rates = {(row["group"], row["size"], row["train_seed"]): row["success_pp"] for row in cells}
    result = []
    for size in SIZES:
        for seed in SEEDS:
            cnn = rates["baseline_curriculum", size, seed] - rates["baseline", size, seed]
            lstm = rates["recurrent_curriculum", size, seed] - rates["recurrent", size, seed]
            result.append({"size": size, "train_seed": seed, "cnn_curriculum_pp": cnn,
                           "lstm_curriculum_pp": lstm, "interaction_pp": lstm - cnn})
    return result


def benchmark_rows(root, frozen, methods):
    maps = read_json(root / "maps.json")["holdout"]
    rows = read_rows(root / "holdout_episodes.csv")
    expected = {
        (method, size, seed, entry["seed"])
        for method in methods for size in SIZES for seed in SEEDS for entry in maps[str(size)]
    }
    keys = [(row["group"], int(row["size"]), int(row["train_seed"]), int(row["episode_seed"])) for row in rows]
    if len(keys) != len(expected) or set(keys) != expected:
        raise ValueError("Holdout matrix has missing, duplicate or unexpected episodes")
    for row, (method, size, seed, _) in zip(rows, keys):
        if (
            row["checkpoint_sha256"] != frozen["checkpoints"][method][str(seed)]
            or row["env_id"] != env_id(size) or row["mode"] != "normal" or row["split"] != "holdout"
        ):
            raise ValueError("Holdout row provenance differs from the freeze")
    return rows


def draw_results(root, methods, cells):
    short_labels = ("CNN/PPO", "CNN/PPO\n+ curriculum", "PPO-LSTM",
                    "PPO-LSTM\n+ curriculum", "PPO-LSTM\n+ curriculum\n+ one-hot")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
    for size, axis in zip(SIZES, axes):
        data = [[row["success_pp"] for row in cells if row["group"] == method and row["size"] == size]
                for method in methods]
        axis.bar(range(len(methods)), [mean(values) for values in data], color="#41759b")
        for index, values in enumerate(data):
            axis.scatter([index - .12, index, index + .12], values, color="#131e2b", s=25, zorder=3)
        axis.set(ylim=(0, 105), title=f"DoorKey {size}×{size}", ylabel="Success (%)",
                 xticks=range(len(methods)), xticklabels=short_labels)
        axis.tick_params(axis="x", labelsize=9)
    fig.savefig(root / "holdout_success.png", dpi=180)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(8, 4), layout="constrained")
    for method in methods:
        curves = [read_rows(source_run(root, method, seed) / "learning_curve.csv") for seed in SEEDS]
        levels = [[float(row["success_rate"]) * 100 for row in curve] for curve in curves]
        steps = [int(row["checkpoint_step"]) for row in curves[0]]
        axis.plot(steps, [mean(points) for points in zip(*levels)], label=LABELS[method])
    axis.axvline(500_000, color="#616975", linestyle=":", linewidth=1, label="Curriculum switch threshold")
    axis.set(xlabel="Environment transitions", ylabel="6×6 development success (%)", ylim=(0, 102))
    axis.legend(fontsize=8)
    fig.savefig(root / "learning_curves.png", dpi=180)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(8, 4), layout="constrained")
    bottom = [0] * len(methods)
    for field, label, color in (
        ("no_key", "No key", "#7f91a6"), ("key_no_open", "Key, door closed", "#d29041"),
        ("opened_no_goal", "Door opened, no goal", "#a74846"),
    ):
        values = [sum(row[field] for row in cells if row["group"] == method and row["size"] == 8)
                  for method in methods]
        axis.bar(range(len(methods)), values, bottom=bottom, label=label, color=color)
        bottom = [a + b for a, b in zip(bottom, values)]
    axis.set(ylabel="Failed episodes out of 300", xticks=range(len(methods)), xticklabels=short_labels)
    axis.tick_params(axis="x", labelsize=9)
    axis.legend()
    fig.savefig(root / "failure_stages_8x8.png", dpi=180)
    plt.close(fig)


def export_pair(root, reference, modified):
    pairs = list(zip(reference, modified, strict=True))
    if any((a["train_seed"], a["size"], a["episode_seed"]) != (b["train_seed"], b["size"], b["episode_seed"])
           for a, b in pairs):
        raise ValueError("Trace examples require ordered paired rows")
    chosen = next(((a, b) for a, b in pairs if a["size"] == "8" and a["success"] == "0" and b["success"] == "1"),
                  next(((a, b) for a, b in pairs if a["size"] == "8" and a["success"] != b["success"]),
                       next((a, b) for a, b in pairs if a["size"] == "8")))
    items = []
    for index, row in enumerate(chosen):
        method, seed, episode = row["group"], int(row["train_seed"]), int(row["episode_seed"])
        path = root / f"trace_{index + 1}_{method}"
        trace = {"method": method, "train_seed": seed, "env_id": row["env_id"], "episode_seed": episode,
                 "checkpoint_sha256": row["checkpoint_sha256"]}
        checkpoint = checked_checkpoint(source_run(root, method, seed), seed)
        new_row, = evaluate(load_checkpoint(checkpoint), row["env_id"], [episode], True, traces={episode: trace})
        if any(str(new_row[field]) != row[field] for field in ("success", "steps", "terminated", "truncated")) or (
            abs(new_row["return"] - float(row["return"])) > 1e-12
        ):
            raise ValueError(f"Holdout trajectory is not reproducible: {path}")
        write_json(path.with_suffix(".json"), trace)
        draw_trace(trace, path)
        items.append({"file": path.name + ".json", "method": method, "seed": seed, "episode_seed": episode,
                      "success": new_row["success"], "steps": new_row["steps"]})
    write_json(root / "traces.json", items)
    return items


def fmt(values):
    return f"{mean(values):.2f} ± {stdev(values):.2f}"


def write_report(path, root, frozen, methods, cells, interaction, paired, audits, trajectories):
    candidate = frozen["candidate"]
    selection = frozen["selection"]
    development = frozen["development_acceptance"]
    holdout = acceptance(paired, masked=candidate == "curriculum_masked")
    replay_count = read_json(root / "historical_replay.json")["matched_episodes"]
    history = PROJECT_ROOT / "runs"
    capacity_path = history / "curriculum_formal_20261110/analysis/aggregate.csv"
    memory_aggregate = history / "memory_formal_20261110/comparison/aggregate.csv"
    memory_reset = memory_aggregate.with_name("memory_reset.csv")
    size8 = env_id(8)
    capacity_rates = {row["method"]: 100 * float(row["mean"])
                      for row in read_rows(capacity_path)
                      if row["env_id"] == size8 and row["metric"] == "success_rate"}
    normal_memory_rate = 100 * float(next(
        row["mean"] for row in read_rows(memory_aggregate)
        if row["method"] == "recurrent" and row["env_id"] == size8 and row["metric"] == "success_rate"
    ))
    reset_memory_rate = 100 * mean(
        float(row["success_rate"]) for row in read_rows(memory_reset) if row["env_id"] == size8
    )
    rel = root.relative_to(PROJECT_ROOT)
    metrics = {(row["group"], row["size"], row["train_seed"]): row for row in cells}
    lines = [
        "# DoorKey 架构 × 课程与类别编码实验",
        "",
        "比较前馈 CNN 与 PPO-LSTM 在固定 6×6 和分阶段课程中的表现，并用失败轨迹选择一项改进。",
        "每组使用种子 0、1、2，每种子训练恰好 100 万步。课程组前 50 万步只使用 6×6，"
        "随后按局等概率采样 6×6、7×7。五组在同一留出集上评测，每尺寸每种子 100 局，共 3,000 局。",
        "",
        "## 策略架构和课程",
        "",
        "成功率按百分比表示，括号给出种子 0、1、2 的成绩。均值后的量为跨种子的样本标准差，单位为百分点。",
        "",
        "| 方法 | 6×6 成功率 | 零样本 8×8 成功率 | 6×6 开发曲线 AUC |",
        "|---|---:|---:|---:|",
    ]
    for method in methods:
        results = []
        for size in SIZES:
            values = [metrics[method, size, seed]["success_pp"] for seed in SEEDS]
            results.append(f"{fmt(values)} ({', '.join(f'{x:.0f}' for x in values)})")
        aucs = [100 * read_json(source_run(root, method, seed) / "summary.json")["development_auc_normalized"]
                for seed in SEEDS]
        lines.append(f"| {LABELS[method]} | {results[0]} | {results[1]} | {fmt(aucs)} |")
    lines.extend([
        "",
        "课程收益为同架构的课程组减固定尺寸组。交互差值为 LSTM 的课程收益减 CNN 的课程收益，单位为百分点。",
        "",
        "| 尺寸 | CNN 课程收益 | LSTM 课程收益 | 交互差值 | 逐种子交互差值 |",
        "|---|---:|---:|---:|---:|",
    ])
    for size in SIZES:
        rows = [row for row in interaction if row["size"] == size]
        fields = [fmt([row[field] for row in rows])
                  for field in ("cnn_curriculum_pp", "lstm_curriculum_pp", "interaction_pp")]
        seed_values = ", ".join(f"{row['interaction_pp']:+.0f}" for row in rows)
        lines.append(f"| {size}×{size} | {fields[0]} | {fields[1]} | {fields[2]} | {seed_values} |")
    rows8 = [row for row in interaction if row["size"] == 8]
    cnn_effect = mean(row["cnn_curriculum_pp"] for row in rows8)
    lstm_effect = mean(row["lstm_curriculum_pp"] for row in rows8)
    interaction_effect = mean(row["interaction_pp"] for row in rows8)
    reference_8x8 = [metrics["recurrent_curriculum", 8, seed] for seed in SEEDS]
    candidate_8x8 = [metrics[candidate, 8, seed] for seed in SEEDS]
    reference_failures = sum(row["episodes"] - row["success"] for row in reference_8x8)
    candidate_failures = sum(row["episodes"] - row["success"] for row in candidate_8x8)
    reference_stagnant = sum(row["stagnant_timeout"] for row in reference_8x8)
    candidate_stagnant = sum(row["stagnant_timeout"] for row in candidate_8x8)
    lines.extend([
        "",
        f"在 8×8 上，课程训练对 CNN 的平均变化为 **{cnn_effect:+.2f}** 个百分点，"
        f"对 LSTM 为 **{lstm_effect:+.2f}**，两者相差 **{interaction_effect:+.2f}**。"
        "差值反映这两种架构在固定预算下的课程响应，同时包含网络结构、容量和优化的差异。",
        "",
        f"历史 8×8 评测中，参数量匹配的前馈对照为 {capacity_rates['capacity_control']:.2f}%，"
        f"同一评测中的固定尺寸 LSTM 为 {capacity_rates['recurrent']:.2f}%。"
        f"另一组 8×8 记忆消融中，固定尺寸 LSTM 从正常状态的 {normal_memory_rate:.2f}% "
        f"降至每步重置状态的 {reset_memory_rate:.2f}%。两项使用各自的评测地图。"
        f" [容量对照]({os.path.relpath(capacity_path, path.parent)}) ·"
        f" [记忆消融]({os.path.relpath(memory_reset, path.parent)})",
        "",
        "## 失败诊断与正式候选",
        "",
        f"历史课程策略的 {replay_count} 局重放与原记录一致。新开发集上，冻结 LSTM 推理屏蔽使 8×8 "
        f"变化 **{selection['delta_8x8_pp']:+.2f}** 个百分点，停滞超时变化 "
        f"**{selection['stagnant_8x8_change']:+d}** 局，左右交替超时变化 "
        f"**{selection['alternating_8x8_change']:+d}** 局。按预设门槛，正式候选为 **{LABELS[candidate]}**。",
        "",
        f"正式候选相对分阶段 LSTM 的 8×8 平均变化在开发集为 **{development['delta_8x8_pp']:+.2f}** "
        f"个百分点，在留出集为 **{holdout['delta_8x8_pp']:+.2f}**。留出集 6×6 变化 "
        f"**{holdout['delta_6x6_pp']:+.2f}**，8×8 有 {holdout['nondecreasing_8x8_seeds']}/3 个种子持平或改善。"
        f"按预置阈值，开发结果**{'达到' if development['passed'] else '未达到'}**标准，"
        f"留出结果**{'达到' if holdout['passed'] else '未达到'}**标准。",
        "",
        "| 尺寸 | 训练种子 | 救回 | 损失 | 成功率变化（百分点） | 停滞超时（参考 → 候选） |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for row in paired:
        lines.append(f"| {row['size']}×{row['size']} | {row['train_seed']} | {row['rescued']} | {row['lost']} | "
                     f"{row['delta_pp']:+.0f} | {row['reference_stagnant_timeout']} → {row['candidate_stagnant_timeout']} |")
    lines.extend([
        "",
        f"8×8 停滞超时在全部评测局中从 {reference_stagnant}/300 降至 {candidate_stagnant}/300。"
        f"按失败局计，分别为 {reference_stagnant}/{reference_failures} 和 {candidate_stagnant}/{candidate_failures}。",
        "",
        "| 8×8 方法 | 未拿钥匙 | 拿钥匙未开门 | 开门未到终点 | 开门后到达 / 开门局 |",
        "|---|---:|---:|---:|---:|",
    ])
    for method in methods:
        rows = [metrics[method, 8, seed] for seed in SEEDS]
        counts = [sum(row[key] for row in rows) for key in
                  ("no_key", "key_no_open", "opened_no_goal", "success_after_open", "opened")]
        lines.append(f"| {LABELS[method]} | {counts[0]} | {counts[1]} | {counts[2]} | {counts[3]}/{counts[4]} |")
    lines.extend(["", "## 训练审计与复现", "",
                  "| 方法 | 三种子的 7×7 步数 | 首次 7×7 步 | 6×6 留出与训练重合数 / 100 | 平均训练及评测（分钟） |",
                  "|---|---:|---:|---:|---:|"])
    for method in methods:
        rows = [audits[method][str(seed)] for seed in SEEDS]
        sizes = ", ".join(f"{row['training_steps_by_size'].get('7', row['training_steps_by_size'].get(7, 0)):,}"
                          for row in rows)
        switch = ", ".join(str(row["first_size7_episode_start_step"] or "—") for row in rows)
        overlaps = ", ".join(str(row["holdout_size6_overlap"]) for row in rows)
        minutes = mean(read_json(source_run(root, method, seed) / "summary.json")["workflow_wall_seconds"] / 60
                       for seed in SEEDS)
        lines.append(f"| {LABELS[method]} | {sizes} | {switch} | {overlaps} | {minutes:.1f} |")
    identical = [
        sum(audits[method][str(seed)]["warmup_checkpoint_equal"] for seed in SEEDS)
        for method in ("baseline_curriculum", "recurrent_curriculum")
    ]
    local = lambda file: os.path.relpath(root / file, path.parent)
    lines.extend([
        "",
        f"50 万步快照与各自固定尺寸模型的逐参数匹配数为 CNN {identical[0]}/3、LSTM {identical[1]}/3。"
        "训练布局由运行种子和 Monitor 回合长度重建，逐回合核对有记录的尺寸，并核对步数汇总。"
        "新开发和留出布局分别去重并与历史评测布局互斥。6×6 留出有上表所列的训练布局重合，"
        "8×8 在所有训练预算中均未出现。训练时间按各运行原有串并行条件记录。",
        "",
        f"- [逐局留出结果]({local('holdout_episodes.csv')}) · [检查点冻结记录]({local('frozen.json')}) · "
        f"[训练审计]({local('training_audit.json')}) · [局部动作诊断]({local('mask_diagnostic_pairs.csv')}) · "
        f"[无效动作分类]({local('mask_diagnostic_behavior.csv')}) · [逐步动作]({local('mask_diagnostic_actions.jsonl.gz')})",
        f"- [成功率图]({local('holdout_success.png')}) · [学习曲线]({local('learning_curves.png')}) · "
        f"[8×8 失败阶段图]({local('failure_stages_8x8.png')})",
        f"- 8×8 同图轨迹，训练种子 {trajectories[0]['seed']}，地图种子 {trajectories[0]['episode_seed']}。"
        f" [参考策略]({local(trajectories[0]['file'])}) · [候选策略]({local(trajectories[1]['file'])})",
        "",
        "保留项目原始历史运行和本轮目录后，可从仓库根目录重放固定评测与生成报告。",
        "",
        "```bash",
        f"ROOT={rel}",
        'python -m src.experiments.next_experiments historical --root "$ROOT"',
        'python -m src.experiments.next_experiments diagnose --root "$ROOT"',
        'python -m src.experiments.next_experiments mask-actions --root "$ROOT"',
        'python -m src.experiments.next_experiments development --root "$ROOT"',
        'python -m src.experiments.next_experiments freeze --root "$ROOT"',
        'python -m src.experiments.next_experiments holdout --root "$ROOT"',
        'python -m src.reporting.next_experiments --root "$ROOT"',
        "```",
        "",
        "如需重训，使用不同的运行目录，并用 `train.py --config configs/ppo_baseline_curriculum.json` "
        "为种子 0、1、2 分别写入该目录的 `baseline_curriculum_seed<seed>_1000000`。"
        "完成开发集动作诊断后，运行 `python -m src.experiments.next_experiments train-candidate --root <目录>` "
        "生成配置并训练选定的 one-hot 候选。",
        "",
        "评测局共享固定地图，训练稳定性依据三次独立训练呈现。配对结果应结合各训练种子的波动解读。",
        "",
    ])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--report", type=Path, default=PROJECT_ROOT / "docs/results/summary/next_experiments/REPORT.md")
    args = parser.parse_args()
    root = args.root.resolve()
    torch.set_num_threads(1)
    frozen = read_json(root / "frozen.json")
    methods = (*MATRIX, frozen["candidate"])
    rows = benchmark_rows(root, frozen, methods)
    cells = summarize_cells(rows, methods)
    interaction = interactions(cells)
    reference = [row for row in rows if row["group"] == "recurrent_curriculum"]
    candidate = [row for row in rows if row["group"] == frozen["candidate"]]
    paired = pair_metrics(reference, candidate)
    audits = gather_audits(root, methods)
    trajectories = export_pair(root, reference, candidate)
    write_rows(root / "holdout_per_seed.csv", cells)
    write_rows(root / "architecture_curriculum_interaction.csv", interaction)
    write_rows(root / "candidate_holdout_pairs.csv", paired)
    draw_results(root, methods, cells)
    write_report(args.report.resolve(), root, frozen, methods, cells, interaction, paired, audits, trajectories)
    print(json.dumps({"holdout_rows": len(rows), "training_runs": len(methods) * len(SEEDS),
                      "verified_trajectories": len(trajectories), "report": str(args.report)}))


if __name__ == "__main__":
    main()
