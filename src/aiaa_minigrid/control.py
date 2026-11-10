"""Cooperative experiment stopping at completed policy updates."""

import json
import os
import signal
import subprocess
import time
from datetime import datetime
from pathlib import Path


class TrainingInterrupted(Exception):
    """The experiment was stopped and must not count as a completed run."""


def parse_deadline(value):
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("Deadline must include a timezone")
    return parsed.timestamp()


def write_json(path, data):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


class RunControl:
    def __init__(self, output, heartbeat=None, stop_file=None, timeout=600, deadline=None):
        self.output = Path(output)
        self.heartbeat = Path(heartbeat) if heartbeat else None
        self.stop_file = Path(stop_file) if stop_file else None
        self.timeout = timeout
        self.deadline = deadline

    def stop_reason(self):
        if self.deadline is not None and time.time() >= self.deadline - 120:
            return "deadline"
        if self.stop_file and self.stop_file.exists():
            return "stop_file"
        if self.heartbeat:
            if not self.heartbeat.exists():
                return "missing_heartbeat"
            if time.time() - self.heartbeat.stat().st_mtime > self.timeout:
                return "expired_heartbeat"
        return None

    def after_update(self, model):
        reason = self.stop_reason()
        write_json(self.output / "status.json", {
            "status": "stopping" if reason else "running",
            "method": model.experiment_method,
            "actual_steps": model.num_timesteps,
            "policy_update_step": model.policy_update_step,
            "updated_at": time.time(),
            "reason": reason,
        })
        if reason:
            raise TrainingInterrupted(reason)


def run_supervised(command, log_path, control, poll_seconds=10):
    """Cooperate at update boundaries, with a process-group deadline backstop."""
    with Path(log_path).open("w") as log:
        with subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT,
                              start_new_session=True) as process:
            while True:
                timeout = poll_seconds
                if control.deadline is not None:
                    timeout = min(timeout, max(.01, control.deadline - 5 - time.time()))
                try:
                    return process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    if control.stop_reason() and control.stop_file:
                        control.stop_file.touch()
                    if control.deadline is not None and time.time() >= control.deadline - 5:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            return process.wait()
                        process.wait()
                        return 2
