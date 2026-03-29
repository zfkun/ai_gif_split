from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class OutputDefaults:
    image_format: str = "png"
    frame_filename: str = "{frame:06d}"
    export_gif: bool = False
    gif_name: str = "result.gif"
    gif_frame_mode: str = "composited"


@dataclass(slots=True)
class RegionConfig:
    name: str
    x: int
    y: int
    width: int
    height: int
    frame_count: int | None = None
    frame_filename: str | None = None
    export_gif: bool | None = None
    gif_name: str | None = None


@dataclass(slots=True)
class EffectiveRegion:
    name: str
    x: int
    y: int
    width: int
    height: int
    frame_count: int | None
    image_format: str
    frame_filename: str
    export_gif: bool
    gif_name: str


@dataclass(slots=True)
class ProjectConfig:
    input_path: Path | None
    defaults: OutputDefaults
    regions: list[RegionConfig]


@dataclass(slots=True)
class RunOptions:
    input_path: Path
    output_dir: Path
    start_frame: int | None = None
    end_frame: int | None = None
    overwrite: bool = False
    dry_run: bool = False
    verbose: bool = False
    default_frame_filename: str | None = None
    default_export_gif: bool | None = None
    default_gif_name: str | None = None
    default_gif_frame_mode: str | None = None


@dataclass(slots=True)
class GifInfo:
    width: int
    height: int
    frame_count: int
    loop: int | None
    durations_ms: list[int]
