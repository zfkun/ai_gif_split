from __future__ import annotations

from pathlib import Path

from PIL import Image


def write_region_gif(
    region_dir: Path,
    frames: list[Image.Image],
    durations_ms: list[int],
    loop: int | None,
    gif_name: str,
) -> Path | None:
    if not frames:
        return None

    output_path = region_dir / gif_name
    first, *rest = frames
    first.save(
        output_path,
        save_all=True,
        append_images=rest,
        duration=durations_ms,
        loop=0 if loop is None else loop,
        disposal=2,
        optimize=False,
    )
    return output_path

