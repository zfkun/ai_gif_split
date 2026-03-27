from __future__ import annotations

import unittest

from app.selector import _compute_scale


class SelectorTests(unittest.TestCase):
    def test_compute_scale_keeps_small_images_at_one(self) -> None:
        self.assertEqual(_compute_scale(320, 240), 1.0)

    def test_compute_scale_shrinks_large_images(self) -> None:
        scale = _compute_scale(2400, 1600)
        self.assertLess(scale, 1.0)
        self.assertGreater(scale, 0.0)


if __name__ == "__main__":
    unittest.main()
