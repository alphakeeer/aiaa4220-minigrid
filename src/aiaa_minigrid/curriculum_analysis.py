"""Verify staged-training artifacts and the independent 6000000-series benchmark."""

import argparse
import csv
import hashlib
import json
import subprocess
import statistics
from pathlib import Path

import torch

from aiaa_minigrid.aggregate import read_csv, validate_run
from aiaa_minigrid.control import write_json
from aiaa_minigrid.followup_analysis import ENVS, LABELS, METHODS, export_charts, outcome_stage, write_csv
from aiaa_minigrid.train import summarize
from aiaa_minigrid.budgeted_ppo import BudgetedRecurrentPPO


def first_large_episode(source):
    with (source/"train.monitor.csv").open() as handle:
        next(handle)
        rows = csv.DictReader(handle)
        transitions = 0
        for row in rows:
            if int(row["grid_size"]) == 7:
                return transitions
            transitions += int(row["l"])
    raise AssertionError("No completed 7x7 training episode")


def warmup_checkpoint_match(source, original):
    staged = BudgetedRecurrentPPO.load(source/"checkpoints"/"ppo_500000.zip", device="cpu")
    reference = BudgetedRecurrentPPO.load(original/"checkpoints"/"ppo_500000.zip", device="cpu")
    left = staged.policy.state_dict()
    right = reference.policy.state_dict()
    return all(torch.equal(value,right[name]) for name,value in left.items())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite-dir", type=Path, required=True)
    parser.add_argument("--reference-suite", type=Path, required=True)
    parser.add_argument("--followup-suite", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(1)
    methods = (*METHODS, "recurrent_curriculum")
    labels = (*LABELS, "LSTM staged 6 to 6/7")
    rows, metrics, sources, provenance = [], [], [], []
    for method in methods:
        for seed in range(3):
            if method == "recurrent_curriculum":
                source = args.suite_dir/f"{method}_seed{seed}_1000000"
                validate_run(source)
                evaluation = source
            else:
                source_root = args.reference_suite if method in {"baseline", "recurrent", "frame_stack"} else args.followup_suite
                source = source_root/f"{method}_seed{seed}_1000000"
                evaluation = args.suite_dir/f"reference_{method}_seed{seed}"
            summary = json.loads((source/"summary.json").read_text())
            assert json.loads((evaluation/"status.json").read_text())["status"] == "completed"
            expected_seeds = list(range(6000000,6000100))
            assert json.loads((evaluation/"eval_seeds.json").read_text())["final_test"] == expected_seeds
            first_large = None
            warmup_match = None
            if method == "recurrent_curriculum":
                assert summary["training_steps_by_grid_size"]["6"] >= 500000
                assert summary["training_steps_by_grid_size"]["7"] > 0
                assert sum(summary["training_steps_by_grid_size"].values()) == 1000000
                first_large = first_large_episode(source)
                assert first_large >= 500000
                warmup_match = warmup_checkpoint_match(source, args.reference_suite/f"recurrent_seed{seed}_1000000")
                metadata = json.loads((source/"metadata.json").read_text())
                provenance.append((metadata["git_commit"],metadata["source_sha256"],metadata["installed_packages"]))
            else:
                proof = json.loads((evaluation/"provenance.json").read_text())
                assert proof["checkpoint_sha256"] == hashlib.sha256((source/"final_model.zip").read_bytes()).hexdigest()
            raw = read_csv(evaluation/"evaluation.csv")
            for env_id in ENVS:
                group = [row for row in raw if row["env_id"]==env_id and row["eval_split"] in {"final_test","confirmatory"}]
                assert [int(row["episode_seed"]) for row in group] == expected_seeds
                assert all(row["memory_mode"]=="normal" and int(row["train_seed"])==seed for row in group)
                policy_method = "recurrent_mixed" if method=="recurrent_curriculum" else method
                assert all(row["method"]==policy_method for row in group)
                numeric = [{**row,"success":int(row["success"]),"steps":int(row["steps"]),"return":float(row["return"])} for row in group]
                computed = summarize(numeric)
                saved = summary["final_evaluation"][env_id] if method=="recurrent_curriculum" else json.loads((evaluation/"summary.json").read_text())["evaluation"][env_id]
                assert computed == saved
                metrics.append({"method":method,"train_seed":seed,"env_id":env_id,**computed,
                                "parameter_count":summary["parameter_count"],"training_seconds":summary["training_seconds"],
                                "parallel_training_workers":3 if method=="recurrent_curriculum" else 1,
                                "development_auc_normalized":summary["development_auc_normalized"],
                                "steps_to_first_80_percent":summary["steps_to_first_80_percent"],
                                "first_7x7_episode_start":first_large})
                metrics[-1]["warmup_checkpoint_matches_reference"] = warmup_match
                rows.extend({**row,"policy_method":row["method"],"method":method,"failure_stage":outcome_stage(row)} for row in group)
            sources.append({"method":method,"train_seed":seed,"run_dir":str(source.resolve())})
    assert len(rows)==3600 and all(item==provenance[0] for item in provenance)
    aggregates, differences = [], []
    for method in methods:
        for env_id in ENVS:
            group=[row for row in metrics if row["method"]==method and row["env_id"]==env_id]
            for metric in ("success_rate","mean_return","development_auc_normalized"):
                values=[row[metric] for row in group]
                aggregates.append({"method":method,"env_id":env_id,"metric":metric,
                                   "mean":statistics.mean(values),"sample_std":statistics.stdev(values),"n_seeds":3})
            if method != "baseline":
                for row in group:
                    base=next(item for item in metrics if item["method"]=="baseline" and item["env_id"]==env_id and item["train_seed"]==row["train_seed"])
                    differences.append({"method":method,"train_seed":row["train_seed"],"env_id":env_id,
                                        "success_difference":row["success_rate"]-base["success_rate"]})
    output=args.suite_dir/"analysis"
    output.mkdir(exist_ok=True)
    write_csv(output/"fresh_episodes.csv",rows)
    write_csv(output/"per_seed.csv",metrics)
    write_csv(output/"aggregate.csv",aggregates)
    write_csv(output/"paired_differences.csv",differences)
    export_charts(output,rows,metrics,sources,methods=methods,labels=labels)
    write_json(output/"results.json",{"status":"completed","test_seeds":[6000000,6000099],
               "episode_count":len(rows),"per_seed":metrics,"aggregate":aggregates,
               "paired_differences":differences,"sources":sources,
               "analysis_git_commit":subprocess.check_output(["git","-C",str(Path(__file__).resolve().parents[2]),"rev-parse","HEAD"],text=True).strip(),
               "analysis_source_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
               "timing_note":"Curriculum training used three concurrent independent CPU workers; wall time is descriptive."})


if __name__ == "__main__":
    main()
