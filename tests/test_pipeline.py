from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.pipeline import _collect_input_gifs


class PipelineTests(unittest.TestCase):
    def test_collect_input_gifs_accepts_single_gif(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            gif_path = Path(tmp) / "demo.gif"
            gif_path.write_bytes(b"GIF89a")
            self.assertEqual(_collect_input_gifs(gif_path), [gif_path])

    def test_collect_input_gifs_reads_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gif_a = root / "a.gif"
            gif_b = root / "b.GIF"
            txt = root / "note.txt"
            gif_a.write_bytes(b"GIF89a")
            gif_b.write_bytes(b"GIF89a")
            txt.write_text("x", encoding="utf-8")
            self.assertEqual(_collect_input_gifs(root), sorted([gif_a, gif_b]))


if __name__ == "__main__":
    unittest.main()
