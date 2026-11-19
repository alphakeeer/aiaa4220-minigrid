"""Paired zero-shot evaluation for the conditional training-mask intervention."""

import argparse
from pathlib import Path
from statistics import mean

import torch

from src.checkpoints import load_checkpoint
from src.envs import make_env
from src.evaluation import evaluate
from src.experiments.high_score import action_seed, checkpoint_for, digest
from src.experiments.next_experiments import checked_checkpoint, env_id, layout_hash, read_json, write_rows
from src.outputs import write_json


def make_maps(root, evaluation_root, previous):
    path = root / "maps.json"
    if path.exists():
        return read_json(path)
    manifests = [read_json(folder / "maps.json") for folder in (previous, evaluation_root)]
    pilot = previous / "stochastic_diagnostic/fresh_verification/frozen_protocol.json"
    maps = {"development": {}, "final": {}}
    for size in (6, 8):
        seen = {row["sha256"] for manifest in manifests for split in manifest.values() for row in split[str(size)]}
        if size == 8:
            seen.update(row["sha256"] for row in read_json(pilot)["maps"])
        env = make_env(env_id(size))
        try:
            for filename in (*Path("configs").glob("eval_seeds*.json"), previous / "candidate_training_seeds.json"):
                for seed in read_json(filename)["final_test"]:
                    env.reset(seed=seed)
                    seen.add(layout_hash(env))
            for split, first in (("development", 13_000_000), ("final", 14_000_000)):
                selected = []
                limit = 200 if split == "final" and size == 8 else 100
                while len(selected) < limit:
                    env.reset(seed=first)
                    sha = layout_hash(env)
                    if sha not in seen:
                        selected.append({"seed": first, "sha256": sha})
                        seen.add(sha)
                    first += 1
                maps[split][str(size)] = selected
        finally:
            env.close()
    write_json(path, maps)
    return maps


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("maps", "development", "final"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--evaluation-root", type=Path, required=True)
    parser.add_argument("--previous", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=[0, 3, 4])
    args = parser.parse_args()
    root, evaluation_root, previous = args.root, args.evaluation_root, args.previous
    torch.set_num_threads(1)
    maps = make_maps(root, evaluation_root, previous)
    if args.stage == "maps":
        return

    paths = {(str(seed), "original"): checkpoint_for(evaluation_root, previous, seed) for seed in args.seeds}
    paths.update({(str(seed), "mask"): checked_checkpoint(root / f"masked_seed{seed}_1000000", seed)
                  for seed in args.seeds})
    if args.stage == "final":
        dev = read_json(root / "development_summary.json")
        if not dev["promote"]:
            raise ValueError("The masked candidate did not pass the development gate")
        freeze_path = root / "frozen.json"
        freeze = {"maps": digest(root / "maps.json"), "development": digest(root / "development_summary.json"),
                  "source": {file: digest(Path(file)) for file in
                             ("src/experiments/masked_followup.py", "src/models/masked_policy.py",
                              "src/behavior.py", "src/evaluation.py")},
                  "checkpoints": {f"{seed}_{group}": digest(path) for (seed, group), path in paths.items()}}
        if freeze_path.exists() and read_json(freeze_path) != freeze:
            raise ValueError("Confirmation no longer matches the frozen inputs")
        if not freeze_path.exists():
            write_json(freeze_path, freeze)

    results = []
    cells = {}
    for (seed, group), path in paths.items():
        model = load_checkpoint(path)
        for size in (6, 8):
            ids = [row["seed"] for row in maps[args.stage][str(size)]]
            for mode in ("greedy", "sample"):
                rows = []
                for repeat in range(3 if mode == "sample" else 1):
                    rng = {item: action_seed(int(seed), item, repeat) for item in ids} if mode == "sample" else None
                    evaluated = evaluate(model, env_id(size), ids, mode == "greedy", behavior=True,
                                         action_seeds=rng)
                    rows.extend({"group": group, "train_seed": int(seed), "size": size, "mode": mode,
                                 "repeat": repeat, "checkpoint_sha256": digest(path), **row} for row in evaluated)
                results.extend(rows)
                cells[seed, group, size, mode] = 100 * mean(row["success"] for row in rows)
    write_rows(root / f"{args.stage}_episodes.csv", results)
    scores = {group: {str(size): {mode: [cells[str(seed), group, size, mode] for seed in args.seeds]
              for mode in ("greedy", "sample")} for size in (6, 8)} for group in ("original", "mask")}
    improvement = mean(scores["mask"]["8"]["sample"]) - mean(scores["original"]["8"]["sample"])
    six_change = mean(scores["mask"]["6"]["sample"]) - mean(scores["original"]["6"]["sample"])
    report = {"seeds": args.seeds, "scores": scores, "sample_8x8_delta_pp": improvement,
              "sample_6x6_delta_pp": six_change, "promote": improvement >= 3 and six_change >= -2}
    write_json(root / f"{args.stage}_summary.json", report)
    print(report, flush=True)


if __name__ == "__main__":
    main()
