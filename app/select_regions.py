from __future__ import annotations

import argparse
import sys
from pathlib import Path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Select rectangular GIF regions and save regions.json.")
    parser.add_argument("--input", required=True, type=Path, help="Source GIF path.")
    parser.add_argument("--output", type=Path, default=None, help="Output regions.json path.")
    return parser


def main() -> int:
    try:
        args = build_parser().parse_args()
        from app.selector import run_selector

        return run_selector(input_path=args.input, output_path=args.output)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
