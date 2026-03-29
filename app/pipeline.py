from __future__ import annotations

import shutil
from collections import defaultdict
from pathlib import Path

from app.config import load_project_configs
from app.crop_engine import crop_frame
from app.frame_writer import write_region_frame
from app.gif_reader import iter_full_frames, read_gif_info
from app.gif_writer import write_region_gif
from app.metadata import build_meta, build_region_meta, write_meta
from app.models import EffectiveRegion, OutputDefaults, ProjectConfig, RegionConfig, RunOptions
from app.validator import resolve_effective_regions, validate_regions_against_canvas


def _verbose(options: RunOptions, message: str) -> None:
    if options.verbose:
        print(message)


def _prepare_output_dir(output_dir: Path, overwrite: bool) -> None:
    if output_dir.exists():
        has_content = any(output_dir.iterdir())
        if has_content and not overwrite:
            raise ValueError(f"Output directory already exists and is not empty: {output_dir}")
        if overwrite:
            shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)


def _resolve_project_input(config_path: Path, project: ProjectConfig) -> Path:
    if project.input_path is None:
        raise ValueError(f"Project entry is missing input path in config: {config_path}")
    candidate = project.input_path
    if not candidate.is_absolute():
        candidate = config_path.parent / candidate
    return candidate


def _print_plan(regions: list[EffectiveRegion], options: RunOptions) -> None:
    print(f"Input: {options.input_path}")
    print(f"Output: {options.output_dir}")
    print(f"Frame range: {options.start_frame or 1}..{options.end_frame or 'end'}")
    for region in regions:
        print(
            f"- {region.name}: rect=({region.x},{region.y},{region.width},{region.height}) "
            f"frame_count={region.frame_count!r} frame_filename={region.frame_filename!r} "
            f"export_gif={region.export_gif} gif_name={region.gif_name!r}"
        )


def _run_single_pipeline(
    options: RunOptions,
    *,
    source_gif: Path,
    defaults: OutputDefaults,
    regions: list[RegionConfig],
    output_dir: Path,
) -> int:
    if not source_gif.exists():
        raise ValueError(f"Input GIF does not exist: {source_gif}")
    effective_defaults, effective_regions = resolve_effective_regions(defaults, regions, options)

    gif_info = read_gif_info(source_gif)
    validate_regions_against_canvas(effective_regions, gif_info.width, gif_info.height)

    if options.end_frame is not None and options.end_frame > gif_info.frame_count:
        raise ValueError(
            f"end_frame {options.end_frame} exceeds GIF frame count {gif_info.frame_count}."
        )

    available_frame_count = (options.end_frame or gif_info.frame_count) - (options.start_frame or 1) + 1
    if available_frame_count <= 0:
        raise ValueError("No frames are available for the selected frame range.")

    _verbose(
        options,
        (
            f"{source_gif.name}: {gif_info.width}x{gif_info.height}, "
            f"{gif_info.frame_count} frames, loop={gif_info.loop}"
        ),
    )
    _verbose(
        options,
        f"Using frame range {options.start_frame or 1}..{options.end_frame or gif_info.frame_count} "
        f"({available_frame_count} frames)",
    )
    _verbose(options, f"GIF frame mode: {effective_defaults.gif_frame_mode}")

    if options.dry_run:
        print(f"GIF frame mode: {effective_defaults.gif_frame_mode}")
        _print_plan(effective_regions, options)
        return 0

    _prepare_output_dir(output_dir, options.overwrite)

    frame_results: dict[str, list[str]] = defaultdict(list)
    gif_frames: dict[str, list] = defaultdict(list)
    gif_durations: dict[str, list[int]] = defaultdict(list)
    target_frame_counts = {
        region.name: available_frame_count if region.frame_count is None else min(region.frame_count, available_frame_count)
        for region in effective_regions
    }
    max_frame_count = max(target_frame_counts.values(), default=0)

    for region in effective_regions:
        _verbose(
        options,
        (
            f"Region {region.name}: rect=({region.x},{region.y},{region.width},{region.height}), "
            f"frames={target_frame_counts[region.name]}, export_gif={region.export_gif}, "
            f"frame_filename={region.frame_filename!r}, gif_name={region.gif_name!r}"
            ),
        )

    output_frame_number = 0
    for frame_data in iter_full_frames(
        source_gif,
        options.start_frame,
        options.end_frame,
        effective_defaults.gif_frame_mode,
    ):
        output_frame_number += 1
        if output_frame_number > max_frame_count:
            break
        _verbose(options, f"Processing frame {output_frame_number}/{max_frame_count}")
        for region in effective_regions:
            if output_frame_number > target_frame_counts[region.name]:
                continue
            cropped = crop_frame(frame_data.image_rgba, region)
            filename = write_region_frame(output_dir, region, output_frame_number, cropped)
            frame_results[region.name].append(filename)
            if region.export_gif:
                gif_frames[region.name].append(cropped.copy())
                gif_durations[region.name].append(frame_data.duration_ms)

    region_meta: list[dict] = []
    for region in effective_regions:
        gif_file = None
        if region.export_gif:
            result = write_region_gif(
                output_dir / region.name,
                gif_frames[region.name],
                gif_durations[region.name],
                gif_info.loop,
                region.gif_name,
            )
            gif_file = None if result is None else result.name
            _verbose(options, f"Exported GIF for {region.name}: {gif_file}")

        region_meta.append(
            build_region_meta(
                region=region,
                frame_files=frame_results[region.name],
                actual_frame_count=len(frame_results[region.name]),
                gif_file=gif_file,
            )
        )

    meta = build_meta(
        source_path=source_gif,
        output_dir=output_dir,
        gif_info=gif_info,
        defaults=effective_defaults,
        options=options,
        region_results=region_meta,
    )
    meta_path = write_meta(output_dir, meta)
    _verbose(options, f"Wrote metadata: {meta_path}")
    for region in effective_regions:
        _verbose(
            options,
            f"Region {region.name} wrote {len(frame_results[region.name])} frame(s) to {output_dir / region.name}",
        )
    return 0


def run_pipeline(options: RunOptions) -> int:
    if not options.input_path.exists():
        raise ValueError(f"Project config does not exist: {options.input_path}")

    projects = load_project_configs(options.input_path)
    if options.dry_run:
        print(f"Project config: {options.input_path}")
        print(f"Projects: {len(projects)}")
        for project in projects:
            gif_path = _resolve_project_input(options.input_path, project)
            target = options.output_dir if len(projects) == 1 else options.output_dir / gif_path.stem
            print(f"- {gif_path} -> {target}")
        return 0

    if len(projects) > 1:
        _prepare_output_dir(options.output_dir, options.overwrite)

    for index, project in enumerate(projects, start=1):
        gif_path = _resolve_project_input(options.input_path, project)
        output_dir = options.output_dir if len(projects) == 1 else options.output_dir / gif_path.stem
        if not project.regions:
            _verbose(options, f"Project {index}/{len(projects)}: skipping {gif_path} because it has no regions.")
            continue
        _verbose(options, f"Project {index}/{len(projects)}: {gif_path} -> {output_dir}")
        _run_single_pipeline(
            options,
            source_gif=gif_path,
            defaults=project.defaults,
            regions=project.regions,
            output_dir=output_dir,
        )
    return 0
