from __future__ import annotations

import sys

from app.cli import parse_args
from app.pipeline import run_pipeline


def main() -> int:
    try:
        options = parse_args()
        return run_pipeline(options)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
