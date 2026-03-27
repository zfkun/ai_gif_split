from __future__ import annotations

import argparse
from pathlib import Path

from app.models import RunOptions


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Split a GIF into per-region frame directories, with optional GIF export."
    )
    parser.add_argument("--input", required=True, type=Path, dest="input_path", help="Source GIF path.")
    parser.add_argument(
        "--regions",
        required=True,
        type=Path,
        dest="regions_path",
        help="Path to the regions.json config file.",
    )
    parser.add_argument(
        "--output",
        required=True,
        type=Path,
        dest="output_dir",
        help="Output root directory.",
    )
    parser.add_argument("--start-frame", type=int, default=None, help="1-based inclusive start frame.")
    parser.add_argument("--end-frame", type=int, default=None, help="1-based inclusive end frame.")
    parser.add_argument(
        "--frame-filename",
        dest="default_frame_filename",
        default=None,
        help="Global default frame filename template override.",
    )
    parser.add_argument(
        "--gif-name",
        dest="default_gif_name",
        default=None,
        help="Global default GIF filename override.",
    )
    parser.add_argument(
        "--gif-frame-mode",
        dest="default_gif_frame_mode",
        choices=("composited", "raw"),
        default=None,
        help="How GIF frames are rendered before cropping: composited or raw.",
    )
    parser.add_argument(
        "--export-gif",
        dest="default_export_gif",
        action="store_true",
        default=None,
        help="Enable GIF export by default for all regions unless overridden per region.",
    )
    parser.add_argument("--overwrite", action="store_true", help="Allow overwriting a non-empty output directory.")
    parser.add_argument("--dry-run", action="store_true", help="Validate inputs and print the plan without writing files.")
    parser.add_argument("--verbose", action="store_true", help="Print extra execution details.")
    return parser


def parse_args(argv: list[str] | None = None) -> RunOptions:
    args = build_parser().parse_args(argv)
    return RunOptions(
        input_path=args.input_path,
        regions_path=args.regions_path,
        output_dir=args.output_dir,
        start_frame=args.start_frame,
        end_frame=args.end_frame,
        overwrite=args.overwrite,
        dry_run=args.dry_run,
        verbose=args.verbose,
        default_frame_filename=args.default_frame_filename,
        default_export_gif=args.default_export_gif,
        default_gif_name=args.default_gif_name,
        default_gif_frame_mode=args.default_gif_frame_mode,
    )
