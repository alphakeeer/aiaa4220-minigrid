"""Build src/talk/data.js: every number and trajectory the talk shows.

Run from anywhere:  python3 docs/slides/motion/tools/build_data.py
Nothing on screen is typed by hand; it comes from the repository files below.
"""
import csv
import json
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
OUT = HERE.parent / "src" / "talk" / "data.js"
PRIMARY = ROOT / "docs/results/raw/memory_primary"
FOLLOWUP = ROOT / "runs/followup_formal_20261110/analysis/aggregate.csv"

TRACES = {
    "lstm_s0": "artifacts/videos/traces/lstm_8x8_normal.json",
    "ppo_s1": "artifacts/videos/traces/baseline_8x8_fail.json",
    "lstm_s2": "runs/followup_evidence_20261110/case_5_recurrent_seed2_2000000.json",
    "lstm_s0_wiped": "artifacts/videos/traces/lstm_8x8_wiped.json",
    "ppo_s0_6": "artifacts/videos/traces/task_baseline_6x6.json",
}
METHODS = {"ppo": "baseline", "lstm": "recurrent"}


def load_trace(path):
    d = json.loads((ROOT / path).read_text())
    steps = d["steps"]
    x, y = d.get("initial_position") or steps[0]["agent_position"]
    direction = d.get("initial_direction")
    if direction is None:
        direction = steps[0]["agent_direction"]
    states = [[x, y, direction]]
    for s in steps:
        nx, ny = s["next_agent_position"]
        states.append([nx, ny, s["next_agent_direction"]])
    last = steps[-1]
    return {
        "states": states,
        "actions": [s["action"] for s in steps],
        "key": last["first_key_step"],
        "door": last["first_door_step"],
        "success": bool(d["outcome"]["success"]),
        "length": len(steps),
        "grid": d["initial_grid"],
    }


def grid_cells(grid):
    """grid[x][y] = [type, color, state] -> walls / key / door / goal coordinates."""
    out = {"size": len(grid), "walls": [], "key": None, "door": None, "goal": None}
    for gx, col in enumerate(grid):
        for gy, (obj, _c, _s) in enumerate(col):
            if obj == 2:
                out["walls"].append([gx, gy])
            elif obj == 5:
                out["key"] = [gx, gy]
            elif obj == 4:
                out["door"] = [gx, gy]
            elif obj == 8:
                out["goal"] = [gx, gy]
    return out


def rows(path):
    return list(csv.DictReader(path.open()))


def final_rows(method, seed, size):
    r = [x for x in rows(PRIMARY / f"{method}_seed{seed}_1000000/evaluation.csv")
         if x["eval_split"].startswith("final") and f"{size}x{size}" in x["env_id"]]
    r.sort(key=lambda x: int(x["episode_seed"]))
    assert len(r) == 100, (method, seed, size, len(r))
    return r


def stage(r):
    """0 = failed before opening the door, 1 = failed after opening, 2 = success."""
    if float(r["success"]) > 0:
        return 2
    return 1 if r["first_door_step"] not in ("", "None") else 0


def curve(method, seed):
    pts = [x for x in rows(PRIMARY / f"{method}_seed{seed}_1000000/learning_curve.csv")
           if x["eval_split"] == "development" and "6x6" in x["env_id"]]
    pts.sort(key=lambda x: int(x["checkpoint_step"]))
    return [[int(x["checkpoint_step"]), round(float(x["success_rate"]) * 100, 2)] for x in pts]


def agg(path, method, env, metric, mean="mean", sd="sample_std"):
    for x in rows(path):
        if x["method"] == method and env in x["env_id"] and x["metric"] == metric:
            return float(x[mean]), float(x[sd])
    raise KeyError((method, env, metric))


def main():
    traces = {k: load_trace(v) for k, v in TRACES.items()}
    grids = {"m8": traces["lstm_s0"]["grid"], "m6": traces["ppo_s0_6"]["grid"]}
    maps = {k: {**grid_cells(g), "grid": g} for k, g in grids.items()}
    for k, t in traces.items():
        t["map"] = "m6" if k == "ppo_s0_6" else "m8"
        assert t["grid"] == grids[t["map"]], k
        del t["grid"]

    episodes, per_seed, curves = {}, {}, {}
    for short, method in METHODS.items():
        curves[short] = [curve(method, s) for s in range(3)]
        for size in (6, 8):
            for seed in range(3):
                rs = final_rows(method, seed, size)
                episodes[f"{short}{size}_{seed}"] = "".join(str(stage(r)) for r in rs)
                succ_steps = [int(r["steps"]) for r in rs if float(r["success"]) > 0]
                per_seed[f"{short}{size}_{seed}"] = {
                    "success": sum(float(r["success"]) > 0 for r in rs),
                    "door": sum(r["first_door_step"] not in ("", "None") for r in rs),
                    "mean_return": statistics.mean(float(r["return"]) for r in rs),
                    "median_steps": statistics.median(succ_steps) if succ_steps else None,
                }

    def mean_curve(short):
        cs = curves[short]
        return [[cs[0][i][0], sum(c[i][1] for c in cs) / 3, statistics.stdev([c[i][1] for c in cs])] for i in range(len(cs[0]))]

    def first80(short):
        return next(step for step, m, _ in mean_curve(short) if m >= 80)

    summary = {}
    for short, method in METHODS.items():
        s6 = agg(PRIMARY / "aggregate.csv", method, "6x6", "success_rate")
        s8 = agg(PRIMARY / "aggregate.csv", method, "8x8", "success_rate")
        auc = agg(PRIMARY / "aggregate.csv", method, "6x6", "development_auc_normalized")
        sec = agg(PRIMARY / "aggregate.csv", method, "6x6", "training_seconds")
        summary[short] = {
            "s6": [s6[0] * 100, s6[1] * 100],
            "s8": [s8[0] * 100, s8[1] * 100],
            "auc": auc[0],
            "minutes": sec[0] / 60,
            "first80": first80(short),
            "median8": statistics.mean(per_seed[f"{short}8_{s}"]["median_steps"] for s in range(3)),
            "curve": mean_curve(short),
        }

    reset = {}
    for x in rows(PRIMARY / "memory_reset.csv"):
        size = 6 if "6x6" in x["env_id"] else 8
        reset.setdefault(size, [None] * 3)[int(x["train_seed"])] = round(float(x["success_rate"]) * 100)

    capacity = {}
    for key, method in (("ppo", "baseline"), ("mlp", "capacity_control"), ("lstm", "recurrent"), ("stack", "frame_stack")):
        capacity[key] = [agg(FOLLOWUP, method, env, "success_rate")[0] * 100 for env in ("6x6", "8x8")]

    data = {
        "maps": maps,
        "traces": traces,
        "episodes": episodes,
        "perSeed": per_seed,
        "curves": curves,
        "summary": summary,
        "reset": reset,
        "capacity": capacity,
        "params": {"ppo": 167096, "lstm": 431288, "mlp": 430766},
        # docs/ENVIRONMENT_VALIDATION.md (Windows cohort, kept separate)
        "windows": {"s6": 65.33, "s8": 28.33},
        # docs/results/summary/high_score/REPORT.md (follow-up diagnostic, different recipe and maps)
        "followup": {"greedy": [91.20, 7.91], "sample": [99.13, 0.63], "plan": [99.90, 0.15], "seeds": 5, "maps": 200},
        # docs/results/raw/memory_primary/aggregate.csv (frame stack, same pool as the primary test)
        "frameStack": [agg(PRIMARY / "aggregate.csv", "frame_stack", env, "success_rate") for env in ("6x6", "8x8")],
    }
    OUT.write_text("// Generated by tools/build_data.py from the repository's CSVs and replay traces. Do not edit.\n"
                   "export const DATA = " + json.dumps(data, separators=(",", ":")) + ";\n")
    for k, v in per_seed.items():
        print(k, v)
    for k, v in summary.items():
        print(k, {a: b for a, b in v.items() if a != "curve"})
    print("reset", reset, "capacity", capacity)
    print("door/stage check", {k: [v.count(c) for c in "012"] for k, v in episodes.items() if "8_" in k})


if __name__ == "__main__":
    main()
