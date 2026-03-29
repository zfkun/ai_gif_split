from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.config import load_config, load_project_configs


class LoadConfigTests(unittest.TestCase):
    def test_load_config_reads_defaults_and_regions(self) -> None:
        payload = {
            "version": 1,
            "defaults": {
                "frame_filename": "{frame:04d}",
                "export_gif": True,
                "gif_name": "x.gif",
                "gif_frame_mode": "raw"
            },
            "regions": [
                {"name": "head", "x": 1, "y": 2, "width": 3, "height": 4, "frame_count": 12},
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "regions.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            defaults, regions = load_config(path)

        self.assertEqual(defaults.frame_filename, "{frame:04d}")
        self.assertTrue(defaults.export_gif)
        self.assertEqual(defaults.gif_name, "x.gif")
        self.assertEqual(defaults.gif_frame_mode, "raw")
        self.assertEqual(len(regions), 1)
        self.assertEqual(regions[0].name, "head")
        self.assertEqual(regions[0].frame_count, 12)

    def test_load_config_rejects_non_boolean_export_gif(self) -> None:
        payload = {
            "version": 1,
            "defaults": {"export_gif": "false"},
            "regions": [{"name": "head", "x": 1, "y": 2, "width": 3, "height": 4}],
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "regions.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_config(path)

    def test_load_project_configs_allows_empty_regions(self) -> None:
        payload = [
            {
                "input": "./demo.gif",
                "version": 1,
                "defaults": {},
                "regions": [],
            }
        ]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "projects.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            projects = load_project_configs(path)

        self.assertEqual(len(projects), 1)
        self.assertEqual(projects[0].input_path, Path("./demo.gif"))
        self.assertEqual(projects[0].regions, [])


if __name__ == "__main__":
    unittest.main()
