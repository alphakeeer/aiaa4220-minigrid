"""Train and evaluate MiniGrid CNN/PPO or CNN/LSTM/PPO from a configuration."""

import argparse
from pathlib import Path

from src.config import PROJECT_ROOT, load_config
from src.experiments.control import parse_deadline
from src.training import run_training


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--config",
        type=Path,
        default=PROJECT_ROOT / "configs/ppo_baseline_smoke.json",
    )
    parser.add_argument("--seed", type=int)
    parser.add_argument("--total-steps", type=int)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--eval-episodes", type=int, help="Validation-only evaluation count")
    parser.add_argument("--heartbeat", type=Path)
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--deadline", type=parse_deadline)
    args = parser.parse_args()

    config, seeds = load_config(args)
    run_training(config, seeds, output_dir=args.output_dir,
                 heartbeat=args.heartbeat, stop_file=args.stop_file, deadline=args.deadline)


if __name__ == "__main__":
    main()
