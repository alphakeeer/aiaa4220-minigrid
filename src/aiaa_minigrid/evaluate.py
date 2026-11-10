"""Evaluate a saved final policy, including a controlled memory-reset diagnostic."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import torch

from aiaa_minigrid.budgeted_ppo import BudgetedRecurrentPPO, model_class_for
from aiaa_minigrid.control import RunControl, TrainingInterrupted, parse_deadline, write_json
from aiaa_minigrid.train import append_csv, evaluate, summarize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--memory-mode", choices=["normal", "reset_each_step"], default="normal")
    parser.add_argument("--heartbeat", type=Path)
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--deadline", type=parse_deadline)
    parser.add_argument("--seeds-file", type=Path)
    args = parser.parse_args()
    config = json.loads((args.run_dir / "config.json").read_text())
    source_summary = json.loads((args.run_dir / "summary.json").read_text())
    status_path = args.run_dir / "status.json"
    source_status = json.loads(status_path.read_text()) if status_path.exists() else source_summary
    # Historical baseline summaries predate the explicit status field.
    completed = source_status.get("status", "completed") == "completed"
    completed = completed and source_summary.get("checkpoint_reload_verified", False)
    if not completed:
        parser.error("Evaluation requires a completed source run")
    method = config.get("method", "baseline")
    model_class = model_class_for(method)
    if args.memory_mode == "reset_each_step" and model_class is not BudgetedRecurrentPPO:
        parser.error("Memory reset requires a recurrent model")
    seed_file = args.seeds_file or args.run_dir / "eval_seeds.json"
    seeds = json.loads(seed_file.read_text())["final_test"]
    if not seeds or len(set(seeds)) != len(seeds) or any(type(seed) is not int or seed < 0 for seed in seeds):
        parser.error("Evaluation seeds must be distinct nonnegative integers")
    torch.set_num_threads(config["torch_threads"])
    model = model_class.load(args.run_dir / "final_model.zip", device="cpu")
    model.experiment_method = method
    args.output_dir.mkdir(parents=True, exist_ok=False)
    control = RunControl(args.output_dir, args.heartbeat, args.stop_file, deadline=args.deadline)
    write_json(args.output_dir / "eval_seeds.json", {"final_test": seeds})
    write_json(args.output_dir / "provenance.json", {
        "source_run": str(args.run_dir.resolve()),
        "checkpoint_sha256": hashlib.sha256((args.run_dir / "final_model.zip").read_bytes()).hexdigest(),
        "evaluation_seeds_sha256": hashlib.sha256(json.dumps(seeds).encode()).hexdigest(),
        "git_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "evaluation_source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    })
    write_json(args.output_dir / "status.json", {"status": "running"})
    summaries = {}
    try:
        for env_id in config["eval_env_ids"]:
            rows = evaluate(model, env_id, seeds, True, args.memory_mode, control)
            append_csv(args.output_dir / "evaluation.csv", [{
                "method": method,
                "memory_mode": args.memory_mode,
                "train_seed": config["seed"],
                "checkpoint_step": model.num_timesteps,
                "policy_update_step": model.policy_update_step,
                "eval_split": "diagnostic" if args.memory_mode != "normal" else "confirmatory" if args.seeds_file else "final_test",
                **row,
            } for row in rows])
            summaries[env_id] = summarize(rows)
        write_json(args.output_dir / "summary.json", {
            "status": "completed", "source_run": str(args.run_dir.resolve()),
            "method": method, "train_seed": config["seed"],
            "memory_mode": args.memory_mode, "evaluation": summaries,
        })
        write_json(args.output_dir / "status.json", {"status": "completed"})
    except TrainingInterrupted as error:
        write_json(args.output_dir / "status.json", {"status": "interrupted", "reason": str(error)})
        raise SystemExit(2) from error
    except Exception as error:
        write_json(args.output_dir / "status.json", {"status": "failed", "reason": repr(error)})
        raise


if __name__ == "__main__":
    main()
