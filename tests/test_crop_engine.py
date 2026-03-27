from __future__ import annotations

import unittest

from PIL import Image

from app.crop_engine import crop_frame
from app.models import EffectiveRegion


class CropEngineTests(unittest.TestCase):
    def test_crop_frame_returns_requested_size(self) -> None:
        image = Image.new("RGBA", (100, 100), (255, 0, 0, 255))
        region = EffectiveRegion(
            name="head",
            x=10,
            y=20,
            width=30,
            height=40,
            frame_count=None,
            image_format="png",
            frame_filename="{frame:06d}",
            export_gif=False,
            gif_name="result.gif",
        )

        cropped = crop_frame(image, region)
        self.assertEqual(cropped.size, (30, 40))


if __name__ == "__main__":
    unittest.main()
