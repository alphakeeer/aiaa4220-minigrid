"""Run the frozen validation or formal experiment queue sequentially."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from aiaa_minigrid.control import RunControl, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["validation", "formal"], required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--heartbeat", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    args.output_dir = args.output_dir.resolve()
    args.output_dir.mkdir(parents=True, exist_ok=False)
    logs = args.output_dir / "logs"
    logs.mkdir()
    control = RunControl(args.output_dir, args.heartbeat.resolve(), args.stop_file.resolve())
    shared = ["--heartbeat", str(control.heartbeat), "--stop-file", str(control.stop_file)]
    if args.phase == "validation":
        queue = [(method, 0, steps) for method in ("baseline", "recurrent", "frame_stack")
                 for steps in (4672, 51776)]
    else:
        queue = [(method, seed, 1000000) for seed in range(3)
                 for method in ("baseline", "recurrent")]
        queue += [("frame_stack", seed, 1000000) for seed in range(3)]
    manifest = {"phase": args.phase, "status": "running", "jobs": []}
    manifest_path = args.output_dir / "manifest.json"

    def run_job(name, command):
        reason = control.stop_reason()
        if reason:
            manifest.update(status="interrupted", reason=reason)
            write_json(manifest_path, manifest)
            raise SystemExit(2)
        job = {"name": name, "command": command, "status": "running"}
        manifest["jobs"].append(job)
        write_json(manifest_path, manifest)
        print(f"Starting {name}", flush=True)
        with (logs / f"{name}.log").open("w") as log:
            result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, cwd=root)
        job.update(status="completed" if result.returncode == 0 else "failed",
                   returncode=result.returncode)
        if result.returncode == 2:
            job["status"] = "interrupted"
        if result.returncode:
            manifest["status"] = "interrupted" if result.returncode == 2 else "failed"
        write_json(manifest_path, manifest)
        if result.returncode:
            raise SystemExit(result.returncode)

    for method, seed, steps in queue:
        name = f"{method}_seed{seed}_{steps}"
        command = [sys.executable, "-m", "aiaa_minigrid.train", "--config",
                   str(root / "configs" / f"ppo_{method}.json"), "--seed", str(seed),
                   "--output-dir", str(args.output_dir / name), *shared]
        if args.phase == "validation":
            command += ["--total-steps", str(steps), "--eval-episodes", "5"]
        run_job(name, command)
    if args.phase == "formal":
        for seed in range(3):
            name = f"memory_reset_seed{seed}"
            run_job(name, [sys.executable, "-m", "aiaa_minigrid.evaluate", "--run-dir",
                          str(args.output_dir / f"recurrent_seed{seed}_1000000"),
                          "--output-dir", str(args.output_dir / name),
                          "--memory-mode", "reset_each_step", *shared])
        run_job("aggregate", [sys.executable, "-m", "aiaa_minigrid.aggregate",
                              "--suite-dir", str(args.output_dir)])
    manifest["status"] = "completed"
    write_json(manifest_path, manifest)


if __name__ == "__main__":
    main()
