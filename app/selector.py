from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from app.config import load_project_configs
from app.models import OutputDefaults
from app.validator import validate_defaults

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk
except ModuleNotFoundError as exc:  # pragma: no cover
    tk = None
    filedialog = None
    messagebox = None
    ttk = None
    TK_IMPORT_ERROR = exc
else:
    TK_IMPORT_ERROR = None

try:
    from PIL import ImageTk
except Exception as exc:  # pragma: no cover
    ImageTk = None
    IMAGETK_IMPORT_ERROR = exc
else:
    IMAGETK_IMPORT_ERROR = None

MIN_ZOOM = 20
MAX_ZOOM = 1000
ZOOMS = [20, 25, 33, 50, 67, 100, 200, 300, 400, 500, 600, 800, 1000]
MAX_W = 1200
MAX_H = 800
EDGE = 8
RESAMPLE = Image.Resampling.BILINEAR
NORMAL = "#4da6ff"
SELECTED = "#ffd666"
ACTIVE = "#ff4d4f"
DLG_W = 460
DLG_H = 220
DEFAULTS_DLG_W = 520
DEFAULTS_DLG_H = 300
EXPORT_DLG_W = 560
EXPORT_DLG_H = 420


@dataclass(slots=True)
class RegionDraft:
    name: str
    x: int
    y: int
    width: int
    height: int
    frame_count: int


@dataclass(slots=True)
class HistoryState:
    regions: list[RegionDraft]
    selected: int | None


@dataclass(slots=True)
class ProjectState:
    input_path: Path
    output_defaults: dict[str, object]
    source_image: Image.Image
    total_frames: int
    zoom: int
    scale: float
    cache: dict[int, tuple[Image.Image, ImageTk.PhotoImage]]
    preview_image: Image.Image
    photo: ImageTk.PhotoImage
    offset_x: float
    offset_y: float
    auto_center: bool
    regions: list[RegionDraft]
    selected: int | None
    undo_stack: list[HistoryState]
    redo_stack: list[HistoryState]
    dirty: bool


class RegionMetadataDialog:
    def __init__(self, parent: tk.Tk, name: str, frame_count: int, max_frames: int, existing: set[str]) -> None:
        self.parent = parent
        self.max_frames = max_frames
        self.existing = existing
        self.result: tuple[str, int] | None = None
        self.win = tk.Toplevel(parent)
        self.win.title("Region Settings")
        self.win.transient(parent)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        self.name_var = tk.StringVar(value=name)
        self.frame_var = tk.IntVar(value=frame_count)

        box = tk.Frame(self.win, padx=18, pady=16)
        box.pack(fill=tk.BOTH, expand=True)
        tk.Label(box, text="Region Name").grid(row=0, column=0, sticky="w")
        self.name_entry = tk.Entry(box, textvariable=self.name_var, width=36)
        self.name_entry.grid(row=1, column=0, sticky="ew", pady=(6, 14))
        tk.Label(box, text="Frame Count").grid(row=2, column=0, sticky="w")
        scale = tk.Scale(box, from_=1, to=max_frames, orient=tk.HORIZONTAL, variable=self.frame_var, showvalue=False, resolution=1, length=360)
        scale.grid(row=3, column=0, sticky="ew", pady=(6, 2))
        self.value = tk.Label(box, fg="#666666")
        self.value.grid(row=4, column=0, sticky="w", pady=(0, 16))
        self.frame_var.trace_add("write", self._update_value)
        self._update_value()
        btns = tk.Frame(box)
        btns.grid(row=5, column=0, sticky="e")
        tk.Button(btns, text="Cancel", width=10, command=self.cancel).pack(side=tk.LEFT, padx=(0, 8))
        tk.Button(btns, text="OK", width=10, command=self.submit).pack(side=tk.LEFT)
        box.columnconfigure(0, weight=1)
        self.win.bind("<Return>", self.submit)
        self.win.bind("<Escape>", self.cancel)
        self.win.update_idletasks()
        x = parent.winfo_rootx() + (max(parent.winfo_width(), 1) - DLG_W) // 2
        y = parent.winfo_rooty() + (max(parent.winfo_height(), 1) - DLG_H) // 2
        self.win.geometry(f"{DLG_W}x{DLG_H}+{x}+{y}")
        self.win.grab_set()
        self.name_entry.focus_set()
        self.name_entry.selection_range(0, tk.END)

    def _update_value(self, *_: object) -> None:
        self.value.configure(text=f"Frames: {int(self.frame_var.get())} / {self.max_frames}")

    def submit(self, _event: tk.Event | None = None) -> None:
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror("Invalid Name", "Region name must not be empty.", parent=self.win)
            return
        if name in self.existing:
            messagebox.showerror("Duplicate Name", f"A region named '{name}' already exists.", parent=self.win)
            return
        self.result = (name, int(self.frame_var.get()))
        self.win.destroy()

    def cancel(self, _event: tk.Event | None = None) -> None:
        self.result = None
        self.win.destroy()

    def show(self) -> tuple[str, int] | None:
        self.parent.wait_window(self.win)
        return self.result


class ProjectDefaultsDialog:
    def __init__(self, parent: tk.Tk, defaults: dict[str, object]) -> None:
        self.parent = parent
        self.result: dict[str, object] | None = None
        self.win = tk.Toplevel(parent)
        self.win.title("Project Defaults")
        self.win.transient(parent)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)
        self.frame_filename_var = tk.StringVar(value=str(defaults.get("frame_filename", "{frame:06d}")))
        self.export_gif_var = tk.BooleanVar(value=bool(defaults.get("export_gif", False)))
        self.gif_name_var = tk.StringVar(value=str(defaults.get("gif_name", "result.gif")))
        self.gif_frame_mode_var = tk.StringVar(value=str(defaults.get("gif_frame_mode", "composited")))

        box = tk.Frame(self.win, padx=18, pady=16)
        box.pack(fill=tk.BOTH, expand=True)
        tk.Label(box, text="Image Format").grid(row=0, column=0, sticky="w")
        tk.Label(box, text="png", fg="#666666").grid(row=0, column=1, sticky="w", pady=(0, 12))

        tk.Label(box, text="Frame Filename").grid(row=1, column=0, sticky="w")
        tk.Entry(box, textvariable=self.frame_filename_var, width=36).grid(row=1, column=1, sticky="ew", pady=(0, 12))

        tk.Label(box, text="GIF Name").grid(row=2, column=0, sticky="w")
        tk.Entry(box, textvariable=self.gif_name_var, width=36).grid(row=2, column=1, sticky="ew", pady=(0, 12))

        tk.Label(box, text="GIF Frame Mode").grid(row=3, column=0, sticky="w")
        ttk.Combobox(
            box,
            textvariable=self.gif_frame_mode_var,
            values=("composited", "raw"),
            state="readonly",
            width=24,
        ).grid(row=3, column=1, sticky="w", pady=(0, 12))

        tk.Checkbutton(box, text="Export GIF by default", variable=self.export_gif_var).grid(
            row=4, column=0, columnspan=2, sticky="w", pady=(0, 16)
        )

        btns = tk.Frame(box)
        btns.grid(row=5, column=0, columnspan=2, sticky="e")
        tk.Button(btns, text="Cancel", width=10, command=self.cancel).pack(side=tk.LEFT, padx=(0, 8))
        tk.Button(btns, text="OK", width=10, command=self.submit).pack(side=tk.LEFT)
        box.columnconfigure(1, weight=1)

        self.win.bind("<Return>", self.submit)
        self.win.bind("<Escape>", self.cancel)
        self.win.update_idletasks()
        x = parent.winfo_rootx() + (max(parent.winfo_width(), 1) - DEFAULTS_DLG_W) // 2
        y = parent.winfo_rooty() + (max(parent.winfo_height(), 1) - DEFAULTS_DLG_H) // 2
        self.win.geometry(f"{DEFAULTS_DLG_W}x{DEFAULTS_DLG_H}+{x}+{y}")
        self.win.grab_set()

    def submit(self, _event: tk.Event | None = None) -> None:
        defaults = OutputDefaults(
            image_format="png",
            frame_filename=self.frame_filename_var.get().strip(),
            export_gif=bool(self.export_gif_var.get()),
            gif_name=self.gif_name_var.get().strip(),
            gif_frame_mode=self.gif_frame_mode_var.get().strip(),
        )
        try:
            validate_defaults(defaults)
        except ValueError as exc:
            messagebox.showerror("Invalid Defaults", str(exc), parent=self.win)
            return
        self.result = {
            "image_format": defaults.image_format,
            "frame_filename": defaults.frame_filename,
            "export_gif": defaults.export_gif,
            "gif_name": defaults.gif_name,
            "gif_frame_mode": defaults.gif_frame_mode,
        }
        self.win.destroy()

    def cancel(self, _event: tk.Event | None = None) -> None:
        self.result = None
        self.win.destroy()

    def show(self) -> dict[str, object] | None:
        self.parent.wait_window(self.win)
        return self.result


class ProjectExportDialog:
    def __init__(self, parent: tk.Tk, project_names: list[str], current_index: int) -> None:
        self.parent = parent
        self.project_names = project_names
        self.current_index = current_index
        self.result: list[int] | None = None
        self.scope_var = tk.StringVar(value="current")
        self.checked_vars = [tk.BooleanVar(value=index == current_index) for index in range(len(project_names))]
        self.checkbuttons: list[tk.Checkbutton] = []

        self.win = tk.Toplevel(parent)
        self.win.title("Export Tabs")
        self.win.transient(parent)
        self.win.resizable(False, False)
        self.win.protocol("WM_DELETE_WINDOW", self.cancel)

        box = tk.Frame(self.win, padx=18, pady=16)
        box.pack(fill=tk.BOTH, expand=True)
        tk.Label(box, text="Export Scope").pack(anchor="w")
        tk.Radiobutton(box, text="Current Tab", variable=self.scope_var, value="current", command=self._apply_scope).pack(anchor="w", pady=(6, 0))
        tk.Radiobutton(box, text="All Tabs", variable=self.scope_var, value="all", command=self._apply_scope).pack(anchor="w", pady=(4, 0))
        tk.Radiobutton(box, text="Custom Selection", variable=self.scope_var, value="custom", command=self._apply_scope).pack(anchor="w", pady=(4, 10))

        self.list_frame = tk.LabelFrame(box, text="Projects", padx=10, pady=8)
        self.list_frame.pack(fill=tk.BOTH, expand=True)
        self.list_canvas = tk.Canvas(self.list_frame, highlightthickness=0, borderwidth=0, height=180)
        self.list_scrollbar = tk.Scrollbar(self.list_frame, orient=tk.VERTICAL, command=self.list_canvas.yview)
        self.list_canvas.configure(yscrollcommand=self.list_scrollbar.set)
        self.list_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.list_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.list_inner = tk.Frame(self.list_canvas)
        self.list_window = self.list_canvas.create_window((0, 0), window=self.list_inner, anchor="nw")
        self.list_inner.bind("<Configure>", self._on_list_inner_configure)
        self.list_canvas.bind("<Configure>", self._on_list_canvas_configure)
        self.list_canvas.bind("<MouseWheel>", self._on_list_wheel)
        self.list_canvas.bind("<Button-4>", self._on_list_wheel)
        self.list_canvas.bind("<Button-5>", self._on_list_wheel)
        for index, name in enumerate(project_names):
            button = tk.Checkbutton(self.list_inner, text=name, variable=self.checked_vars[index], anchor="w")
            button.pack(anchor="w", fill=tk.X)
            button.bind("<MouseWheel>", self._on_list_wheel)
            button.bind("<Button-4>", self._on_list_wheel)
            button.bind("<Button-5>", self._on_list_wheel)
            self.checkbuttons.append(button)

        btns = tk.Frame(box)
        btns.pack(fill=tk.X, pady=(14, 0))
        tk.Button(btns, text="Cancel", width=10, command=self.cancel).pack(side=tk.RIGHT)
        tk.Button(btns, text="Export", width=10, command=self.submit).pack(side=tk.RIGHT, padx=(0, 8))

        self.win.bind("<Return>", self.submit)
        self.win.bind("<Escape>", self.cancel)
        self.win.update_idletasks()
        x = parent.winfo_rootx() + (max(parent.winfo_width(), 1) - EXPORT_DLG_W) // 2
        y = parent.winfo_rooty() + (max(parent.winfo_height(), 1) - EXPORT_DLG_H) // 2
        self.win.geometry(f"{EXPORT_DLG_W}x{EXPORT_DLG_H}+{x}+{y}")
        self.win.grab_set()
        self._apply_scope()

    def _on_list_inner_configure(self, _event: tk.Event | None = None) -> None:
        self.list_canvas.configure(scrollregion=self.list_canvas.bbox("all"))

    def _on_list_canvas_configure(self, event: tk.Event) -> None:
        self.list_canvas.itemconfigure(self.list_window, width=event.width)

    def _on_list_wheel(self, event: tk.Event) -> str:
        if hasattr(event, "delta") and event.delta:
            step = -1 if event.delta > 0 else 1
        else:
            num = getattr(event, "num", None)
            step = -1 if num == 4 else 1
        self.list_canvas.yview_scroll(step, "units")
        return "break"

    def _apply_scope(self) -> None:
        scope = self.scope_var.get()
        custom = scope == "custom"
        for index, var in enumerate(self.checked_vars):
            if scope == "current":
                var.set(index == self.current_index)
            elif scope == "all":
                var.set(True)
        state = tk.NORMAL if custom else tk.DISABLED
        for button in self.checkbuttons:
            button.configure(state=state)

    def submit(self, _event: tk.Event | None = None) -> None:
        selected = [index for index, var in enumerate(self.checked_vars) if var.get()]
        if not selected:
            messagebox.showerror("No Tabs Selected", "Select at least one tab to export.", parent=self.win)
            return
        self.result = selected
        self.win.destroy()

    def cancel(self, _event: tk.Event | None = None) -> None:
        self.result = None
        self.win.destroy()

    def show(self) -> list[int] | None:
        self.parent.wait_window(self.win)
        return self.result


def _fit_percent(width: int, height: int, viewport_w: int, viewport_h: int) -> int:
    if width <= 0 or height <= 0:
        return 100
    scale = min(1.0, viewport_w / width, viewport_h / height)
    return max(MIN_ZOOM, min(MAX_ZOOM, int(round(scale * 100))))


class RegionSelectorApp:
    def __init__(self, root: tk.Tk, input_paths: list[Path], output_path: Path | None) -> None:
        self.root = root
        self.output_path = output_path
        self.projects = [self._build_project_state(path) for path in input_paths]
        if not self.projects:
            raise ValueError("No GIF files were provided.")
        self.active_project_index = 0
        self.global_dirty = False
        self._restore_project_state(self.projects[0])
        self.pending_history: HistoryState | None = None
        self.image_id: int | None = None
        self.current_id: int | None = None
        self.current_label_id: int | None = None
        self.region_rect_ids: list[int] = []
        self.region_label_ids: list[int] = []
        self.toolbar_id: int | None = None
        self.space = False
        self.drag_mode: str | None = None
        self.drag_start_source: tuple[float, float] | None = None
        self.current_region: RegionDraft | None = None
        self.drag_region_index: int | None = None
        self.drag_region_anchor: tuple[float, float] | None = None
        self.drag_resize_handle: str | None = None
        self.drag_region_origin: tuple[int, int, int, int] | None = None
        self.pan_start_pointer: tuple[int, int] | None = None
        self.pan_start_offset: tuple[float, float] | None = None
        self._load_existing_projects()
        self._restore_project_state(self.projects[self.active_project_index])
        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.update_idletasks()
        self._center_preview()
        self._refresh_list()
        self._refresh_info()
        self._redraw()
        self._set_title()

    @staticmethod
    def _load_preview(path: Path) -> tuple[Image.Image, int]:
        with Image.open(path) as img:
            img.seek(0)
            return img.convert("RGBA").copy(), max(1, getattr(img, "n_frames", 1))

    @staticmethod
    def _default_output_defaults() -> dict[str, object]:
        return {
            "image_format": "png",
            "frame_filename": "{frame:06d}",
            "export_gif": False,
            "gif_name": "result.gif",
            "gif_frame_mode": "composited",
        }

    def _build_project_state(self, input_path: Path) -> ProjectState:
        source_image, total_frames = self._load_preview(input_path)
        zoom = _fit_percent(source_image.width, source_image.height, MAX_W, MAX_H)
        scale = zoom / 100.0
        cache: dict[int, tuple[Image.Image, ImageTk.PhotoImage]] = {}
        preview_image, photo = self._create_preview(source_image, cache, zoom)
        return ProjectState(
            input_path=input_path,
            output_defaults=self._default_output_defaults(),
            source_image=source_image,
            total_frames=total_frames,
            zoom=zoom,
            scale=scale,
            cache=cache,
            preview_image=preview_image,
            photo=photo,
            offset_x=0.0,
            offset_y=0.0,
            auto_center=True,
            regions=[],
            selected=None,
            undo_stack=[],
            redo_stack=[],
            dirty=False,
        )

    @staticmethod
    def _create_preview(
        source_image: Image.Image,
        cache: dict[int, tuple[Image.Image, ImageTk.PhotoImage]],
        zoom: int,
    ) -> tuple[Image.Image, ImageTk.PhotoImage]:
        cached = cache.get(zoom)
        if cached is not None:
            return cached
        scale = zoom / 100.0
        if scale == 1.0:
            image = source_image
        else:
            image = source_image.resize(
                (
                    max(1, int(round(source_image.width * scale))),
                    max(1, int(round(source_image.height * scale))),
                ),
                RESAMPLE,
            )
        photo = ImageTk.PhotoImage(image)
        cache[zoom] = (image, photo)
        return image, photo

    def _store_project_state(self, index: int) -> None:
        project = self.projects[index]
        project.output_defaults = dict(self.output_defaults)
        project.zoom = self.zoom
        project.scale = self.scale
        project.cache = self.cache
        project.preview_image = self.preview_image
        project.photo = self.photo
        project.offset_x = self.offset_x
        project.offset_y = self.offset_y
        project.auto_center = self.auto_center
        project.regions = [RegionDraft(r.name, r.x, r.y, r.width, r.height, r.frame_count) for r in self.regions]
        project.selected = self.selected
        project.undo_stack = list(self.undo_stack)
        project.redo_stack = list(self.redo_stack)

    def _restore_project_state(self, project: ProjectState) -> None:
        self.input_path = project.input_path
        self.output_defaults = dict(project.output_defaults)
        self.source_image = project.source_image
        self.total_frames = project.total_frames
        self.zoom = project.zoom
        self.scale = project.scale
        self.cache = project.cache
        self.preview_image = project.preview_image
        self.photo = project.photo
        self.offset_x = project.offset_x
        self.offset_y = project.offset_y
        self.auto_center = project.auto_center
        self.regions = [RegionDraft(r.name, r.x, r.y, r.width, r.height, r.frame_count) for r in project.regions]
        self.selected = project.selected
        self.undo_stack = list(project.undo_stack)
        self.redo_stack = list(project.redo_stack)

    def _has_unsaved_changes(self) -> bool:
        return self.global_dirty or any(project.dirty for project in self.projects)

    def _mark_project_dirty(self, index: int | None = None) -> None:
        target = self.active_project_index if index is None else index
        if 0 <= target < len(self.projects):
            self.projects[target].dirty = True
        self._refresh_tab_titles()
        self._refresh_info()
        self._set_title()

    def _mark_global_dirty(self) -> None:
        self.global_dirty = True
        self._refresh_tab_titles()
        self._refresh_info()
        self._set_title()

    def _clear_saved_state(self) -> None:
        self.global_dirty = False
        for project in self.projects:
            project.dirty = False
        self._refresh_tab_titles()
        self._refresh_info()
        self._set_title()

    def _set_title(self) -> None:
        unsaved = " [Unsaved]" if self._has_unsaved_changes() else ""
        self.root.title(
            f"GIF Region Selector{unsaved} - {self.input_path.name} ({self.active_project_index + 1}/{len(self.projects)})"
        )

    def _get_preview(self, zoom: int) -> tuple[Image.Image, ImageTk.PhotoImage]:
        return self._create_preview(self.source_image, self.cache, zoom)

    def _build(self) -> None:
        self.notebook = ttk.Notebook(self.root)
        self.tab_frames: list[tk.Frame] = []
        for project in self.projects:
            frame = tk.Frame(self.notebook)
            self.notebook.add(frame, text="")
            self.tab_frames.append(frame)
        self.notebook.pack(fill=tk.X, padx=8, pady=(8, 0))
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_change)
        self.notebook.select(self.active_project_index)
        self._refresh_tab_titles()

        wrap = tk.Frame(self.root)
        wrap.pack(fill=tk.BOTH, expand=True)
        side = tk.Frame(wrap, padx=8, pady=8)
        side.pack(side=tk.RIGHT, fill=tk.Y)
        self.project_info = tk.Label(side, justify=tk.LEFT, anchor="w")
        self.project_info.pack(fill=tk.X)
        self.info = tk.Label(side, justify=tk.LEFT, anchor="w")
        self.info.pack(fill=tk.X, pady=(8, 0))
        project_nav = tk.Frame(side)
        project_nav.pack(fill=tk.X, pady=(12, 0))
        tk.Button(project_nav, text="Prev Tab", command=self.prev_tab).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        tk.Button(project_nav, text="Next Tab", command=self.next_tab).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))
        project_order = tk.Frame(side)
        project_order.pack(fill=tk.X, pady=(8, 0))
        tk.Button(project_order, text="Move Left", command=self.move_current_project_left).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        tk.Button(project_order, text="Move Right", command=self.move_current_project_right).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))
        project_add = tk.Frame(side)
        project_add.pack(fill=tk.X, pady=(8, 0))
        tk.Button(project_add, text="Add GIFs", command=self.add_gifs).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        tk.Button(project_add, text="Add Folder", command=self.add_folder).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))
        tk.Button(side, text="Project Defaults", command=self.edit_project_defaults).pack(fill=tk.X, pady=(8, 0))
        tk.Button(side, text="Remove Current Tab", command=self.remove_current_project).pack(fill=tk.X, pady=(8, 0))
        tk.Label(side, text="Regions").pack(anchor="w", pady=(12, 4))
        list_wrap = tk.Frame(side)
        list_wrap.pack(fill=tk.BOTH, expand=True)
        self.listbox = tk.Listbox(list_wrap, width=42, height=8, takefocus=0)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.list_scrollbar = tk.Scrollbar(list_wrap, orient=tk.VERTICAL, command=self.listbox.yview)
        self.list_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.configure(yscrollcommand=self.list_scrollbar.set)
        action_wrap = tk.Frame(side)
        action_wrap.pack(fill=tk.X, pady=(8, 0))
        tk.Button(action_wrap, text="Edit Selected", command=self.edit_selected_region).pack(fill=tk.X)
        tk.Button(action_wrap, text="Delete Selected", command=self.delete_selected_region).pack(fill=tk.X, pady=(8, 0))
        tk.Button(action_wrap, text="Clear All", command=self.clear_regions).pack(fill=tk.X, pady=(6, 0))
        tk.Button(action_wrap, text="Center View", command=self.center_view).pack(fill=tk.X, pady=(6, 0))
        tk.Button(action_wrap, text="Export Tabs", command=self.export_tabs).pack(fill=tk.X, pady=(6, 0))
        tk.Button(action_wrap, text="Save Config", command=self.save_config).pack(fill=tk.X, pady=(18, 0))

        canvas_wrap = tk.Frame(wrap, padx=8, pady=8)
        canvas_wrap.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(
            canvas_wrap,
            width=min(self.preview_image.width, MAX_W),
            height=min(self.preview_image.height, MAX_H),
            cursor="crosshair",
            highlightthickness=1,
            highlightbackground="#999999",
            background="#1f1f1f",
        )
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.toolbar = tk.Frame(self.canvas, padx=10, pady=6, bg="#2b2b2b", highlightthickness=1, highlightbackground="#666666")
        tk.Button(self.toolbar, text="100%", command=self.reset_zoom).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(self.toolbar, text="居中", command=self.center_view).pack(side=tk.LEFT, padx=(0, 6))
        tk.Button(self.toolbar, text="适配屏幕", command=self.fit_to_view).pack(side=tk.LEFT)
        self.toolbar_id = self.canvas.create_window(0, 12, window=self.toolbar, anchor=tk.N, state="hidden")

        self.listbox.bind("<<ListboxSelect>>", self._on_list_select)
        self.listbox.bind("<Double-Button-1>", self._on_list_double)
        self.listbox.bind("<MouseWheel>", lambda e: "break")
        self.listbox.bind("<Button-4>", lambda e: "break")
        self.listbox.bind("<Button-5>", lambda e: "break")
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Double-Button-1>", self._on_canvas_double)
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", lambda _e: self._update_cursor())
        self.canvas.bind("<Configure>", self._on_configure)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", self._on_wheel)
        self.canvas.bind("<Button-5>", self._on_wheel)

        self._bind_edit_keys(self.root)
        self._bind_edit_keys(self.canvas)
        self._bind_edit_keys(self.listbox)
        self.root.bind("<KeyPress-space>", self._on_space_press)
        self.root.bind("<KeyRelease-space>", self._on_space_release)
        self.root.bind("<Escape>", lambda e: self._cancel_active_operation())
        self.root.focus_set()

    def _resolve_saved_input(self, candidate: Path) -> Path:
        if candidate.is_absolute() or self.output_path is None:
            return candidate
        return (self.output_path.parent / candidate).resolve()

    def _saved_projects_by_input(self) -> dict[Path, object]:
        if self.output_path is None or not self.output_path.exists():
            return {}
        saved_projects = load_project_configs(self.output_path)
        by_input: dict[Path, object] = {}
        for item in saved_projects:
            if item.input_path is None:
                continue
            by_input[self._resolve_saved_input(Path(item.input_path))] = item
        return by_input

    def _apply_saved_project(self, project: ProjectState, saved: object) -> None:
        project.output_defaults = {
            "image_format": saved.defaults.image_format,
            "frame_filename": saved.defaults.frame_filename,
            "export_gif": saved.defaults.export_gif,
            "gif_name": saved.defaults.gif_name,
            "gif_frame_mode": saved.defaults.gif_frame_mode,
        }
        project.regions = []
        for region in saved.regions:
            frame_count = project.total_frames if region.frame_count is None else max(1, min(region.frame_count, project.total_frames))
            x = max(0, min(region.x, project.source_image.width - 1))
            y = max(0, min(region.y, project.source_image.height - 1))
            width = max(1, min(region.width, project.source_image.width - x))
            height = max(1, min(region.height, project.source_image.height - y))
            project.regions.append(
                RegionDraft(
                    name=region.name,
                    x=x,
                    y=y,
                    width=width,
                    height=height,
                    frame_count=frame_count,
                )
            )
        project.selected = 0 if project.regions else None

    def _load_existing_projects(self) -> None:
        by_input = self._saved_projects_by_input()
        for project in self.projects:
            saved = by_input.get(project.input_path.resolve())
            if saved is None:
                continue
            self._apply_saved_project(project, saved)
            project.dirty = False

    def _on_tab_change(self, _event: tk.Event) -> None:
        next_index = int(self.notebook.index(self.notebook.select()))
        if next_index == self.active_project_index:
            return
        self._store_project_state(self.active_project_index)
        self.pending_history = None
        self.drag_mode = None
        self.current_region = None
        self.drag_start_source = None
        self.drag_region_index = None
        self.drag_region_anchor = None
        self.drag_resize_handle = None
        self.drag_region_origin = None
        self.pan_start_pointer = None
        self.pan_start_offset = None
        self.active_project_index = next_index
        self._restore_project_state(self.projects[next_index])
        if self.auto_center:
            self._center_preview()
        self._delete_current()
        self._refresh_list()
        self._refresh_info()
        self._refresh_tab_titles()
        self._redraw()
        self._set_title()

    def _refresh_tab_titles(self) -> None:
        if not hasattr(self, "notebook"):
            return
        for index, project in enumerate(self.projects):
            region_count = len(self.regions) if index == self.active_project_index else len(project.regions)
            dirty_prefix = "* " if project.dirty else ""
            suffix = " (empty)" if region_count == 0 else f" [{region_count}]"
            self.notebook.tab(index, text=f"{dirty_prefix}{project.input_path.name}{suffix}")

    def _refresh_project_info(self) -> None:
        empty_count = sum(1 for project in self.projects if not project.regions)
        dirty_count = sum(1 for project in self.projects if project.dirty)
        self.project_info.configure(
            text=(
                f"Project: {self.active_project_index + 1} / {len(self.projects)}\n"
                f"Total Projects: {len(self.projects)}\n"
                f"Empty Projects: {empty_count}\n"
                f"Unsaved Projects: {dirty_count}\n"
                f"Session Dirty: {'yes' if self._has_unsaved_changes() else 'no'}\n"
                f"Defaults: {self.output_defaults['frame_filename']} | "
                f"GIF={'on' if self.output_defaults['export_gif'] else 'off'} | "
                f"Mode={self.output_defaults['gif_frame_mode']}"
            )
        )

    def _switch_tab(self, index: int) -> None:
        if index < 0 or index >= len(self.projects):
            return
        self.notebook.select(index)

    def prev_tab(self) -> None:
        if self.active_project_index > 0:
            self._switch_tab(self.active_project_index - 1)

    def next_tab(self) -> None:
        if self.active_project_index < len(self.projects) - 1:
            self._switch_tab(self.active_project_index + 1)

    def move_current_project_left(self) -> None:
        self._move_current_project(-1)

    def move_current_project_right(self) -> None:
        self._move_current_project(1)

    def _move_current_project(self, direction: int) -> None:
        current_index = self.active_project_index
        new_index = current_index + direction
        if new_index < 0 or new_index >= len(self.projects):
            return
        self._store_project_state(current_index)
        self.projects[current_index], self.projects[new_index] = self.projects[new_index], self.projects[current_index]
        self.tab_frames[current_index], self.tab_frames[new_index] = self.tab_frames[new_index], self.tab_frames[current_index]
        self.notebook.insert(new_index, self.tab_frames[new_index])
        self.active_project_index = new_index
        self._restore_project_state(self.projects[new_index])
        self._refresh_tab_titles()
        self._refresh_info()
        self._redraw()
        self._set_title()
        self.notebook.select(new_index)
        self._mark_global_dirty()

    def add_gifs(self) -> None:
        chosen = filedialog.askopenfilenames(
            title="Add GIF files",
            filetypes=[("GIF files", "*.gif"), ("All files", "*.*")],
        )
        if not chosen:
            return
        self._add_project_inputs([Path(path) for path in chosen])

    def add_folder(self) -> None:
        chosen = filedialog.askdirectory(title="Add folder containing GIF files")
        if not chosen:
            return
        self._add_project_inputs([Path(chosen)])

    def _add_project_inputs(self, raw_paths: list[Path]) -> None:
        expanded = _expand_input_paths(raw_paths)
        existing = {project.input_path.resolve() for project in self.projects}
        saved_by_input = self._saved_projects_by_input()
        added = 0
        duplicate_names: list[str] = []
        first_new_index: int | None = None

        for path in expanded:
            resolved = path.resolve()
            if resolved in existing:
                duplicate_names.append(path.name)
                continue
            project = self._build_project_state(resolved)
            saved = saved_by_input.get(resolved)
            if saved is not None:
                self._apply_saved_project(project, saved)
            self.projects.append(project)
            existing.add(resolved)
            added += 1
            if first_new_index is None:
                first_new_index = len(self.projects) - 1
            frame = tk.Frame(self.notebook)
            self.notebook.add(frame, text="")
            self.tab_frames.append(frame)

        if added == 0:
            if duplicate_names:
                messagebox.showinfo(
                    "No New GIFs",
                    "All selected GIFs are already open.\n\n" + "\n".join(f"- {name}" for name in duplicate_names),
                    parent=self.root,
                )
            return

        self._refresh_tab_titles()
        self._refresh_info()
        self._mark_global_dirty()
        if first_new_index is not None:
            self._switch_tab(first_new_index)

        if duplicate_names:
            messagebox.showinfo(
                "Some GIFs Were Skipped",
                "These GIFs were already open and were skipped:\n\n" + "\n".join(f"- {name}" for name in duplicate_names),
                parent=self.root,
            )

    def remove_current_project(self) -> None:
        if len(self.projects) == 1:
            messagebox.showwarning("Cannot Remove", "At least one project tab must remain open.")
            return
        project = self.projects[self.active_project_index]
        if not messagebox.askyesno(
            "Remove Project",
            f"Remove current project tab?\n\n{project.input_path.name}",
            parent=self.root,
        ):
            return
        current_index = self.active_project_index
        self.projects.pop(current_index)
        self.tab_frames.pop(current_index)
        self.notebook.forget(current_index)
        next_index = min(current_index, len(self.projects) - 1)
        self.active_project_index = next_index
        self._restore_project_state(self.projects[next_index])
        if self.auto_center:
            self._center_preview()
        self._delete_current()
        self._refresh_list()
        self._refresh_info()
        self._refresh_tab_titles()
        self._redraw()
        self._set_title()
        self.notebook.select(next_index)
        self._mark_global_dirty()

    def edit_project_defaults(self) -> None:
        result = ProjectDefaultsDialog(self.root, self.output_defaults).show()
        if result is None:
            return
        self.output_defaults = result
        self.projects[self.active_project_index].output_defaults = dict(result)
        self._mark_project_dirty()

    def _bind_edit_keys(self, widget: tk.Misc) -> None:
        widget.bind("<Up>", lambda e: self._nudge_selected(0, -1))
        widget.bind("<Down>", lambda e: self._nudge_selected(0, 1))
        widget.bind("<Left>", lambda e: self._nudge_selected(-1, 0))
        widget.bind("<Right>", lambda e: self._nudge_selected(1, 0))
        widget.bind("<Shift-Up>", lambda e: self._nudge_selected(0, -10))
        widget.bind("<Shift-Down>", lambda e: self._nudge_selected(0, 10))
        widget.bind("<Shift-Left>", lambda e: self._nudge_selected(-10, 0))
        widget.bind("<Shift-Right>", lambda e: self._nudge_selected(10, 0))
        widget.bind("<Alt-Up>", lambda e: self._resize_selected_by_keyboard(0, -1))
        widget.bind("<Alt-Down>", lambda e: self._resize_selected_by_keyboard(0, 1))
        widget.bind("<Alt-Left>", lambda e: self._resize_selected_by_keyboard(-1, 0))
        widget.bind("<Alt-Right>", lambda e: self._resize_selected_by_keyboard(1, 0))
        widget.bind("<Shift-Alt-Up>", lambda e: self._resize_selected_by_keyboard(0, -10))
        widget.bind("<Shift-Alt-Down>", lambda e: self._resize_selected_by_keyboard(0, 10))
        widget.bind("<Shift-Alt-Left>", lambda e: self._resize_selected_by_keyboard(-10, 0))
        widget.bind("<Shift-Alt-Right>", lambda e: self._resize_selected_by_keyboard(10, 0))
        widget.bind("<Delete>", lambda e: self._delete_selected_shortcut())
        widget.bind("<BackSpace>", lambda e: self._delete_selected_shortcut())
        widget.bind("<Control-d>", lambda e: self._duplicate_selected())
        widget.bind("<Control-D>", lambda e: self._duplicate_selected())
        widget.bind("<Control-z>", lambda e: self._undo())
        widget.bind("<Control-Z>", lambda e: self._undo())
        widget.bind("<Control-y>", lambda e: self._redo())
        widget.bind("<Control-Y>", lambda e: self._redo())

    def _on_press(self, event: tk.Event) -> None:
        self.canvas.focus_set()
        if self.space:
            self.drag_mode = "pan"
            self.pan_start_pointer = (event.x, event.y)
            self.pan_start_offset = (self.offset_x, self.offset_y)
            self._update_cursor(event.x, event.y)
            return
        hit_idx, hit_handle = self._hit_test(float(event.x), float(event.y))
        if hit_idx is not None and hit_handle is not None:
            self._select(hit_idx, True)
            self.drag_mode = "resize"
            self.drag_region_index = hit_idx
            self.drag_resize_handle = hit_handle
            r = self.regions[hit_idx]
            self.drag_region_origin = (r.x, r.y, r.width, r.height)
            self.pending_history = self._snapshot()
            self._update_cursor(event.x, event.y)
            return
        idx = self._find_region(float(event.x), float(event.y))
        if idx is not None:
            self._select(idx, True)
            self.drag_mode = "move"
            self.drag_region_index = idx
            self.drag_region_anchor = self._canvas_to_source(float(event.x), float(event.y))
            self.pending_history = self._snapshot()
            self._update_cursor(event.x, event.y)
            return
        self._select(None, True)
        self.drag_mode = "draw"
        self.drag_start_source = self._canvas_to_source(float(event.x), float(event.y))
        self.current_region = RegionDraft("", 0, 0, 1, 1, self.total_frames)
        self._update_current_rect(self.drag_start_source, self.drag_start_source)
        self._redraw_current()

    def _on_drag(self, event: tk.Event) -> None:
        if self.drag_mode == "pan":
            self._drag_pan(event)
            return
        if self.drag_mode == "move":
            self._drag_move(event)
            return
        if self.drag_mode == "resize":
            self._drag_resize(event)
            return
        if self.drag_mode != "draw" or self.drag_start_source is None:
            return
        self._update_current_rect(self.drag_start_source, self._canvas_to_source(float(event.x), float(event.y)))
        self._redraw_current()

    def _on_release(self, event: tk.Event) -> None:
        if self.drag_mode in {"move", "resize"}:
            self._finalize_pending_history()
            self.drag_mode = None
            self.drag_region_index = None
            self.drag_region_anchor = None
            self.drag_resize_handle = None
            self.drag_region_origin = None
            self._refresh_list()
            self._update_cursor(event.x, event.y)
            return
        if self.drag_mode == "pan":
            self.drag_mode = None
            self.pan_start_pointer = None
            self.pan_start_offset = None
            self._update_cursor(event.x, event.y)
            return
        if self.drag_mode != "draw" or self.current_region is None:
            self.drag_mode = None
            return
        region = self.current_region
        self.drag_mode = None
        self.drag_start_source = None
        self.current_region = None
        if region.width < 2 or region.height < 2:
            self._delete_current()
            self._update_cursor(event.x, event.y)
            return
        result = self._prompt_region_metadata(f"region_{len(self.regions) + 1}", self.total_frames, None)
        if result is None:
            self._delete_current()
            self._update_cursor(event.x, event.y)
            return
        self._record_history()
        region.name, region.frame_count = result
        self.regions.append(region)
        self.selected = len(self.regions) - 1
        self._delete_current()
        self._refresh_list()
        self._redraw_regions()
        self._select(self.selected, True)
        self._update_cursor(event.x, event.y)

    def _on_canvas_double(self, event: tk.Event) -> None:
        idx = self._find_region(float(event.x), float(event.y))
        if idx is None:
            return
        self._select(idx, True)
        self.edit_selected_region()

    def _on_motion(self, event: tk.Event) -> None:
        self._update_cursor(event.x, event.y)

    def _on_configure(self, _event: tk.Event) -> None:
        if self.auto_center:
            self._center_preview()
        self._position_toolbar()
        self._redraw()

    def _on_list_select(self, _event: tk.Event) -> None:
        self._select(self.listbox.curselection()[0] if self.listbox.curselection() else None, False)
        self.root.focus_set()

    def _on_list_double(self, _event: tk.Event) -> None:
        self.edit_selected_region()

    def _on_wheel(self, event: tk.Event) -> None:
        if self.drag_mode in {"pan", "draw", "move", "resize"}:
            return
        if hasattr(event, "delta") and event.delta:
            zoom_in = event.delta > 0
        else:
            zoom_in = getattr(event, "num", None) == 4
        levels = sorted(set(ZOOMS + [self.zoom]))
        idx = levels.index(self.zoom)
        next_zoom = levels[min(idx + 1, len(levels) - 1)] if zoom_in else levels[max(idx - 1, 0)]
        if next_zoom != self.zoom:
            self._set_zoom(next_zoom, True)
            self._update_cursor(event.x, event.y)

    def _on_space_press(self, _event: tk.Event) -> None:
        self.space = True
        if self.toolbar_id is not None:
            self.canvas.itemconfigure(self.toolbar_id, state="normal")
            self._position_toolbar()
            self.canvas.tag_raise(self.toolbar_id)
        self._update_cursor()

    def _on_space_release(self, _event: tk.Event) -> None:
        self.space = False
        if self.toolbar_id is not None:
            self.canvas.itemconfigure(self.toolbar_id, state="hidden")
        self._update_cursor()

    def edit_selected_region(self) -> None:
        idx = self._active_region_index()
        if idx is None:
            return
        region = self.regions[idx]
        result = self._prompt_region_metadata(region.name, region.frame_count, idx)
        if result is None:
            return
        self._record_history()
        region.name, region.frame_count = result
        self.selected = idx
        self._refresh_list()
        self._redraw_regions()
        self._select(self.selected, True)

    def delete_selected_region(self) -> None:
        self._delete_selected_shortcut()

    def clear_regions(self) -> None:
        if not self.regions:
            return
        self._record_history()
        self.regions.clear()
        self.selected = None
        self._refresh_list()
        self._redraw_regions()

    def center_view(self) -> None:
        self.auto_center = True
        self._center_preview()
        self._redraw()

    def reset_zoom(self) -> None:
        self._set_zoom(100, True)

    def fit_to_view(self) -> None:
        self._set_zoom(self._fit_zoom_percent(), False)

    def save_config(self) -> None:
        target = self.output_path
        if target is None:
            chosen = filedialog.asksaveasfilename(
                title="Save regions config",
                defaultextension=".json",
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
                initialfile="regions.json",
            )
            if not chosen:
                return
            target = Path(chosen)
        self.output_path = target
        self._store_project_state(self.active_project_index)
        if not any(project.regions for project in self.projects):
            messagebox.showwarning("No Regions", "Create at least one region before saving.")
            return
        empty_projects = [project.input_path.name for project in self.projects if not project.regions]
        if empty_projects:
            names = "\n".join(f"- {name}" for name in empty_projects)
            if not messagebox.askyesno(
                "Empty Projects",
                "Some project tabs have no regions and will be saved as empty entries.\n\n"
                f"{names}\n\nContinue saving?",
                parent=self.root,
            ):
                return
        payload = []
        for project in self.projects:
            payload.append(
                {
                    "input": self._serialize_input_path(project.input_path, target.parent),
                    "version": 1,
                    "defaults": project.output_defaults,
                    "regions": [
                        {
                            "name": region.name,
                            "x": region.x,
                            "y": region.y,
                            "width": region.width,
                            "height": region.height,
                            "frame_count": region.frame_count,
                        }
                        for region in project.regions
                    ],
                }
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        self._clear_saved_state()
        messagebox.showinfo("Saved", f"Config saved to:\n{target}")

    def export_tabs(self) -> None:
        self._store_project_state(self.active_project_index)
        selected_indexes = ProjectExportDialog(
            self.root,
            [project.input_path.name for project in self.projects],
            self.active_project_index,
        ).show()
        if selected_indexes is None:
            return
        chosen = filedialog.asksaveasfilename(
            title="Export selected tabs",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            initialfile="projects.export.json",
        )
        if not chosen:
            return
        target = Path(chosen)
        payload = [
            {
                "input": self._serialize_input_path(self.projects[index].input_path, target.parent),
                "version": 1,
                "defaults": self.projects[index].output_defaults,
                "regions": [
                    {
                        "name": region.name,
                        "x": region.x,
                        "y": region.y,
                        "width": region.width,
                        "height": region.height,
                        "frame_count": region.frame_count,
                    }
                    for region in self.projects[index].regions
                ],
            }
            for index in selected_indexes
        ]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        messagebox.showinfo("Exported", f"Exported {len(selected_indexes)} tab(s) to:\n{target}")

    @staticmethod
    def _serialize_input_path(input_path: Path, base_dir: Path) -> str:
        try:
            return os.path.relpath(input_path.resolve(), base_dir.resolve())
        except ValueError:
            return str(input_path.resolve())

    def _refresh_info(self) -> None:
        self._refresh_project_info()
        self.info.configure(
            text=(
                f"Source: {self.input_path.name}\n"
                f"Canvas: {self.source_image.width}x{self.source_image.height}\n"
                f"Frames: {self.total_frames}\n"
                f"Zoom: {self.zoom}%\n"
                "Space + drag: pan\n"
                "Mouse wheel: zoom"
            )
        )

    def _redraw(self) -> None:
        if self.image_id is None:
            self.image_id = self.canvas.create_image(self.offset_x, self.offset_y, image=self.photo, anchor=tk.NW)
        else:
            self.canvas.itemconfigure(self.image_id, image=self.photo)
            self.canvas.coords(self.image_id, self.offset_x, self.offset_y)
        self._position_toolbar()
        self._redraw_regions()
        self._redraw_current()
        if self.toolbar_id is not None:
            self.canvas.tag_raise(self.toolbar_id)

    def _redraw_regions(self) -> None:
        for rid in self.region_rect_ids:
            self.canvas.delete(rid)
        for tid in self.region_label_ids:
            self.canvas.delete(tid)
        self.region_rect_ids = []
        self.region_label_ids = []
        for idx, region in enumerate(self.regions):
            rid = self.canvas.create_rectangle(0, 0, 0, 0, outline=SELECTED if idx == self.selected else NORMAL, width=3 if idx == self.selected else 2)
            self._draw_region(region, rid)
            self.region_rect_ids.append(rid)
            label_id = self.canvas.create_text(0, 0, text="", anchor=tk.SW, fill=SELECTED if idx == self.selected else NORMAL, font=("Segoe UI", 9, "bold"))
            self._draw_region_label(region, label_id)
            self.region_label_ids.append(label_id)

    def _redraw_current(self) -> None:
        if self.current_region is None:
            self._delete_current()
            return
        if self.current_id is None:
            self.current_id = self.canvas.create_rectangle(0, 0, 0, 0, outline=ACTIVE, width=2)
        else:
            self.canvas.itemconfigure(self.current_id, outline=ACTIVE, width=2)
        self._draw_region(self.current_region, self.current_id)
        if self.current_label_id is None:
            self.current_label_id = self.canvas.create_text(0, 0, text="", anchor=tk.SW, fill=ACTIVE, font=("Segoe UI", 9, "bold"))
        self._draw_current_label(self.current_region, self.current_label_id)

    def _delete_current(self) -> None:
        if self.current_id is not None:
            self.canvas.delete(self.current_id)
            self.current_id = None
        if self.current_label_id is not None:
            self.canvas.delete(self.current_label_id)
            self.current_label_id = None

    def _update_current_rect(self, start: tuple[float, float], end: tuple[float, float]) -> None:
        left, top = min(start[0], end[0]), min(start[1], end[1])
        right, bottom = max(start[0], end[0]), max(start[1], end[1])
        x = min(int(round(left)), self.source_image.width - 1)
        y = min(int(round(top)), self.source_image.height - 1)
        width = min(max(1, int(round(right - left))), self.source_image.width - x)
        height = min(max(1, int(round(bottom - top))), self.source_image.height - y)
        self.current_region = RegionDraft("", x, y, width, height, self.total_frames)

    def _region_bounds(self, region: RegionDraft) -> tuple[float, float, float, float]:
        return (
            self.offset_x + region.x * self.scale,
            self.offset_y + region.y * self.scale,
            self.offset_x + (region.x + region.width) * self.scale,
            self.offset_y + (region.y + region.height) * self.scale,
        )

    def _draw_region(self, region: RegionDraft, rid: int) -> None:
        self.canvas.coords(rid, *self._region_bounds(region))

    def _draw_region_label(self, region: RegionDraft, tid: int) -> None:
        left, top, _right, _bottom = self._region_bounds(region)
        self.canvas.coords(tid, left + 4, max(top - 4, 12))
        self.canvas.itemconfigure(tid, text=f"{region.name} [{region.frame_count}]")

    def _draw_current_label(self, region: RegionDraft, tid: int) -> None:
        left, top, _right, _bottom = self._region_bounds(region)
        label = region.name if region.name else f"{region.width}x{region.height}"
        self.canvas.coords(tid, left + 4, max(top - 4, 12))
        self.canvas.itemconfigure(tid, text=label)

    def _canvas_to_source(self, cx: float, cy: float) -> tuple[float, float]:
        return (
            max(0.0, min((cx - self.offset_x) / self.scale, float(self.source_image.width))),
            max(0.0, min((cy - self.offset_y) / self.scale, float(self.source_image.height))),
        )

    def _center_preview(self) -> None:
        self.offset_x = (max(self.canvas.winfo_width(), 1) - self.preview_image.width) / 2.0
        self.offset_y = (max(self.canvas.winfo_height(), 1) - self.preview_image.height) / 2.0

    def _position_toolbar(self) -> None:
        if self.toolbar_id is not None:
            self.canvas.coords(self.toolbar_id, self.canvas.winfo_width() / 2.0, 12)

    def _point_in_preview(self, cx: float, cy: float) -> bool:
        return self.offset_x <= cx <= self.offset_x + self.preview_image.width and self.offset_y <= cy <= self.offset_y + self.preview_image.height

    def _find_region(self, cx: float, cy: float) -> int | None:
        if not self._point_in_preview(cx, cy):
            return None
        sx, sy = self._canvas_to_source(cx, cy)
        for idx in range(len(self.regions) - 1, -1, -1):
            r = self.regions[idx]
            if r.x <= sx <= r.x + r.width and r.y <= sy <= r.y + r.height:
                return idx
        return None

    def _hit_test(self, cx: float, cy: float) -> tuple[int | None, str | None]:
        if not self._point_in_preview(cx, cy):
            return None, None
        for idx in range(len(self.regions) - 1, -1, -1):
            left, top, right, bottom = self._region_bounds(self.regions[idx])
            if not (left <= cx <= right and top <= cy <= bottom):
                continue
            nl, nr = abs(cx - left) <= EDGE, abs(cx - right) <= EDGE
            nt, nb = abs(cy - top) <= EDGE, abs(cy - bottom) <= EDGE
            if nl and nt:
                return idx, "nw"
            if nr and nt:
                return idx, "ne"
            if nl and nb:
                return idx, "sw"
            if nr and nb:
                return idx, "se"
            if nt:
                return idx, "n"
            if nb:
                return idx, "s"
            if nl:
                return idx, "w"
            if nr:
                return idx, "e"
            return idx, None
        return None, None

    def _drag_move(self, event: tk.Event) -> None:
        if self.drag_region_index is None or self.drag_region_anchor is None:
            return
        sx, sy = self._canvas_to_source(float(event.x), float(event.y))
        dx = int(round(sx - self.drag_region_anchor[0]))
        dy = int(round(sy - self.drag_region_anchor[1]))
        if dx == 0 and dy == 0:
            return
        r = self.regions[self.drag_region_index]
        r.x = max(0, min(r.x + dx, self.source_image.width - r.width))
        r.y = max(0, min(r.y + dy, self.source_image.height - r.height))
        self.drag_region_anchor = (sx, sy)
        self._redraw_regions()
        self._refresh_list()
        self._select(self.drag_region_index, True)

    def _drag_resize(self, event: tk.Event) -> None:
        if self.drag_region_index is None or self.drag_resize_handle is None or self.drag_region_origin is None:
            return
        sx, sy = self._canvas_to_source(float(event.x), float(event.y))
        ox, oy, ow, oh = self.drag_region_origin
        right, bottom = ox + ow, oy + oh
        left, top = ox, oy
        if "w" in self.drag_resize_handle:
            left = max(0, min(int(round(sx)), right - 1))
        if "e" in self.drag_resize_handle:
            right = min(self.source_image.width, max(int(round(sx)), ox + 1))
        if "n" in self.drag_resize_handle:
            top = max(0, min(int(round(sy)), bottom - 1))
        if "s" in self.drag_resize_handle:
            bottom = min(self.source_image.height, max(int(round(sy)), oy + 1))
        r = self.regions[self.drag_region_index]
        r.x, r.y, r.width, r.height = left, top, right - left, bottom - top
        self._redraw_regions()
        self._refresh_list()
        self._select(self.drag_region_index, True)

    def _drag_pan(self, event: tk.Event) -> None:
        if self.pan_start_pointer is None or self.pan_start_offset is None:
            return
        self.offset_x = self.pan_start_offset[0] + float(event.x - self.pan_start_pointer[0])
        self.offset_y = self.pan_start_offset[1] + float(event.y - self.pan_start_pointer[1])
        self.auto_center = False
        self._redraw()

    def _select(self, idx: int | None, sync_list: bool) -> None:
        self.selected = idx
        self._redraw_regions()
        if not sync_list:
            return
        self.listbox.selection_clear(0, tk.END)
        if idx is not None:
            self.listbox.selection_set(idx)
            self.listbox.activate(idx)
            self.listbox.see(idx)

    def _refresh_list(self) -> None:
        self.listbox.delete(0, tk.END)
        for idx, r in enumerate(self.regions):
            self.listbox.insert(tk.END, f"{r.name}: x={r.x}, y={r.y}, w={r.width}, h={r.height}, frames={r.frame_count}")
            if idx == self.selected:
                self.listbox.selection_set(idx)
                self.listbox.activate(idx)
                self.listbox.see(idx)
        self._refresh_tab_titles()

    def _update_cursor(self, event_x: int | None = None, event_y: int | None = None) -> None:
        if self.space or self.drag_mode in {"pan", "move"}:
            self.canvas.configure(cursor="fleur")
            return
        if self.drag_mode == "resize" and self.drag_resize_handle is not None:
            self.canvas.configure(cursor=self._cursor_for(self.drag_resize_handle))
            return
        if event_x is None or event_y is None:
            self.canvas.configure(cursor="crosshair")
            return
        _, handle = self._hit_test(float(event_x), float(event_y))
        if handle is not None:
            self.canvas.configure(cursor=self._cursor_for(handle))
        elif self._find_region(float(event_x), float(event_y)) is not None:
            self.canvas.configure(cursor="fleur")
        else:
            self.canvas.configure(cursor="crosshair")

    @staticmethod
    def _cursor_for(handle: str) -> str:
        if handle in {"n", "s"}:
            return "sb_v_double_arrow"
        if handle in {"e", "w"}:
            return "sb_h_double_arrow"
        if handle in {"nw", "se"}:
            return "size_nw_se"
        if handle in {"ne", "sw"}:
            return "size_ne_sw"
        return "crosshair"

    def _prompt_region_metadata(self, name: str, frame_count: int, excluded: int | None) -> tuple[str, int] | None:
        existing = {r.name for i, r in enumerate(self.regions) if i != excluded}
        return RegionMetadataDialog(self.root, name, frame_count, self.total_frames, existing).show()

    def _fit_zoom_percent(self) -> int:
        return _fit_percent(
            self.source_image.width,
            self.source_image.height,
            max(self.canvas.winfo_width(), 1),
            max(self.canvas.winfo_height(), 1),
        )

    def _set_zoom(self, zoom: int, keep_center: bool) -> None:
        zoom = max(MIN_ZOOM, min(MAX_ZOOM, int(zoom)))
        if keep_center:
            cx = self.canvas.winfo_width() / 2.0
            cy = self.canvas.winfo_height() / 2.0
            sx, sy = self._canvas_to_source(cx, cy)
        self.zoom = zoom
        self.scale = zoom / 100.0
        self.preview_image, self.photo = self._get_preview(zoom)
        if keep_center:
            self.offset_x = cx - sx * self.scale
            self.offset_y = cy - sy * self.scale
            self.auto_center = False
        else:
            self.auto_center = True
            self._center_preview()
        self._refresh_info()
        self._redraw()

    def _active_region_index(self) -> int | None:
        if self.listbox.curselection():
            return int(self.listbox.curselection()[0])
        return self.selected

    def _record_history(self) -> None:
        self.undo_stack.append(self._snapshot())
        self.redo_stack.clear()
        self._mark_project_dirty()

    def _snapshot(self) -> HistoryState:
        return HistoryState(
            regions=[RegionDraft(r.name, r.x, r.y, r.width, r.height, r.frame_count) for r in self.regions],
            selected=self.selected,
        )

    def _restore(self, state: HistoryState) -> None:
        self.regions = [RegionDraft(r.name, r.x, r.y, r.width, r.height, r.frame_count) for r in state.regions]
        self.selected = None if state.selected is None or not self.regions else max(0, min(state.selected, len(self.regions) - 1))
        self._refresh_list()
        self._redraw_regions()
        if self.selected is not None:
            self._select(self.selected, True)

    def _finalize_pending_history(self) -> None:
        if self.pending_history is None:
            return
        current = self._snapshot()
        changed = (
            len(current.regions) != len(self.pending_history.regions)
            or any(
                (a.name, a.x, a.y, a.width, a.height, a.frame_count)
                != (b.name, b.x, b.y, b.width, b.height, b.frame_count)
                for a, b in zip(current.regions, self.pending_history.regions)
            )
            or current.selected != self.pending_history.selected
        )
        if changed:
            self.undo_stack.append(self.pending_history)
            self.redo_stack.clear()
            self._mark_project_dirty()
        self.pending_history = None

    def _undo(self) -> str | None:
        if not self.undo_stack:
            return None
        self.redo_stack.append(self._snapshot())
        self._restore(self.undo_stack.pop())
        self._mark_project_dirty()
        return "break"

    def _redo(self) -> str | None:
        if not self.redo_stack:
            return None
        self.undo_stack.append(self._snapshot())
        self._restore(self.redo_stack.pop())
        self._mark_project_dirty()
        return "break"

    def _nudge_selected(self, dx: int, dy: int) -> str | None:
        idx = self._active_region_index()
        if idx is None:
            return None
        region = self.regions[idx]
        next_x = max(0, min(region.x + dx, self.source_image.width - region.width))
        next_y = max(0, min(region.y + dy, self.source_image.height - region.height))
        if next_x == region.x and next_y == region.y:
            return "break"
        self._record_history()
        region.x = next_x
        region.y = next_y
        self.selected = idx
        self._refresh_list()
        self._redraw_regions()
        self._select(self.selected, True)
        return "break"

    def _resize_selected_by_keyboard(self, dw: int, dh: int) -> str | None:
        idx = self._active_region_index()
        if idx is None:
            return None
        region = self.regions[idx]
        next_width = max(1, min(region.width + dw, self.source_image.width - region.x))
        next_height = max(1, min(region.height + dh, self.source_image.height - region.y))
        if next_width == region.width and next_height == region.height:
            return "break"
        self._record_history()
        region.width = next_width
        region.height = next_height
        self.selected = idx
        self._refresh_list()
        self._redraw_regions()
        self._select(self.selected, True)
        return "break"

    def _delete_selected_shortcut(self) -> str | None:
        idx = self._active_region_index()
        if idx is None:
            return None
        self._record_history()
        self.regions.pop(idx)
        self.selected = idx if idx < len(self.regions) else (len(self.regions) - 1 if self.regions else None)
        self._refresh_list()
        self._redraw_regions()
        if self.selected is not None:
            self._select(self.selected, True)
        return "break"

    def _duplicate_selected(self) -> str | None:
        idx = self._active_region_index()
        if idx is None:
            return None
        self._record_history()
        region = self.regions[idx]
        dup = RegionDraft(
            name=self._next_duplicate_name(region.name),
            x=max(0, min(region.x + 10, self.source_image.width - region.width)),
            y=max(0, min(region.y + 10, self.source_image.height - region.height)),
            width=region.width,
            height=region.height,
            frame_count=region.frame_count,
        )
        self.regions.insert(idx + 1, dup)
        self.selected = idx + 1
        self._refresh_list()
        self._redraw_regions()
        self._select(self.selected, True)
        return "break"

    def _cancel_active_operation(self) -> str | None:
        if self.current_region is not None or self.drag_mode == "draw":
            self.current_region = None
            self.drag_mode = None
            self.drag_start_source = None
            self._delete_current()
            self._update_cursor()
            return "break"

        if self.drag_mode in {"move", "resize"} and self.pending_history is not None:
            self._restore(self.pending_history)
            self.pending_history = None
            self.drag_mode = None
            self.drag_region_index = None
            self.drag_region_anchor = None
            self.drag_resize_handle = None
            self.drag_region_origin = None
            self._update_cursor()
            return "break"

        if self.drag_mode == "pan":
            self.drag_mode = None
            self.pan_start_pointer = None
            self.pan_start_offset = None
            self._update_cursor()
            return "break"

        return None

    def _next_duplicate_name(self, base: str) -> str:
        existing = {r.name for r in self.regions}
        candidate = f"{base}_copy"
        if candidate not in existing:
            return candidate
        suffix = 2
        while True:
            candidate = f"{base}_copy_{suffix}"
            if candidate not in existing:
                return candidate
            suffix += 1

    def _on_close(self) -> None:
        if self._has_unsaved_changes():
            if not messagebox.askyesno(
                "Unsaved Changes",
                "There are unsaved changes. Close the selector anyway?",
                parent=self.root,
            ):
                return
        self.root.destroy()


def create_root() -> tk.Tk:
    ensure_selector_dependencies()
    root = tk.Tk()
    root.geometry("1400x900")
    return root


def ensure_selector_dependencies() -> None:
    if TK_IMPORT_ERROR is not None:
        raise RuntimeError("The region selector requires tkinter, but this Python environment does not include it.") from TK_IMPORT_ERROR
    if IMAGETK_IMPORT_ERROR is not None or ImageTk is None:
        raise RuntimeError("The region selector requires PIL.ImageTk and a working Tk installation.") from IMAGETK_IMPORT_ERROR


def _expand_input_paths(input_paths: list[Path]) -> list[Path]:
    results: list[Path] = []
    seen: set[Path] = set()
    for raw_path in input_paths:
        if not raw_path.exists():
            raise ValueError(f"Input path does not exist: {raw_path}")
        candidates: list[Path]
        if raw_path.is_dir():
            candidates = sorted(path for path in raw_path.iterdir() if path.is_file() and path.suffix.lower() == ".gif")
        else:
            candidates = [raw_path]
        for candidate in candidates:
            if candidate.suffix.lower() != ".gif":
                raise ValueError(f"Only GIF files are supported in selector input: {candidate}")
            resolved = candidate.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            results.append(resolved)
    if not results:
        raise ValueError("No GIF files were found in the provided input paths.")
    return results


def run_selector(input_paths: list[Path], output_path: Path | None = None) -> int:
    expanded = _expand_input_paths(input_paths)
    root = create_root()
    RegionSelectorApp(root, expanded, output_path)
    root.mainloop()
    return 0
