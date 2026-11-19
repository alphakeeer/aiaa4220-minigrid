"""Run the follow-up map split, intervention and common benchmark."""

import argparse
import csv
import gzip
import hashlib
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from time import time_ns

import torch

from src.checkpoints import load_checkpoint
from src.config import PROJECT_ROOT
from src.envs import make_env
from src.evaluation import evaluate
from src.outputs import append_csv, write_json

SIZES = (6, 8)
SEEDS = (0, 1, 2)
MATRIX = ("baseline", "baseline_curriculum", "recurrent", "recurrent_curriculum")
EPISODES = 100


def env_id(size):
    return f"MiniGrid-DoorKey-{size}x{size}-v0"


def read_json(path):
    return json.loads(path.read_text())


def read_rows(path):
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(path, rows):
    temporary = path.with_suffix(".csv.tmp")
    append_csv(temporary, rows, overwrite=True)
    temporary.replace(path)


def layout_hash(env):
    base = env.unwrapped
    grid = base.grid.encode()
    layout = bytes((*grid.shape, *map(int, base.agent_pos), int(base.agent_dir)))
    return hashlib.sha256(layout + grid.tobytes()).hexdigest()


def create_maps(root):
    path = root / "maps.json"
    if path.exists():
        return
    splits = {split: {} for split in ("historical", "development", "holdout")}
    for size in SIZES:
        env = make_env(env_id(size))
        try:
            seen = set()
            for split, start in (("historical", 6_000_000), ("development", 7_000_000), ("holdout", 8_000_000)):
                maps = []
                seed = start
                while len(maps) < EPISODES:
                    env.reset(seed=seed)
                    digest = layout_hash(env)
                    if digest not in seen or split == "historical":
                        maps.append({"seed": seed, "sha256": digest})
                        seen.add(digest)
                    seed += 1
                splits[split][size] = maps
        finally:
            env.close()
    write_json(path, splits)


def source_run(root, method, seed):
    runs = PROJECT_ROOT / "runs"
    if method in {"baseline", "recurrent"}:
        parent = runs / "memory_formal_20261110"
    elif method == "recurrent_curriculum":
        parent = runs / "curriculum_formal_20261110"
    else:
        parent = root
    return parent / f"{method}_seed{seed}_1000000"


def checked_checkpoint(run, seed):
    checkpoint = run / "final_model.zip"
    summary = read_json(run / "summary.json")
    if (
        summary["seed"] != seed
        or summary["actual_steps"] != 1_000_000
        or summary["policy_update_step"] != 1_000_000
        or not summary["checkpoint_reload_verified"]
        or not checkpoint.is_file()
    ):
        raise ValueError(f"Invalid formal run: {run}")
    return checkpoint


def evaluate_checkpoint(root, method, seed, split, *, mask=False, sizes=SIZES):
    checkpoint = checked_checkpoint(source_run(root, method, seed), seed)
    digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    maps = read_json(root / "maps.json")[split]
    mode = "mask_inference" if mask else "normal"
    output = root / split
    output.mkdir(exist_ok=True)
    rows = []
    for size in sizes:
        path = output / f"{method}_seed{seed}_{size}x{size}_{mode}.csv"
        ids = [item["seed"] for item in maps[str(size)]]
        if not path.exists():
            model = load_checkpoint(checkpoint, device="cpu")
            evaluated = evaluate(model, env_id(size), ids, True, behavior=True, mask_inference=mask)
            write_rows(path, [{
                "group": method, "train_seed": seed, "size": size, "split": split, "mode": mode,
                "checkpoint_sha256": digest, **row,
            } for row in evaluated])
        saved = read_rows(path)
        if [int(row["episode_seed"]) for row in saved] != ids or any(
            row["checkpoint_sha256"] != digest or row["group"] != method
            or int(row["train_seed"]) != seed or int(row["size"]) != size
            or row["split"] != split or row["mode"] != mode for row in saved
        ):
            raise ValueError(f"Saved evaluation does not match the requested run: {path}")
        rows.extend(saved)
    return rows


def pair_metrics(reference, candidate):
    grouped = defaultdict(list)
    key = lambda row: (int(row["size"]), int(row["train_seed"]), int(row["episode_seed"]))
    original = {key(row): row for row in reference}
    modified = {key(row): row for row in candidate}
    if original.keys() != modified.keys() or len(original) != len(reference) or len(modified) != len(candidate):
        raise ValueError("Comparison requires unique and identical paired episodes")
    for (size, seed, episode), before in original.items():
        grouped[size, seed].append((before, modified[size, seed, episode]))
    result = []
    for (size, seed), pairs in sorted(grouped.items()):
        rescued = sum(a["success"] == "0" and b["success"] == "1" for a, b in pairs)
        lost = sum(a["success"] == "1" and b["success"] == "0" for a, b in pairs)
        row = {
            "size": size, "train_seed": seed, "episodes": len(pairs),
            "rescued": rescued, "lost": lost, "delta_pp": 100 * (rescued - lost) / len(pairs),
        }
        for field in ("stagnant_timeout", "alternating_timeout"):
            row[f"reference_{field}"] = sum(int(a[field]) for a, _ in pairs)
            row[f"candidate_{field}"] = sum(int(b[field]) for _, b in pairs)
        result.append(row)
    return result


def acceptance(pairs, *, masked):
    six = [row for row in pairs if row["size"] == 6]
    eight = [row for row in pairs if row["size"] == 8]
    if len(six) != len(SEEDS) or len(eight) != len(SEEDS):
        raise ValueError("Acceptance requires every planned seed and size")
    effect = mean(row["delta_pp"] for row in eight)
    delta_six = mean(row["delta_pp"] for row in six)
    nondecreasing = sum(row["delta_pp"] >= 0 for row in eight)
    stagnant_delta = sum(row["candidate_stagnant_timeout"] - row["reference_stagnant_timeout"] for row in eight)
    alternating_delta = sum(row["candidate_alternating_timeout"] - row["reference_alternating_timeout"] for row in eight)
    passed = effect >= 3 and nondecreasing >= 2 and delta_six >= -2
    if masked:
        passed = passed and stagnant_delta < 0 and alternating_delta <= 0
    return {
        "passed": passed, "delta_8x8_pp": effect, "delta_6x6_pp": delta_six,
        "nondecreasing_8x8_seeds": nondecreasing,
        "stagnant_8x8_change": stagnant_delta, "alternating_8x8_change": alternating_delta,
    }


def diagnose(root):
    reference, masked = [], []
    for seed in SEEDS:
        reference.extend(evaluate_checkpoint(root, "recurrent_curriculum", seed, "development"))
        masked.extend(evaluate_checkpoint(root, "recurrent_curriculum", seed, "development", mask=True))
    pairs = pair_metrics(reference, masked)
    decision = acceptance(pairs, masked=True)
    decision["selected"] = "curriculum_masked" if decision["passed"] else "curriculum_one_hot"
    mechanism = []
    for size in SIZES:
        for rows in (reference, masked):
            selected = [row for row in rows if int(row["size"]) == size]
            counts = {name: sum(int(row[name]) for row in selected)
                      for name in selected[0] if name.startswith("invalid_")}
            mechanism.append({
                "size": size, "mode": selected[0]["mode"], "episodes": len(selected),
                "failures": sum(row["success"] == "0" for row in selected),
                "steps": sum(int(row["steps"]) for row in selected),
                **counts,
                "stagnant_timeout": sum(int(row["stagnant_timeout"]) for row in selected),
                "alternating_timeout": sum(int(row["alternating_timeout"]) for row in selected),
                "interventions": sum(int(row["mask_interventions"]) for row in selected),
            })
    write_rows(root / "mask_diagnostic_pairs.csv", pairs)
    write_rows(root / "mask_diagnostic_behavior.csv", mechanism)
    write_json(root / "decision.json", decision)
    print(json.dumps(decision), flush=True)


def verify_historical(root):
    previous_path = PROJECT_ROOT / "runs/curriculum_formal_20261110/analysis/fresh_episodes.csv"
    old_rows = {
        (int(row["train_seed"]), row["env_id"], int(row["episode_seed"])): row
        for row in read_rows(previous_path) if row["method"] == "recurrent_curriculum"
    }
    checked = 0
    for seed in SEEDS:
        for row in evaluate_checkpoint(root, "recurrent_curriculum", seed, "historical"):
            old = old_rows[seed, row["env_id"], int(row["episode_seed"])]
            if any(row[field] != old[field] for field in (
                "success", "steps", "terminated", "truncated", "first_key_step", "first_door_step"
            )) or abs(float(row["return"]) - float(old["return"])) > 1e-12:
                raise ValueError(f"Historical replay disagrees: {seed}, {row['env_id']}, {row['episode_seed']}")
            checked += 1
    if checked != len(SEEDS) * len(SIZES) * EPISODES:
        raise ValueError("Incomplete historical replay")
    write_json(root / "historical_replay.json", {"matched_episodes": checked})
    print(f"historical: {checked} outcomes matched", flush=True)


def export_mask_actions(root):
    """Preserve replayed proposed and executed actions in episode order."""
    path = root / "mask_diagnostic_actions.jsonl.gz"
    temporary = path.with_suffix(".tmp")
    episode_count = 0
    with gzip.open(temporary, "wt", encoding="utf-8") as output:
        for seed in SEEDS:
            checkpoint = checked_checkpoint(source_run(root, "recurrent_curriculum", seed), seed)
            model = load_checkpoint(checkpoint, device="cpu")
            for mask in (False, True):
                rows = evaluate_checkpoint(root, "recurrent_curriculum", seed, "development", mask=mask)
                for size in SIZES:
                    saved = [row for row in rows if int(row["size"]) == size]
                    traces = {int(row["episode_seed"]): {} for row in saved}
                    reproduced = evaluate(
                        model, env_id(size), traces, True, mask_inference=mask, traces=traces,
                    )
                    for old, new in zip(saved, reproduced, strict=True):
                        fields = ("episode_seed", "steps", "success", "terminated", "truncated", "mask_interventions")
                        if any(old[field] != str(new[field]) for field in fields) or (
                            abs(float(old["return"]) - new["return"]) > 1e-12
                        ):
                            raise ValueError(f"Action replay differs from saved evaluation: {old}")
                        steps = traces[new["episode_seed"]]["steps"]
                        proposed = "".join(str(step["proposed_action"]) for step in steps)
                        actions = "".join(str(step["action"]) for step in steps)
                        record = {
                            **{field: old[field] for field in
                               ("mode", "env_id", "train_seed", "episode_seed", "checkpoint_sha256")},
                            "steps": len(steps), "interventions": new["mask_interventions"],
                            "proposed": proposed, "executed": actions,
                        }
                        output.write(json.dumps(record, separators=(",", ":")) + "\n")
                        episode_count += 1
    if episode_count != 2 * len(SEEDS) * len(SIZES) * EPISODES:
        raise ValueError("Incomplete mask diagnostic action replay")
    temporary.replace(path)
    print(f"mask actions: {episode_count} verified episodes", flush=True)


def freeze(root):
    decision = read_json(root / "decision.json")
    candidate = decision["selected"]
    if (root / "frozen.json").exists():
        if read_json(root / "frozen.json")["candidate"] != candidate:
            raise ValueError("Candidate differs from the existing freeze")
        return
    development = read_rows(root / "development_episodes.csv")
    reference = [row for row in development if row["group"] == "recurrent_curriculum"]
    modified = [row for row in development if row["group"] == candidate]
    pairs = pair_metrics(reference, modified)
    if sum(row["episodes"] for row in pairs) != len(SEEDS) * len(SIZES) * EPISODES:
        raise ValueError("Candidate selection needs a complete development evaluation")
    write_rows(root / "candidate_development_pairs.csv", pairs)
    checkpoints = {}
    configurations = {}
    for method in (*MATRIX, candidate):
        checkpoints[method], configurations[method] = {}, {}
        for seed in SEEDS:
            run = source_run(root, method, seed)
            checkpoint = checked_checkpoint(run, seed)
            digest = hashlib.sha256(checkpoint.read_bytes()).hexdigest()
            rows = [row for row in development if row["group"] == method and int(row["train_seed"]) == seed]
            if len(rows) != len(SIZES) * EPISODES or {row["checkpoint_sha256"] for row in rows} != {digest}:
                raise ValueError(f"Development results do not match frozen checkpoint: {run}")
            checkpoints[method][seed] = digest
            configurations[method][seed] = hashlib.sha256((run / "config.json").read_bytes()).hexdigest()
    write_json(root / "frozen.json", {
        "candidate": candidate, "selection": decision,
        "development_acceptance": acceptance(pairs, masked=candidate == "curriculum_masked"),
        "map_manifest_sha256": hashlib.sha256((root / "maps.json").read_bytes()).hexdigest(),
        "development_rows_sha256": hashlib.sha256((root / "development_episodes.csv").read_bytes()).hexdigest(),
        "checkpoints": checkpoints, "configurations": configurations,
    })


def candidate_config(root):
    group = read_json(root / "decision.json")["selected"]
    if group != "curriculum_one_hot":
        raise ValueError(f"No training implementation is available for {group}")
    config = read_json(PROJECT_ROOT / "configs/ppo_recurrent_curriculum.json")
    training_seeds = read_json(PROJECT_ROOT / "configs/eval_seeds_curriculum.json")
    maps = read_json(root / "maps.json")
    training_seeds["final_test"] = [item["seed"] for item in maps["development"]["6"]]
    write_json(root / "candidate_training_seeds.json", training_seeds)
    config.update(purpose=group, observation_encoding="one_hot", eval_seeds_file="candidate_training_seeds.json")
    write_json(root / "candidate_config.json", config)
    return group, root / "candidate_config.json"


def train_candidate(root):
    for seed in SEEDS:
        checked_checkpoint(source_run(root, "baseline_curriculum", seed), seed)
    group, config = candidate_config(root)
    manifest_path = root / "candidate_jobs.json"
    jobs = []
    processes = []
    for seed in SEEDS:
        output = source_run(root, group, seed)
        if (output / "summary.json").exists():
            checked_checkpoint(output, seed)
            jobs.append({"seed": seed, "status": "completed", "output": str(output)})
            continue
        if output.exists():
            status = read_json(output / "status.json").get("status")
            if status not in {"failed", "interrupted"}:
                raise ValueError(f"Inspect the existing candidate process before retrying: {output}")
            output.rename(output.with_name(f"{output.name}_attempt_{time_ns()}"))
        log_path = root / f"{output.name}_{time_ns()}.log"
        command = [sys.executable, "train.py", "--config", str(config), "--seed", str(seed),
                   "--output-dir", str(output)]
        with log_path.open("x") as log:
            process = subprocess.Popen(command, cwd=PROJECT_ROOT, stdout=log, stderr=subprocess.STDOUT)
        job = {"seed": seed, "status": "running", "pid": process.pid, "output": str(output), "log": str(log_path)}
        jobs.append(job)
        processes.append((job, process))
        write_json(manifest_path, jobs)
    errors = []
    for job, process in processes:
        code = process.wait()
        job.update(status="failed" if code else "completed", exit_code=code)
        write_json(manifest_path, jobs)
        if code:
            errors.append(job["log"])
        else:
            checked_checkpoint(Path(job["output"]), job["seed"])
    if errors:
        raise RuntimeError("Candidate training failed, inspect " + ", ".join(errors))
    write_json(manifest_path, jobs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=(
        "maps", "diagnose", "mask-actions", "historical", "train-candidate", "development", "freeze", "holdout",
    ))
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(1)
    create_maps(root)
    if args.stage == "maps":
        return
    if args.stage == "diagnose":
        diagnose(root)
        return
    if args.stage == "mask-actions":
        export_mask_actions(root)
        return
    if args.stage == "historical":
        verify_historical(root)
        return
    if args.stage == "train-candidate":
        train_candidate(root)
        return
    if args.stage == "freeze":
        freeze(root)
        return
    methods = MATRIX
    decision_path = root / "decision.json"
    if args.stage == "holdout":
        frozen = read_json(root / "frozen.json")
        if hashlib.sha256((root / "maps.json").read_bytes()).hexdigest() != frozen["map_manifest_sha256"]:
            raise ValueError("Map manifest changed after freeze")
        methods = (*methods, frozen["candidate"])
        for method in methods:
            for seed in SEEDS:
                run = source_run(root, method, seed)
                checkpoint = checked_checkpoint(run, seed)
                if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != frozen["checkpoints"][method][str(seed)]:
                    raise ValueError(f"Checkpoint changed after freeze: {checkpoint}")
                if hashlib.sha256((run / "config.json").read_bytes()).hexdigest() != frozen["configurations"][method][str(seed)]:
                    raise ValueError(f"Configuration changed after freeze: {run}")
    elif decision_path.exists():
        candidate = read_json(decision_path)["selected"]
        if all((source_run(root, candidate, seed) / "summary.json").exists() for seed in SEEDS):
            methods = (*methods, candidate)
    rows = []
    for method in methods:
        for seed in SEEDS:
            rows.extend(evaluate_checkpoint(root, method, seed, args.stage))
    write_rows(root / f"{args.stage}_episodes.csv", rows)
    if args.stage == "development":
        from src.reporting.next_experiments import interactions, summarize_cells

        cells = summarize_cells(rows, methods)
        write_rows(root / "development_per_seed.csv", cells)
        write_rows(root / "development_architecture_curriculum_interaction.csv", interactions(cells))
    print(f"{args.stage}: {len(rows)} verified episodes", flush=True)


if __name__ == "__main__":
    main()
