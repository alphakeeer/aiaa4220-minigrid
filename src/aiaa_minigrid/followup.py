"""Run a frozen capacity/generalization follow-up with fresh common test seeds."""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from aiaa_minigrid.control import RunControl, parse_deadline, run_supervised, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["validation", "formal"], required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--reference-suite", type=Path, required=True)
    parser.add_argument("--heartbeat", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path, required=True)
    parser.add_argument("--deadline", type=parse_deadline, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / "logs").mkdir()
    control = RunControl(output, args.heartbeat.resolve(), args.stop_file.resolve(), deadline=args.deadline)
    deadline_iso = datetime.fromtimestamp(args.deadline, timezone.utc).isoformat()
    shared = ["--heartbeat", str(control.heartbeat), "--stop-file", str(control.stop_file), "--deadline", deadline_iso]
    manifest = {"status": "running", "phase": args.phase, "deadline": deadline_iso,
                "reference_suite": str(args.reference_suite.resolve()), "jobs": []}
    manifest_path = output / "manifest.json"
    write_json(manifest_path, manifest)

    def run_job(name, command):
        reason = control.stop_reason()
        if reason:
            manifest.update(status="interrupted", reason=reason)
            write_json(manifest_path, manifest)
            raise SystemExit(2)
        job = {"name": name, "status": "running", "command": command}
        manifest["jobs"].append(job)
        write_json(manifest_path, manifest)
        print(f"Starting {name}", flush=True)
        code = run_supervised(command, output / "logs" / f"{name}.log", control)
        job.update(returncode=code, status="completed" if code == 0 else "interrupted" if code == 2 else "failed")
        if code:
            manifest["status"] = job["status"]
        write_json(manifest_path, manifest)
        if code:
            raise SystemExit(code)

    if args.phase == "validation":
        queue = [(method, 0, budget) for method in ("recurrent_mixed", "capacity_control")
                 for budget in (4672, 51776)]
    else:
        queue = [(method, seed, 1000000) for seed in range(3)
                 for method in ("recurrent_mixed", "capacity_control")]
    for method, seed, budget in queue:
        name = f"{method}_seed{seed}_{budget}"
        config_path = root / "configs" / f"ppo_{method}.json"
        if args.phase == "validation":
            validation_config = json.loads(config_path.read_text())
            validation_config["eval_seeds_file"] = str(root / "configs" / "eval_seeds.json")
            config_path = output / f"validation_{method}.json"
            write_json(config_path, validation_config)
        command = [sys.executable, "-m", "aiaa_minigrid.train", "--config",
                   str(config_path), "--seed", str(seed),
                   "--output-dir", str(output / name), *shared]
        if args.phase == "validation":
            command += ["--total-steps", str(budget), "--eval-episodes", "5"]
        run_job(name, command)
    if args.phase == "formal":
        for method in ("baseline", "recurrent", "frame_stack"):
            for seed in range(3):
                name = f"reference_{method}_seed{seed}"
                run_job(name, [sys.executable, "-m", "aiaa_minigrid.evaluate", "--run-dir",
                               str(args.reference_suite.resolve() / f"{method}_seed{seed}_1000000"),
                               "--output-dir", str(output / name), "--seeds-file",
                               str(root / "configs" / "eval_seeds_followup.json"), *shared])
        run_job("aggregate", [sys.executable, "-m", "aiaa_minigrid.followup_analysis",
                               "--suite-dir", str(output), "--reference-suite", str(args.reference_suite.resolve())])
    manifest["status"] = "completed"
    write_json(manifest_path, manifest)


if __name__ == "__main__":
    main()
