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
python -m app.main --input .\examples\regions.sample.json --output .\output
```

Enable default GIF export:

```bash
python -m app.main --input .\examples\regions.sample.json --output .\output --export-gif
```

Print execution details:

```bash
python -m app.main --input .\examples\regions.sample.json --output .\output --verbose
```

Process multiple GIF projects from one config file:

```bash
python -m app.main --input .\projects.json --output .\batch_output
```

If the config file contains multiple project entries, each input GIF will be written to its own subdirectory under `batch_output`.

Use raw GIF frames instead of composited frames:

```bash
python -m app.main --input .\examples\regions.sample.json --output .\output --gif-frame-mode raw
```

## Selector UI

To create or edit a project config visually:

```bash
python -m app.select_regions --input .\demo.gif .\other.gif --output .\projects.json
```

You can also pass directories to `--input`; the selector will load all `.gif` files in them.

The selector uses tabs for multi-project editing:

- One tab per input GIF
- Switching tabs swaps the canvas and the region list together
- Saving writes a JSON array, one item per tab/project
- Tabs with no regions are still saved; the CLI skips those empty projects at execution time
- Tab titles show current region counts, and empty projects are marked explicitly
- `Prev Tab`, `Next Tab`, and `Remove Current Tab` help manage multi-project sessions
- `Move Left` and `Move Right` reorder project tabs, and the saved JSON keeps that order
- `Add GIFs` and `Add Folder` let you append more inputs without restarting the selector
- `Export Tabs` can export the current tab, all tabs, or a custom tab subset into a new project config JSON
- Saving warns when some tabs are still empty and asks for confirmation
- `Project Defaults` lets each tab edit its own `frame_filename`, `export_gif`, `gif_name`, and `gif_frame_mode`
- Dirty tabs are marked with `*`, and the window title also shows when the session has unsaved changes
- Closing the selector with unsaved changes asks for confirmation

If `--output` already exists, the selector loads that file and restores matching project tabs by `input`.
When reopening an existing config, the selector preserves each project's original `defaults` block on save.
The saved config stores each project's source GIF path in its own `input` field.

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

The config file is a JSON array. Each array item describes one GIF project.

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
