from __future__ import annotations

from pathlib import Path

from PIL import Image

from app.models import EffectiveRegion
from app.validator import validate_frame_template


def build_frame_filename(template: str, frame_number: int, region_name: str, image_format: str) -> str:
    validate_frame_template(template)
    stem = template.format(frame=frame_number, name=region_name)
    return f"{stem}.{image_format.lower()}"


def write_region_frame(
    output_root: Path, region: EffectiveRegion, frame_number: int, image: Image.Image
) -> str:
    region_dir = output_root / region.name
    region_dir.mkdir(parents=True, exist_ok=True)
    filename = build_frame_filename(region.frame_filename, frame_number, region.name, region.image_format)
    image.save(region_dir / filename)
    return filename

