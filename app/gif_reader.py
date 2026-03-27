from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from app.models import GifInfo


@dataclass(slots=True)
class FrameData:
    source_frame_index: int
    duration_ms: int
    image_rgba: Image.Image


def read_gif_info(path: Path) -> GifInfo:
    with Image.open(path) as image:
        frame_count = getattr(image, "n_frames", 1)
        durations_ms: list[int] = []
        for frame_index in range(frame_count):
            image.seek(frame_index)
            durations_ms.append(int(image.info.get("duration", 100)))
        loop = image.info.get("loop")
        return GifInfo(
            width=image.width,
            height=image.height,
            frame_count=frame_count,
            loop=None if loop is None else int(loop),
            durations_ms=durations_ms,
        )


def _frame_rect(image: Image.Image) -> tuple[int, int, int, int]:
    if image.tile:
        return image.tile[0][1]
    return (0, 0, image.width, image.height)


def _disposal_method(image: Image.Image) -> int:
    return int(getattr(image, "disposal_method", image.info.get("disposal", 0)))


def iter_full_frames(
    path: Path,
    start_frame: int | None = None,
    end_frame: int | None = None,
    gif_frame_mode: str = "composited",
) -> Iterator[FrameData]:
    with Image.open(path) as image:
        frame_count = getattr(image, "n_frames", 1)
        first = 1 if start_frame is None else start_frame
        last = frame_count if end_frame is None else min(end_frame, frame_count)
        composed_canvas = Image.new("RGBA", image.size, (0, 0, 0, 0))
        previous_canvas = composed_canvas.copy()
        restore_canvas: Image.Image | None = None
        previous_disposal = 0
        previous_rect = (0, 0, image.width, image.height)

        for source_frame_index in range(1, last + 1):
            image.seek(source_frame_index - 1)
            duration_ms = int(image.info.get("duration", 100))
            if gif_frame_mode == "raw":
                frame = image.convert("RGBA").copy()
            else:
                if source_frame_index > first:
                    if previous_disposal == 2:
                        previous_canvas = previous_canvas.copy()
                        clear = Image.new(
                            "RGBA",
                            (previous_rect[2] - previous_rect[0], previous_rect[3] - previous_rect[1]),
                            (0, 0, 0, 0),
                        )
                        previous_canvas.paste(clear, previous_rect[:2])
                    elif previous_disposal == 3 and restore_canvas is not None:
                        previous_canvas = restore_canvas.copy()

                frame_rect = _frame_rect(image)
                local_frame = image.convert("RGBA").crop(frame_rect)
                restore_canvas = previous_canvas.copy() if _disposal_method(image) == 3 else None
                composed_canvas = previous_canvas.copy()
                composed_canvas.paste(local_frame, frame_rect[:2], local_frame)
                frame = composed_canvas.copy()
                previous_canvas = composed_canvas
                previous_disposal = _disposal_method(image)
                previous_rect = frame_rect
            if source_frame_index < first:
                continue
            yield FrameData(
                source_frame_index=source_frame_index,
                duration_ms=duration_ms,
                image_rgba=frame,
            )
