"""Freeze fresh DoorKey splits, select an inference variant, and confirm it."""

import argparse
from hashlib import sha256
from pathlib import Path
from statistics import mean, stdev

import torch

from src.checkpoints import load_checkpoint
from src.config import PROJECT_ROOT
from src.envs import make_env
from src.evaluation import evaluate
from src.experiments.next_experiments import (
    checked_checkpoint, env_id, layout_hash, read_json, read_rows, source_run, write_rows,
)
from src.local_planner import VisibleGoalPlanner
from src.outputs import write_json

VARIANTS = ("greedy", "sample", "greedy_plan", "sample_plan")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def action_seed(train_seed, map_seed, repeat):
    return train_seed * 10**12 + map_seed * 10 + repeat


def freeze_maps(root, previous):
    path = root / "maps.json"
    if path.exists():
        return read_json(path)
    old = read_json(previous / "maps.json")
    piloted = read_json(previous / "stochastic_diagnostic/fresh_verification/frozen_protocol.json")
    known_seeds = set()
    for file in (*sorted((PROJECT_ROOT / "configs").glob("eval_seeds*.json")),
                 previous / "candidate_training_seeds.json"):
        known_seeds.update(read_json(file)["final_test"])
    result = {"development": {}, "final": {}}
    for size in (6, 8):
        seen = {row["sha256"] for split in old.values() for row in split[str(size)]}
        if size == 8:
            seen.update(row["sha256"] for row in piloted["maps"])
        env = make_env(env_id(size))
        try:
            for seed in sorted(known_seeds):
                env.reset(seed=seed)
                seen.add(layout_hash(env))
            for split, start in (("development", 11_000_000), ("final", 12_000_000)):
                maps = []
                limit = 200 if split == "final" and size == 8 else 100
                while len(maps) < limit:
                    env.reset(seed=start)
                    value = layout_hash(env)
                    if value not in seen:
                        maps.append({"seed": start, "sha256": value})
                        seen.add(value)
                    start += 1
                result[split][str(size)] = maps
        finally:
            env.close()
    write_json(path, result)
    return result


def checkpoint_for(root, previous, seed):
    return checked_checkpoint(source_run(previous if seed < 3 else root, "curriculum_one_hot", seed), seed)


def run_variant(root, previous, maps, split, size, seed, variant):
    checkpoint = checkpoint_for(root, previous, seed)
    fingerprint = digest(checkpoint)
    ids = [row["seed"] for row in maps[split][str(size)]]
    sampled = variant.startswith("sample")
    path = root / split / f"{size}x{size}_{seed}_{variant}.csv"
    path.parent.mkdir(exist_ok=True)
    repeats = range(3 if sampled else 1)
    if not path.exists():
        model = load_checkpoint(checkpoint)
        rows = []
        for repeat in repeats:
            rng = {item: action_seed(seed, item, repeat) for item in ids} if sampled else None
            override = VisibleGoalPlanner() if variant.endswith("_plan") else None
            evaluated = evaluate(model, env_id(size), ids, not sampled, behavior=True,
                                 action_override=override, action_seeds=rng)
            rows.extend({"size": size, "train_seed": seed, "variant": variant, "repeat": repeat,
                         "checkpoint_sha256": fingerprint, "action_seed": rng[row["episode_seed"]] if rng else "",
                         **row} for row in evaluated)
        write_rows(path, rows)
    saved = read_rows(path)
    if (
        [(int(row["repeat"]), int(row["episode_seed"])) for row in saved]
        != [(repeat, item) for repeat in repeats for item in ids]
        or any(row["checkpoint_sha256"] != fingerprint for row in saved)
    ):
        raise ValueError(f"Saved evaluation does not match protocol: {path}")
    for row in saved:
        row.setdefault("planning_steps", "0")
    return saved


def compare(rows, seed, variant):
    reference = {(row["episode_seed"], row["repeat"]): row for row in rows
                 if int(row["train_seed"]) == seed and row["variant"] == "sample"}
    target = {(row["episode_seed"], row["repeat"]): row for row in rows
              if int(row["train_seed"]) == seed and row["variant"] == variant}
    paired = [(row, target[episode, repeat if variant.startswith("sample") else "0"])
              for (episode, repeat), row in reference.items()]
    shared = [int(b["steps"]) - int(a["steps"]) for a, b in paired if a["success"] == b["success"] == "1"]
    return 100 * mean(int(b["success"]) - int(a["success"]) for a, b in paired), mean(shared) if shared else 0


def choose(rows):
    eligible = []
    comparisons = {}
    for variant in ("greedy_plan", "sample_plan"):
        results = [compare(rows, seed, variant) for seed in range(3)]
        gain = mean(result[0] for result in results)
        steps = mean(result[1] for result in results)
        comparisons[variant] = {"delta_pp_by_seed": [result[0] for result in results], "mean_steps_delta": steps}
        if min(result[0] for result in results) >= -2 and (gain >= .5 or (gain >= -.5 and steps <= -2)):
            eligible.append((gain, -steps, variant))
    return {"selected": max(eligible)[2] if eligible else "sample", "comparisons": comparisons}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("maps", "development", "final"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--previous", type=Path, required=True)
    args = parser.parse_args()
    root, previous = args.root.resolve(), args.previous.resolve()
    torch.set_num_threads(1)
    maps = freeze_maps(root, previous)
    if args.stage == "maps":
        return
    if args.stage == "development":
        rows = [row for variant in VARIANTS for seed in range(3)
                for row in run_variant(root, previous, maps, "development", 8, seed, variant)]
        write_rows(root / "development_episodes.csv", rows)
        decision = choose(rows)
        write_json(root / "selection.json", decision)
        print(decision, flush=True)
        return
    decision = read_json(root / "selection.json")
    checkpoints = {str(seed): checkpoint_for(root, previous, seed) for seed in range(5)}
    manifest = {"selection": decision, "map_sha256": digest(root / "maps.json"),
                "development_sha256": digest(root / "development_episodes.csv"),
                "action_rng": {"repeats": 3, "formula": "train_seed * 10**12 + episode_seed * 10 + repeat"},
                "sources": {file: digest(Path(file)) for file in
                            ("src/local_planner.py", "src/behavior.py", "src/evaluation.py", "src/experiments/high_score.py")},
                "checkpoints": {seed: digest(path) for seed, path in checkpoints.items()},
                "configurations": {seed: digest(path.parent / "config.json") for seed, path in checkpoints.items()}}
    path = root / "frozen.json"
    if path.exists() and read_json(path) != manifest:
        raise ValueError("Final inputs differ from the existing freeze")
    if not path.exists():
        write_json(path, manifest)
    variants = tuple(dict.fromkeys(("greedy", "sample", decision["selected"])))
    rows = [row for size in (6, 8) for variant in variants for seed in range(5)
            for row in run_variant(root, previous, maps, "final", size, seed, variant)]
    write_rows(root / "final_episodes.csv", rows)
    summary = []
    for size in (6, 8):
        for variant in variants:
            scores = [100 * mean(int(row["success"]) for row in rows if int(row["size"]) == size
                                 and row["variant"] == variant and int(row["train_seed"]) == seed) for seed in range(5)]
            summary.append({"size": size, "variant": variant, "seed_scores": scores,
                            "mean": mean(scores), "sd": stdev(scores), "worst": min(scores)})
    write_json(root / "final_summary.json", summary)
    print(summary, flush=True)


if __name__ == "__main__":
    main()
