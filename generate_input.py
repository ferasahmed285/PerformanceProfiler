"""Generate validated workload files (input.txt) for PerformanceProfiler.

Uses only the Python standard library. Bounds match main.cpp:
  - pairs, extraSquares, rounds, skip: integers in [0, 1000]
  - repeats: integer in [1, 100]
"""
import argparse
import random
from pathlib import Path

PRESETS = {
    "default": (99, 49, 49, 6, 5),
    "small": (1, 0, 2, 1, 1),
    "zero": (0, 0, 0, 0, 1),
    "large": (500, 200, 200, 20, 10),
}


def validate(values):
    pairs, extra_squares, rounds, skip, repeats = values
    for name, val in (
        ("pairs", pairs),
        ("extraSquares", extra_squares),
        ("rounds", rounds),
        ("skip", skip),
    ):
        if not (0 <= val <= 1000):
            raise SystemExit(f"ERROR: {name} must be between 0 and 1000 (got {val}).")
    if not (1 <= repeats <= 100):
        raise SystemExit(f"ERROR: repeats must be between 1 and 100 (got {repeats}).")
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--preset",
        choices=sorted(PRESETS),
        default="default",
        help="Named workload preset (default: default)",
    )
    group.add_argument(
        "--random",
        action="store_true",
        help="Generate a random valid workload",
    )
    group.add_argument(
        "--values",
        nargs=5,
        type=int,
        metavar=("PAIRS", "EXTRA", "ROUNDS", "SKIP", "REPEATS"),
        help="Explicit five integer parameters",
    )
    parser.add_argument("--seed", type=int, help="Optional RNG seed for --random")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("input.txt"),
        help="Destination file (default: input.txt)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print generated values without writing the output file",
    )
    args = parser.parse_args()

    if args.values is not None:
        values = validate(tuple(args.values))
    elif args.random:
        rng = random.Random(args.seed)
        rounds = rng.randint(1, 200)
        values = (
            rng.randint(0, 200),
            rng.randint(0, 200),
            rounds,
            rng.randint(0, rounds),
            rng.randint(1, 20),
        )
    else:
        values = PRESETS[args.preset]

    content = " ".join(str(v) for v in values)
    if args.dry_run:
        print(content)
        return

    args.out.write_text(content + "\n", encoding="utf-8")
    print(f"Wrote {args.out}: {content}")


if __name__ == "__main__":
    main()
