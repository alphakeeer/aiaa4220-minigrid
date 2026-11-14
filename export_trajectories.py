"""Replay and export verified success/failure trajectories from a memory suite."""

import argparse
from pathlib import Path

from src.experiments.control import parse_deadline
from src.reporting.trajectories import run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-suite", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--deadline", type=parse_deadline, required=True)
    run(parser.parse_args())


if __name__ == "__main__":
    main()
