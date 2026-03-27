# gif_split

Split one GIF into multiple region-specific frame directories, with optional per-region GIF exports.

## Features

- Read one source GIF.
- Crop multiple rectangular regions from every frame.
- Save each region's cropped frames into its own directory.
- Support per-region frame counts.
- Support per-region frame filename templates.
- Support per-region optional GIF export.
- Write a `meta.json` manifest for the run.

## Quick Start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m app.main --input .\demo.gif --regions .\examples\regions.sample.json --output .\output
```

Enable default GIF export:

```bash
python -m app.main --input .\demo.gif --regions .\examples\regions.sample.json --output .\output --export-gif
```

Print execution details:

```bash
python -m app.main --input .\demo.gif --regions .\examples\regions.sample.json --output .\output --verbose
```

Use raw GIF frames instead of composited frames:

```bash
python -m app.main --input .\demo.gif --regions .\examples\regions.sample.json --output .\output --gif-frame-mode raw
```

## Selector UI

To create `regions.json` visually from the first GIF frame:

```bash
python -m app.select_regions --input .\demo.gif --output .\regions.json
```

If `--output` already exists, the selector loads that file and opens in edit mode with the existing regions pre-populated.
When reopening an existing config, the selector preserves the file's original `defaults` block on save.

The selector supports:

- Mouse-wheel discrete zoom from `20%` to `1000%`
- Cached preview rendering for smoother zooming
- `Space + drag` panning
- A temporary top toolbar while holding `Space`
- `100%`, `居中`, and `适配屏幕` quick actions
- Click-to-select and drag-to-move existing regions
- Optional per-region `frame_count` editing

If the selector reports missing `tkinter` or `ImageTk`, your Python build does not include the Tk GUI runtime. Use the same environment for the CLI, but install or switch to a Python distribution with Tk support for the selector UI.

## Config Format

See [examples/regions.sample.json](examples/regions.sample.json).

Each region can override:

- `frame_count`
- `frame_filename`
- `export_gif`
- `gif_name`

Notes:

- `frame_count` limits that region to the first N frames from the selected GIF frame range.
- `frame_filename` must not include a file extension.
- `defaults.gif_frame_mode` controls how GIF frames are rendered before cropping.
- `composited` is safer for GIFs that use partial frame updates.
- `raw` keeps the simpler per-frame decode behavior for compatibility debugging.
- Use placeholders like `{frame:06d}` or `crop_{name}_{frame:04d}`.

## Output Layout

```text
output/
  meta.json
  head/
    head_0001.png
    head_0002.png
    head.gif
  hand/
    hand_000001.png
    hand_000002.png
```

## Notes

- v1 only supports PNG frame output.
- Region names and generated filenames must be safe filenames.
- `--overwrite` is required if the output directory already exists and is not empty.
- `--export-gif` only sets the global default. A region's own `export_gif` still wins.
