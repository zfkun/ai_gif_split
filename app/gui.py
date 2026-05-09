from __future__ import annotations

import argparse
import sys
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Open the GIF region editor GUI for one or more GIF files and save a project config JSON."
    )
    parser.add_argument(
        "--input",
        required=True,
        nargs="+",
        type=Path,
        help="One or more source GIF paths or directories containing GIF files.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output project config JSON path.",
    )
    return parser


def main() -> int:
    try:
        args = build_parser().parse_args()
        from app.selector import run_selector

        return run_selector(input_paths=args.input, output_path=args.output)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
