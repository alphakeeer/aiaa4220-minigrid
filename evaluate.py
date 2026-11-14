"""Evaluate a saved policy with normal memory or a memory-reset diagnostic."""

import argparse
from pathlib import Path

from src.evaluate_run import run
from src.experiments.control import parse_deadline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--memory-mode", choices=["normal", "reset_each_step"], default="normal")
    parser.add_argument("--seeds-file", type=Path)
    parser.add_argument("--heartbeat", type=Path)
    parser.add_argument("--stop-file", type=Path)
    parser.add_argument("--deadline", type=parse_deadline)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
