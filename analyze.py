"""Compare one completed baseline/LSTM training-seed pair from saved results."""

import argparse
from pathlib import Path

from src.analysis import compare_runs
from src.config import PROJECT_ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True, type=Path)
    parser.add_argument("--recurrent", required=True, type=Path)
    parser.add_argument("--output-root", type=Path, default=PROJECT_ROOT / "results")
    args = parser.parse_args()
    destination = compare_runs(args.baseline, args.recurrent, args.output_root)
    print(f"Validated data, tables and figures written under: {destination.resolve()}")


if __name__ == "__main__":
    main()
