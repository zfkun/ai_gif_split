from __future__ import annotations

import json
from pathlib import Path

from app.models import OutputDefaults, RegionConfig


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


def load_config(path: Path) -> tuple[OutputDefaults, list[RegionConfig]]:
    with path.open("r", encoding="utf-8") as fh:
        payload = json.load(fh)

    root = _require_dict(payload, "config")
    version = root.get("version")
    if version != 1:
        raise ValueError("config.version must be 1.")

    raw_defaults = root.get("defaults", {})
    defaults_dict = _require_dict(raw_defaults, "config.defaults")
    defaults = OutputDefaults(
        image_format=_get_str(defaults_dict, "image_format", "config.defaults", "png"),
        frame_filename=_get_str(defaults_dict, "frame_filename", "config.defaults", "{frame:06d}"),
        export_gif=_get_bool(defaults_dict, "export_gif", "config.defaults", False),
        gif_name=_get_str(defaults_dict, "gif_name", "config.defaults", "result.gif"),
        gif_frame_mode=_get_str(defaults_dict, "gif_frame_mode", "config.defaults", "composited"),
    )

    raw_regions = _require_list(root.get("regions"), "config.regions")
    if not raw_regions:
        raise ValueError("config.regions must contain at least one region.")

    regions: list[RegionConfig] = []
    for index, raw_region in enumerate(raw_regions, start=1):
        region = _require_dict(raw_region, f"config.regions[{index}]")
        try:
            regions.append(
                RegionConfig(
                    name=_get_str(region, "name", f"config.regions[{index}]"),
                    x=_get_int(region, "x", f"config.regions[{index}]"),
                    y=_get_int(region, "y", f"config.regions[{index}]"),
                    width=_get_int(region, "width", f"config.regions[{index}]"),
                    height=_get_int(region, "height", f"config.regions[{index}]"),
                    frame_count=_get_optional_int(region, "frame_count", f"config.regions[{index}]"),
                    frame_filename=_get_optional_str(region, "frame_filename", f"config.regions[{index}]"),
                    export_gif=_get_optional_bool(region, "export_gif", f"config.regions[{index}]"),
                    gif_name=_get_optional_str(region, "gif_name", f"config.regions[{index}]"),
                )
            )
        except KeyError as exc:
            raise ValueError(f"config.regions[{index}] is missing required field: {exc.args[0]}") from exc
        except (TypeError, ValueError) as exc:
            raise ValueError(f"config.regions[{index}] has an invalid field value: {exc}") from exc

    return defaults, regions
