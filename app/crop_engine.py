from __future__ import annotations

from PIL import Image

from app.models import EffectiveRegion


def crop_frame(image: Image.Image, region: EffectiveRegion) -> Image.Image:
    return image.crop((region.x, region.y, region.x + region.width, region.y + region.height))

