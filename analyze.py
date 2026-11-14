"""Compare one completed baseline/LSTM training-seed pair from saved results."""

import argparse
import sys
from pathlib import Path

from src.analysis import compare_runs
from src.config import PROJECT_ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="analysis", required=True)
    pair = commands.add_parser("pair", help="Compare one completed baseline/LSTM seed pair")
    pair.add_argument("--baseline", required=True, type=Path)
    pair.add_argument("--recurrent", required=True, type=Path)
    pair.add_argument("--output-root", type=Path, default=PROJECT_ROOT / "docs" / "results")
    for name in ("memory", "followup", "curriculum"):
        command = commands.add_parser(name, help=f"Audit and aggregate a {name} suite")
        command.add_argument("--suite-dir", type=Path, required=True)
        if name != "memory":
            command.add_argument("--reference-suite", type=Path, required=True)
        if name == "curriculum":
            command.add_argument("--followup-suite", type=Path, required=True)
    arguments = sys.argv[1:]
    # Preserve the seed-1 report's original command without a subcommand.
    if arguments and arguments[0].startswith("--") and arguments[0] != "--help":
        arguments.insert(0, "pair")
    args = parser.parse_args(arguments)
    if args.analysis == "pair":
        destination = compare_runs(args.baseline, args.recurrent, args.output_root)
        print(f"Validated data, tables and figures written under: {destination.resolve()}")
    else:
        from src.reporting import memory, followup, curriculum

        {"memory": memory.run, "followup": followup.run,
         "curriculum": curriculum.run}[args.analysis](args)


if __name__ == "__main__":
    main()
