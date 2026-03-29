from __future__ import annotations

import json
from pathlib import Path

from app.models import OutputDefaults, ProjectConfig, RegionConfig


def _require_dict(value: object, label: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be an object.")
    return value


def _require_list(value: object, label: str) -> list:
    if not isinstance(value, list):
        raise ValueError(f"{label} must be an array.")
    return value


def _get_str(data: dict, key: str, label: str, default: str | None = None) -> str:
    value = data.get(key, default)
    if not isinstance(value, str):
        raise ValueError(f"{label}.{key} must be a string.")
    return value


def _get_optional_str(data: dict, key: str, label: str) -> str | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{label}.{key} must be a string.")
    return value


def _get_bool(data: dict, key: str, label: str, default: bool | None = None) -> bool:
    value = data.get(key, default)
    if not isinstance(value, bool):
        raise ValueError(f"{label}.{key} must be a boolean.")
    return value


def _get_optional_bool(data: dict, key: str, label: str) -> bool | None:
    value = data.get(key)
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ValueError(f"{label}.{key} must be a boolean.")
    return value


def _get_int(data: dict, key: str, label: str) -> int:
    value = data.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label}.{key} must be an integer.")
    return value


def _get_optional_int(data: dict, key: str, label: str) -> int | None:
    value = data.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label}.{key} must be an integer.")
    return value


def _parse_defaults(root: dict, label: str) -> OutputDefaults:
    raw_defaults = root.get("defaults", {})
    defaults_dict = _require_dict(raw_defaults, f"{label}.defaults")
    return OutputDefaults(
        image_format=_get_str(defaults_dict, "image_format", f"{label}.defaults", "png"),
        frame_filename=_get_str(defaults_dict, "frame_filename", f"{label}.defaults", "{frame:06d}"),
        export_gif=_get_bool(defaults_dict, "export_gif", f"{label}.defaults", False),
        gif_name=_get_str(defaults_dict, "gif_name", f"{label}.defaults", "result.gif"),
        gif_frame_mode=_get_str(defaults_dict, "gif_frame_mode", f"{label}.defaults", "composited"),
    )


def _parse_regions(root: dict, label: str, *, allow_empty: bool = False) -> list[RegionConfig]:
    raw_regions = _require_list(root.get("regions"), f"{label}.regions")
    if not raw_regions and not allow_empty:
        raise ValueError(f"{label}.regions must contain at least one region.")

    regions: list[RegionConfig] = []
    for index, raw_region in enumerate(raw_regions, start=1):
        region = _require_dict(raw_region, f"{label}.regions[{index}]")
        try:
            regions.append(
                RegionConfig(
                    name=_get_str(region, "name", f"{label}.regions[{index}]"),
                    x=_get_int(region, "x", f"{label}.regions[{index}]"),
                    y=_get_int(region, "y", f"{label}.regions[{index}]"),
                    width=_get_int(region, "width", f"{label}.regions[{index}]"),
                    height=_get_int(region, "height", f"{label}.regions[{index}]"),
                    frame_count=_get_optional_int(region, "frame_count", f"{label}.regions[{index}]"),
                    frame_filename=_get_optional_str(region, "frame_filename", f"{label}.regions[{index}]"),
                    export_gif=_get_optional_bool(region, "export_gif", f"{label}.regions[{index}]"),
                    gif_name=_get_optional_str(region, "gif_name", f"{label}.regions[{index}]"),
                )
            )
        except KeyError as exc:
            raise ValueError(f"{label}.regions[{index}] is missing required field: {exc.args[0]}") from exc
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{label}.regions[{index}] has an invalid field value: {exc}") from exc
    return regions


def load_config(path: Path) -> tuple[OutputDefaults, list[RegionConfig]]:
    with path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)

    root = _require_dict(payload, "config")
    version = root.get("version")
    if version != 1:
        raise ValueError("config.version must be 1.")

    defaults = _parse_defaults(root, "config")
    regions = _parse_regions(root, "config")
    return defaults, regions


def load_project_configs(path: Path) -> list[ProjectConfig]:
    with path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)

    if isinstance(payload, list):
        projects: list[ProjectConfig] = []
        for index, raw_project in enumerate(payload, start=1):
            project = _require_dict(raw_project, f"projects[{index}]")
            input_value = _get_optional_str(project, "input", f"projects[{index}]")
            defaults = _parse_defaults(project, f"projects[{index}]")
            regions = _parse_regions(project, f"projects[{index}]", allow_empty=True)
            projects.append(
                ProjectConfig(
                    input_path=None if input_value is None else Path(input_value),
                    defaults=defaults,
                    regions=regions,
                )
            )
        if not projects:
            raise ValueError("project config list must not be empty.")
        return projects

    root = _require_dict(payload, "config")
    version = root.get("version")
    if version != 1:
        raise ValueError("config.version must be 1.")

    return [
        ProjectConfig(
            input_path=None,
            defaults=_parse_defaults(root, "config"),
            regions=_parse_regions(root, "config"),
        )
    ]
