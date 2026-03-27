from __future__ import annotations

from pathlib import PurePath
from string import Formatter

from app.models import EffectiveRegion, OutputDefaults, RegionConfig, RunOptions


INVALID_FILENAME_CHARS = set('<>:"/\\|?*')
VALID_GIF_FRAME_MODES = {"composited", "raw"}


def _validate_safe_name(name: str, label: str) -> None:
    if not name:
        raise ValueError(f"{label} must not be empty.")
    if any(char in INVALID_FILENAME_CHARS for char in name):
        raise ValueError(f"{label} contains invalid path characters.")
    if ".." in name:
        raise ValueError(f"{label} must not contain '..'.")


def validate_frame_template(template: str) -> None:
    if not template:
        raise ValueError("frame_filename must not be empty.")
    if "/" in template or "\\" in template or ".." in template:
        raise ValueError("frame_filename must not contain path separators or '..'.")

    formatter = Formatter()
    fields = {field_name for _, field_name, _, _ in formatter.parse(template) if field_name}
    unsupported = fields - {"frame", "name"}
    if unsupported:
        raise ValueError(f"frame_filename contains unsupported placeholders: {sorted(unsupported)}")

    try:
        rendered = template.format(frame=1, name="sample")
    except Exception as exc:  # pragma: no cover - format errors vary by runtime
        raise ValueError(f"frame_filename is not a valid format string: {exc}") from exc

    _validate_safe_name(rendered, "frame_filename result")
    if PurePath(rendered).suffix:
        raise ValueError("frame_filename must not include a file extension.")


def validate_gif_name(name: str) -> None:
    _validate_safe_name(name, "gif_name")
    if not name.lower().endswith(".gif"):
        raise ValueError("gif_name must end with .gif.")


def validate_regions(regions: list[RegionConfig]) -> None:
    seen_names: set[str] = set()
    for region in regions:
        _validate_safe_name(region.name, "region.name")
        if region.name in seen_names:
            raise ValueError(f"duplicate region name: {region.name}")
        seen_names.add(region.name)

        if region.x < 0 or region.y < 0:
            raise ValueError(f"region {region.name}: x and y must be >= 0.")
        if region.width <= 0 or region.height <= 0:
            raise ValueError(f"region {region.name}: width and height must be > 0.")
        if region.frame_count is not None and region.frame_count <= 0:
            raise ValueError(f"region {region.name}: frame_count must be > 0.")

        if region.frame_filename is not None:
            validate_frame_template(region.frame_filename)
        if region.gif_name is not None:
            validate_gif_name(region.gif_name)


def validate_defaults(defaults: OutputDefaults) -> None:
    if defaults.image_format.lower() != "png":
        raise ValueError("Only png output is supported in v1.")
    if defaults.gif_frame_mode not in VALID_GIF_FRAME_MODES:
        raise ValueError("gif_frame_mode must be one of: composited, raw.")
    validate_frame_template(defaults.frame_filename)
    validate_gif_name(defaults.gif_name)


def validate_frame_range(start_frame: int | None, end_frame: int | None) -> None:
    if start_frame is not None and start_frame <= 0:
        raise ValueError("start_frame must be >= 1.")
    if end_frame is not None and end_frame <= 0:
        raise ValueError("end_frame must be >= 1.")
    if start_frame is not None and end_frame is not None and start_frame > end_frame:
        raise ValueError("start_frame must be <= end_frame.")


def resolve_effective_regions(
    defaults: OutputDefaults, regions: list[RegionConfig], options: RunOptions
) -> tuple[OutputDefaults, list[EffectiveRegion]]:
    validate_defaults(defaults)
    validate_regions(regions)
    validate_frame_range(options.start_frame, options.end_frame)

    effective_defaults = OutputDefaults(
        image_format=defaults.image_format,
        frame_filename=options.default_frame_filename or defaults.frame_filename,
        export_gif=defaults.export_gif if options.default_export_gif is None else options.default_export_gif,
        gif_name=options.default_gif_name or defaults.gif_name,
        gif_frame_mode=options.default_gif_frame_mode or defaults.gif_frame_mode,
    )
    validate_defaults(effective_defaults)

    effective_regions: list[EffectiveRegion] = []
    for region in regions:
        effective_regions.append(
            EffectiveRegion(
                name=region.name,
                x=region.x,
                y=region.y,
                width=region.width,
                height=region.height,
                frame_count=region.frame_count,
                image_format=effective_defaults.image_format,
                frame_filename=region.frame_filename or effective_defaults.frame_filename,
                export_gif=effective_defaults.export_gif if region.export_gif is None else region.export_gif,
                gif_name=region.gif_name or effective_defaults.gif_name,
            )
        )

    return effective_defaults, effective_regions


def validate_regions_against_canvas(
    regions: list[EffectiveRegion], canvas_width: int, canvas_height: int
) -> None:
    for region in regions:
        if region.x + region.width > canvas_width or region.y + region.height > canvas_height:
            raise ValueError(
                f"region {region.name} exceeds the GIF canvas ({canvas_width}x{canvas_height})."
            )
