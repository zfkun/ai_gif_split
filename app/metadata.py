from __future__ import annotations

import json
from pathlib import Path

from app.models import EffectiveRegion, GifInfo, OutputDefaults, RunOptions


def build_meta(
    source_path: Path,
    output_dir: Path,
    gif_info: GifInfo,
    defaults: OutputDefaults,
    options: RunOptions,
    region_results: list[dict],
) -> dict:
    return {
        "version": 1,
        "source": {
            "file": source_path.name,
            "width": gif_info.width,
            "height": gif_info.height,
            "frame_count": gif_info.frame_count,
            "loop": gif_info.loop,
            "durations_ms": gif_info.durations_ms,
        },
        "run": {
            "output_dir": output_dir.name,
            "image_format": defaults.image_format,
            "export_gif_default": defaults.export_gif,
            "gif_frame_mode": defaults.gif_frame_mode,
            "start_frame": options.start_frame or 1,
            "end_frame": options.end_frame or gif_info.frame_count,
        },
        "regions": region_results,
    }


def build_region_meta(
    region: EffectiveRegion,
    frame_files: list[str],
    actual_frame_count: int,
    gif_file: str | None,
) -> dict:
    return {
        "name": region.name,
        "rect": {
            "x": region.x,
            "y": region.y,
            "width": region.width,
            "height": region.height,
        },
        "effective_output": {
            "requested_frame_count": region.frame_count,
            "frame_filename": region.frame_filename,
            "image_format": region.image_format,
            "export_gif": region.export_gif,
            "gif_name": region.gif_name,
        },
        "result": {
            "directory": region.name,
            "frame_files": frame_files,
            "gif_file": gif_file,
            "actual_frame_count": actual_frame_count,
        },
    }


def write_meta(output_root: Path, meta: dict) -> Path:
    path = output_root / "meta.json"
    with path.open("w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)
    return path
