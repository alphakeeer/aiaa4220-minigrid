"""Cooperative experiment stopping at completed policy updates."""

import json
import time
from pathlib import Path


class TrainingInterrupted(Exception):
    """The experiment was stopped and must not count as a completed run."""


def write_json(path, data):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    temporary.replace(path)


class RunControl:
    def __init__(self, output, heartbeat=None, stop_file=None, timeout=600):
        self.output = Path(output)
        self.heartbeat = Path(heartbeat) if heartbeat else None
        self.stop_file = Path(stop_file) if stop_file else None
        self.timeout = timeout

    def stop_reason(self):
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
