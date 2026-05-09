# gif_split

中文 | [English](#english)

## 中文

`gif_split` 用来把一张 GIF 按多个区域拆开，输出每个区域的逐帧图片目录，并可选再合成为区域 GIF。

### 核心能力

- 读取项目配置 JSON，并处理一个或多个 GIF 项目
- 每个区域输出独立的逐帧 PNG
- 每个区域可单独设置：
  - `frame_count`
  - `frame_filename`
  - `export_gif`
  - `gif_name`
- 输出 `meta.json`
- 支持 `composited` / `raw` 两种 GIF 帧读取模式

### 快速开始

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m app.main --input .\examples\regions.sample.json --output .\output
```

常用示例：

```bash
python -m app.main --input .\examples\regions.sample.json --output .\output --export-gif
python -m app.main --input .\examples\regions.sample.json --output .\output --verbose
python -m app.main --input .\examples\regions.sample.json --output .\output --gif-frame-mode raw
```

如果一个配置文件里包含多个项目，输出会按项目分到各自子目录：

```bash
python -m app.main --input .\projects.json --output .\batch_output
```

### GUI 标注工具

推荐入口：

```bash
python -m app.gui --input .\demo.gif .\other.gif --output .\projects.json
```

兼容旧入口：

```bash
python -m app.select_regions --input .\demo.gif --output .\projects.json
```

`--input` 支持：

- 单个或多个 GIF 文件
- 一个或多个目录，程序会自动加载其中的 `.gif`

GUI 支持：

- 多项目 tab 编辑
- 右侧区域列表与左侧画布联动
- 鼠标框选、拖动、缩放、平移
- 区域移动、改尺寸、复制、删除、撤销、重做
- 每个 tab 单独设置项目默认值
- 运行中继续追加 GIF / 目录
- tab 左右排序
- 导出当前 / 全部 / 自定义 tab 到新配置文件
- 未保存状态提示与关闭确认

如果 `--output` 已存在，GUI 会按 `input` 自动恢复已有项目。

### 配置格式

示例见：[examples/regions.sample.json](examples/regions.sample.json)

配置文件是一个 JSON 数组，每一项代表一个 GIF 项目：

```json
[
  {
    "input": "./demo.gif",
    "version": 1,
    "defaults": {
      "image_format": "png",
      "frame_filename": "{frame:06d}",
      "export_gif": false,
      "gif_name": "result.gif",
      "gif_frame_mode": "composited"
    },
    "regions": [
      {
        "name": "head",
        "x": 10,
        "y": 20,
        "width": 80,
        "height": 60,
        "frame_count": 24
      }
    ]
  }
]
```

说明：

- `input`：该项目对应的 GIF 路径
- `defaults`：项目级默认输出策略
- `regions`：该 GIF 的区域数组

备注：

- `frame_filename` 不能带扩展名
- `defaults.gif_frame_mode`
  - `composited`：更适合局部更新帧 GIF
  - `raw`：更适合兼容性排查
- `regions: []` 允许存在，CLI 执行时会跳过空项目

### 输出结构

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

### 说明

- 当前仅支持 PNG 帧输出
- 区域名和生成文件名必须是安全文件名
- 输出目录非空时，需要显式传 `--overwrite`
- `--export-gif` 只覆盖项目默认值，区域级设置优先
- 如果 GUI 提示缺少 `tkinter` 或 `ImageTk`，说明当前 Python 发行版不带 Tk 图形运行时

---

## English

`gif_split` splits a GIF into multiple region-specific frame directories, with optional per-region GIF exports.

### Core Features

- Read a project config JSON and process one or more GIF projects
- Export per-region PNG frame sequences
- Per-region overrides for:
  - `frame_count`
  - `frame_filename`
  - `export_gif`
  - `gif_name`
- Write `meta.json`
- Support both `composited` and `raw` GIF frame modes

### Quick Start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m app.main --input .\examples\regions.sample.json --output .\output
```

Useful examples:

```bash
python -m app.main --input .\examples\regions.sample.json --output .\output --export-gif
python -m app.main --input .\examples\regions.sample.json --output .\output --verbose
python -m app.main --input .\examples\regions.sample.json --output .\output --gif-frame-mode raw
```

If one config file contains multiple projects, each project is written into its own output subdirectory:

```bash
python -m app.main --input .\projects.json --output .\batch_output
```

### GUI Editor

Recommended entry:

```bash
python -m app.gui --input .\demo.gif .\other.gif --output .\projects.json
```

Legacy-compatible entry:

```bash
python -m app.select_regions --input .\demo.gif --output .\projects.json
```

`--input` accepts:

- one or more GIF files
- one or more directories; all `.gif` files inside will be loaded

The GUI supports:

- multi-project tab editing
- linked canvas and region list
- mouse draw, drag, zoom, and pan
- move, resize, duplicate, delete, undo, and redo for regions
- per-tab project defaults editing
- appending more GIFs or folders during the session
- tab reordering
- exporting current / all / custom tabs into a new config file
- unsaved-change indicators and close confirmation

If `--output` already exists, the GUI restores matching projects by `input`.

### Config Format

See: [examples/regions.sample.json](examples/regions.sample.json)

The config file is a JSON array. Each item represents one GIF project:

```json
[
  {
    "input": "./demo.gif",
    "version": 1,
    "defaults": {
      "image_format": "png",
      "frame_filename": "{frame:06d}",
      "export_gif": false,
      "gif_name": "result.gif",
      "gif_frame_mode": "composited"
    },
    "regions": [
      {
        "name": "head",
        "x": 10,
        "y": 20,
        "width": 80,
        "height": 60,
        "frame_count": 24
      }
    ]
  }
]
```

Notes:

- `frame_filename` must not include an extension
- `defaults.gif_frame_mode`
  - `composited`: safer for partial-update GIFs
  - `raw`: useful for compatibility debugging
- `regions: []` is allowed; the CLI skips empty projects

### Output Layout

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

### Notes

- PNG is currently the only supported frame output format
- Region names and generated filenames must be safe filenames
- Pass `--overwrite` when the output directory already exists and is not empty
- `--export-gif` only overrides the project default; region-level settings still win
- If the GUI reports missing `tkinter` or `ImageTk`, your Python build does not include the Tk GUI runtime
