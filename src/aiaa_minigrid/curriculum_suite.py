"""Run a time-bounded staged-training extension and fresh six-method benchmark."""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

from aiaa_minigrid.control import RunControl, parse_deadline, run_supervised, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=["validation", "formal"], required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--reference-suite", type=Path, required=True)
    parser.add_argument("--followup-suite", type=Path, required=True)
    parser.add_argument("--heartbeat", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path, required=True)
    parser.add_argument("--deadline", type=parse_deadline, required=True)
    args = parser.parse_args()
    if args.phase == "formal" and args.deadline - time.time() < 80 * 60:
        parser.error("The complete stage requires at least 80 minutes before the deadline")
    root = Path(__file__).resolve().parents[2]
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / "logs").mkdir()
    control = RunControl(output, args.heartbeat.resolve(), args.stop_file.resolve(), deadline=args.deadline)
    deadline_iso = datetime.fromtimestamp(args.deadline, timezone.utc).isoformat()
    shared = ["--heartbeat", str(control.heartbeat), "--stop-file", str(control.stop_file), "--deadline", deadline_iso]
    manifest = {"status": "running", "phase": args.phase, "deadline": deadline_iso,
                "parallel_training_workers": 3 if args.phase == "formal" else 1, "jobs": []}
    manifest_path = output / "manifest.json"
    config_path = root / "configs" / "ppo_recurrent_curriculum.json"
    if args.phase == "validation":
        config = json.loads(config_path.read_text())
        config.update(training_warmup_steps=2048, eval_seeds_file=str(root / "configs" / "eval_seeds.json"))
        config_path = output / "validation_config.json"
        write_json(config_path, config)
    seeds = range(3) if args.phase == "formal" else [0]
    for seed in seeds:
        name = f"recurrent_curriculum_seed{seed}_1000000" if args.phase == "formal" else "curriculum_validation"
        command = [sys.executable, "-m", "aiaa_minigrid.train", "--config", str(config_path),
                   "--seed", str(seed), "--output-dir", str(output / name), *shared]
        if args.phase == "validation":
            command += ["--total-steps", "4672", "--eval-episodes", "5"]
        manifest["jobs"].append({"name": name, "command": command, "status": "running"})
    write_json(manifest_path, manifest)
    if control.stop_reason():
        manifest.update(status="interrupted", reason=control.stop_reason())
        write_json(manifest_path, manifest)
        raise SystemExit(2)
    with ThreadPoolExecutor(max_workers=manifest["parallel_training_workers"]) as executor:
        futures = {executor.submit(run_supervised, job["command"], output/"logs"/f"{job['name']}.log", control): job
                   for job in manifest["jobs"]}
        for future in as_completed(futures):
            job = futures[future]
            code = future.result()
            job.update(returncode=code, status="completed" if code == 0 else "interrupted" if code == 2 else "failed")
            write_json(manifest_path, manifest)
            if code:
                control.stop_file.touch()
    if any(job["status"] != "completed" for job in manifest["jobs"]):
        manifest["status"] = "interrupted" if control.stop_reason() else "failed"
        write_json(manifest_path, manifest)
        raise SystemExit(2)

    def serial_job(name, command):
        if control.stop_reason():
            manifest.update(status="interrupted", reason=control.stop_reason())
            write_json(manifest_path, manifest)
            raise SystemExit(2)
        job = {"name": name, "command": command, "status": "running"}
        manifest["jobs"].append(job)
        write_json(manifest_path, manifest)
        code = run_supervised(command, output/"logs"/f"{name}.log", control)
        job.update(returncode=code, status="completed" if code == 0 else "interrupted" if code == 2 else "failed")
        if code:
            manifest["status"] = job["status"]
        write_json(manifest_path, manifest)
        if code:
            raise SystemExit(code)

    if args.phase == "formal":
        for method in ("baseline", "recurrent", "frame_stack", "capacity_control", "recurrent_mixed"):
            source_root = args.reference_suite if method in {"baseline", "recurrent", "frame_stack"} else args.followup_suite
            for seed in range(3):
                name = f"reference_{method}_seed{seed}"
                serial_job(name, [sys.executable, "-m", "aiaa_minigrid.evaluate", "--run-dir",
                                  str(source_root.resolve()/f"{method}_seed{seed}_1000000"), "--output-dir", str(output/name),
                                  "--seeds-file", str(root/"configs"/"eval_seeds_curriculum.json"), *shared])
        serial_job("aggregate", [sys.executable, "-m", "aiaa_minigrid.curriculum_analysis",
                                 "--suite-dir", str(output), "--reference-suite", str(args.reference_suite.resolve()),
                                 "--followup-suite", str(args.followup_suite.resolve())])
    manifest["status"] = "completed"
    write_json(manifest_path, manifest)


if __name__ == "__main__":
    main()
