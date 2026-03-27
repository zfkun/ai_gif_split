from __future__ import annotations

import unittest
from pathlib import Path

from app.models import OutputDefaults, RegionConfig, RunOptions
from app.validator import resolve_effective_regions, validate_frame_template


class ValidatorTests(unittest.TestCase):
    def test_validate_frame_template_rejects_extension(self) -> None:
        with self.assertRaises(ValueError):
            validate_frame_template("frame_{frame:04d}.png")

    def test_region_overrides_global_defaults(self) -> None:
        defaults = OutputDefaults()
        regions = [
            RegionConfig(
                name="head",
                x=0,
                y=0,
                width=10,
                height=10,
                frame_count=12,
                frame_filename="head_{frame:03d}",
                export_gif=True,
                gif_name="head.gif",
            )
        ]
        options = RunOptions(
            input_path=Path("in.gif"),
            regions_path=Path("regions.json"),
            output_dir=Path("out"),
            default_frame_filename="global_{frame:02d}",
            default_export_gif=False,
            default_gif_name="global.gif",
        )

        _, effective = resolve_effective_regions(defaults, regions, options)
        self.assertEqual(effective[0].frame_count, 12)
        self.assertEqual(effective[0].frame_filename, "head_{frame:03d}")
        self.assertTrue(effective[0].export_gif)
        self.assertEqual(effective[0].gif_name, "head.gif")

    def test_cli_can_override_gif_frame_mode(self) -> None:
        defaults = OutputDefaults(gif_frame_mode="composited")
        regions = [RegionConfig(name="head", x=0, y=0, width=10, height=10)]
        options = RunOptions(
            input_path=Path("in.gif"),
            regions_path=Path("regions.json"),
            output_dir=Path("out"),
            default_gif_frame_mode="raw",
        )

        effective_defaults, _ = resolve_effective_regions(defaults, regions, options)
        self.assertEqual(effective_defaults.gif_frame_mode, "raw")


if __name__ == "__main__":
    unittest.main()
