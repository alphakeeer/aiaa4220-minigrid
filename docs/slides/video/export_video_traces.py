"""Replay the episodes shown in the intro video and save their step traces.

Run from the repository root with the project environment:

    python docs/slides/video/export_video_traces.py

Every clip is chosen by a fixed rule from saved evaluation CSVs (never by eye),
replayed from its frozen checkpoint, and checked against the original outcome.
Output: artifacts/videos/traces/*.json plus manifest.json.
"""

import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from src.checkpoints import load_checkpoint  # noqa: E402
from src.evaluation import evaluate  # noqa: E402
from src.experiments.high_score import action_seed  # noqa: E402
from src.local_planner import VisibleGoalPlanner  # noqa: E402


class RecordingPlanner(VisibleGoalPlanner):
    """The project's planner, also logging whether each action came from a planned route."""

    def __init__(self):
        super().__init__()
        self.log = []

    def __call__(self, observation, proposed, episode_start):
        before = 0 if episode_start else self.planned_steps
        action = super().__call__(observation, proposed, episode_start)
        self.log.append(self.planned_steps > before)
        return action

RUNS = ROOT / "runs"
OUT = ROOT / "artifacts" / "videos" / "traces"


def rows(path):
    with open(path, newline="") as handle:
        return list(csv.DictReader(handle))


def final_rows(run, size, memory_mode="normal", split="final_test"):
    return [r for r in rows(run / "evaluation.csv")
            if r["eval_split"] == split and r["env_id"].endswith(f"{size}x{size}-v0")
            and r.get("memory_mode", "normal") == memory_mode]


def replay(name, checkpoint, size, map_seed, expected, *, rule, deterministic=True,
           memory_mode="normal", action_seeds=None, planner=None):
    model = load_checkpoint(checkpoint, device="cpu")
    trace = {"steps": []}
    row = evaluate(model, f"MiniGrid-DoorKey-{size}x{size}-v0", [map_seed], deterministic,
                   memory_mode=memory_mode, traces={map_seed: trace}, action_seeds=action_seeds,
                   action_override=planner)[0]
    if planner is not None:
        trace["planned"] = planner.log
    for key in ("success", "steps"):
        if expected is not None and int(row[key]) != int(expected[key]):
            raise AssertionError(f"{name}: replayed {key}={row[key]} but CSV says {expected[key]}")
    trace.update({
        "clip": name, "selection_rule": rule, "size": size, "episode_seed": map_seed,
        "checkpoint": str(checkpoint.relative_to(ROOT)),
        "checkpoint_sha256": hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        "deterministic": deterministic, "memory_mode": memory_mode,
        "action_seed": action_seeds[map_seed] if action_seeds else None,
    })
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(trace))
    note = "matches CSV" if expected is not None else "no saved test row for this map"
    print(f"{name}: success={row['success']} steps={row['steps']} ({note})")
    return {k: trace[k] for k in ("clip", "selection_rule", "size", "episode_seed", "checkpoint",
                                  "checkpoint_sha256", "deterministic", "memory_mode", "action_seed")} | {
        "success": int(row["success"]), "steps": int(row["steps"])}


def main():
    manifest = []
    memory = RUNS / "memory_formal_20261110"

    # 1. Task intro: first 6x6 final-test map, baseline seed 0 (a success).
    run = memory / "baseline_seed0_1000000"
    first = final_rows(run, 6)[0]
    manifest.append(replay("task_baseline_6x6", run / "final_model.zip", 6, int(first["episode_seed"]), first,
                           rule="first 6x6 final-test map, baseline seed 0"))

    # 2. Baseline transfer: first 8x8 final-test map where baseline seed 1 fails.
    run = memory / "baseline_seed1_1000000"
    fail = next(r for r in final_rows(run, 8) if r["success"] == "0")
    manifest.append(replay("baseline_8x8_fail", run / "final_model.zip", 8, int(fail["episode_seed"]), fail,
                           rule="first 8x8 final-test failure of baseline seed 1"))

    # 3. Memory wipe: first 8x8 map solved by LSTM seed 0 normally but failed with memory reset each step.
    run = memory / "recurrent_seed0_1000000"
    normal = {r["episode_seed"]: r for r in final_rows(run, 8)}
    reset = final_rows(memory / "memory_reset_seed0", 8, "reset_each_step", "diagnostic")
    pick = next(r for r in reset if r["success"] == "0" and normal[r["episode_seed"]]["success"] == "1")
    seed = int(pick["episode_seed"])
    rule = "first 8x8 final-test map: LSTM seed 0 succeeds normally, fails with memory reset each step"
    manifest.append(replay("lstm_8x8_normal", run / "final_model.zip", 8, seed, normal[pick["episode_seed"]], rule=rule))
    manifest.append(replay("lstm_8x8_wiped", run / "final_model.zip", 8, seed, pick, rule=rule,
                           memory_mode="reset_each_step"))

    # 4. Loop vs sampling: first final 8x8 map where the one-hot curriculum LSTM (seed 1) opens the
    #    door, then stalls to timeout greedily, while sampling repeat 0 succeeds.
    high = RUNS / "high_score_20261119"
    greedy = {r["episode_seed"]: r for r in rows(high / "final" / "8x8_1_greedy.csv")}
    sample = [r for r in rows(high / "final" / "8x8_1_sample.csv") if r["repeat"] == "0"]
    pick = next(r for r in sample if r["success"] == "1" and greedy[r["episode_seed"]]["success"] == "0"
                and greedy[r["episode_seed"]]["first_door_step"] and greedy[r["episode_seed"]]["stagnant_timeout"] == "1")
    seed = int(pick["episode_seed"])
    checkpoint = RUNS / "next_experiments_20261119" / "curriculum_one_hot_seed1_1000000" / "final_model.zip"
    rule = ("first final 8x8 map: one-hot curriculum LSTM seed 1 opens the door then stalls greedily; "
            "sampling repeat 0 succeeds")
    manifest.append(replay("loop_greedy", checkpoint, 8, seed, greedy[pick["episode_seed"]], rule=rule))
    manifest.append(replay("loop_sample", checkpoint, 8, seed, pick, rule=rule, deterministic=False,
                           action_seeds={seed: action_seed(1, seed, 0)}))

    # 5. Planner: same map and action seed as loop_sample, with the project's local planner.
    plan_rows = {(r["repeat"], r["episode_seed"]): r for r in rows(high / "final" / "8x8_1_sample_plan.csv")}
    manifest.append(replay("loop_sample_plan", checkpoint, 8, seed, plan_rows[("0", str(seed))],
                           rule=rule + "; sampling + local planner, repeat 0", deterministic=False,
                           action_seeds={seed: action_seed(1, seed, 0)}, planner=RecordingPlanner()))

    # 6. Curriculum "levels": staged-curriculum LSTM seed 0 (final model) on 6x6, 7x7, 8x8.
    run = RUNS / "curriculum_formal_20261110" / "recurrent_curriculum_seed0_1000000"
    for size in (6, 8):
        first = next(r for r in final_rows(run, size) if r["success"] == "1")
        manifest.append(replay(f"curriculum_{size}x{size}", run / "final_model.zip", size,
                               int(first["episode_seed"]), first,
                               rule=f"first {size}x{size} final-test success of curriculum LSTM seed 0"))
    import gymnasium
    if "MiniGrid-DoorKey-7x7-v0" not in gymnasium.registry:  # 7x7 is only used inside the curriculum
        gymnasium.register("MiniGrid-DoorKey-7x7-v0", entry_point="minigrid.envs:DoorKeyEnv", kwargs={"size": 7})
    model = load_checkpoint(run / "final_model.zip", device="cpu")
    seven = next(s for s in range(6_000_000, 6_000_100)
                 if evaluate(model, "MiniGrid-DoorKey-7x7-v0", [s], True)[0]["success"])
    manifest.append(replay("curriculum_7x7", run / "final_model.zip", 7, seven, None,
                           rule="first 7x7 map from seed 6000000 solved by curriculum LSTM seed 0 "
                                "(illustration; 7x7 has no saved test list)"))

    # 7. One-hot: the saved same-map trace from the architecture x curriculum study.
    src = RUNS / "next_experiments_20261119" / "trace_2_curriculum_one_hot.json"
    trace = json.loads(src.read_text())
    trace.update({"clip": "onehot_8x8", "selection_rule": "historical trace saved by next_experiments",
                  "size": 8, "source": str(src.relative_to(ROOT))})
    (OUT / "onehot_8x8.json").write_text(json.dumps(trace))
    manifest.append({"clip": "onehot_8x8", "source": trace["source"], "episode_seed": trace["episode_seed"],
                     "success": trace["outcome"]["success"], "steps": trace["outcome"]["steps"]})

    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
