"""Run a memory, capacity/generalization or staged-training experiment suite."""

import argparse
from pathlib import Path

from src.experiments import memory, followup, curriculum
from src.experiments.control import parse_deadline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="experiment", required=True)
    for name, function in [("memory", memory.run), ("followup", followup.run),
                           ("curriculum", curriculum.run)]:
        command = commands.add_parser(name)
        command.add_argument("--phase", choices=["validation", "formal"], required=True)
        command.add_argument("--output-dir", type=Path, required=True)
        command.add_argument("--heartbeat", type=Path, required=True)
        command.add_argument("--stop-file", type=Path, required=True)
        if name != "memory":
            command.add_argument("--reference-suite", type=Path, required=True)
            command.add_argument("--deadline", type=parse_deadline, required=True)
        if name == "curriculum":
            command.add_argument("--followup-suite", type=Path, required=True)
        command.set_defaults(function=function)
    args = parser.parse_args()
    args.function(args)


if __name__ == "__main__":
    main()
