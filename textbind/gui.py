"""Panel de configuración gráfico (Tkinter) estilo Logitech G HUB para TextBind Keyboard."""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import messagebox, ttk
import uuid
from typing import Callable

from PIL import ImageTk

from . import APP_NAME, __version__
from .autostart import is_autostart_enabled, set_autostart
from .config import AppConfig, MacroItem, save_config
from .devices import InputDeviceInfo, list_input_devices
from .ghub_canvas import (
    ACCENT_CYAN,
    ACCENT_CYAN_HOVER,
    ACCENT_PURPLE,
    ACCENT_PURPLE_HOVER,
    AMBER,
    BG_CARD,
    BG_INPUT,
    BG_MAIN,
    BG_SURFACE,
    BORDER,
    FG_MUTED,
    FG_TEXT,
    GREEN,
    RED,
    InteractiveKeyboardCanvas,
)
from .hotkey_engine import HotkeyEngine, normalize_hotkey
from .mouse_hook import format_trigger_label
from .tray import TrayController, create_brand_icon_image
from .updater import ReleaseInfo, check_latest_release, download_and_launch_updater
from .win32_input import get_active_keyboard_layout


class TextBindApp:
    """Aplicación principal con GUI estilo Logitech G HUB enfocada únicamente en teclado."""

    def __init__(self, config: AppConfig, start_minimized: bool = False) -> None:
        self.config = config
        self._notified_tray_once = False
        self._selected_id: str | None = None
        self._devices: list[InputDeviceInfo] = []
        self._active_device: InputDeviceInfo | None = None
        self._interactive_canvas: InteractiveKeyboardCanvas | None = None
        self._update_check_in_progress = False
        self._pending_manual_update_ui = False
        self._prompted_update_tag: str | None = None

        self.root = tk.Tk()
        self.root.title(f"{APP_NAME} v{__version__}")
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        win_w = max(980, min(1320, int(sw * 0.80)))
        win_h = max(680, min(860, int(sh * 0.84)))
        pos_x = max(0, (sw - win_w) // 2)
        pos_y = max(0, (sh - win_h) // 2)
        self.root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
        self.root.minsize(920, 650)
        self.root.configure(bg=BG_MAIN)

        self._window_icon = ImageTk.PhotoImage(create_brand_icon_image(paused=config.paused, size=64))
        self.root.iconphoto(True, self._window_icon)

        # Al cerrar la ventana (X) se minimiza a la bandeja sin matar el proceso
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)

        self.engine = HotkeyEngine(
            config=self.config,
            on_macro_triggered=self._on_macro_triggered_threadsafe,
            on_error=self._on_engine_error_threadsafe,
        )

        self.tray = TrayController(
            on_open=lambda: self.root.after(0, self.show_window),
            on_toggle_pause=lambda: self.root.after(0, self.toggle_global_pause),
            on_exit=lambda: self.root.after(0, self.exit_app),
            is_paused=lambda: self.config.paused,
        )

        self._init_vars()
        self._configure_styles()
        self._build_shell()
        self._refresh_devices()
        self._show_keyboard_view()
        self._sync_autostart_on_boot()

        warnings = self.engine.reload(self.config)
        if warnings:
            self._set_status(" | ".join(warnings), is_error=True)

        self.tray.start()

        if start_minimized:
            self.root.withdraw()
        else:
            self.root.after(800, lambda: self._check_for_updates(silent=True))

    def _init_vars(self) -> None:
        self.name_var = tk.StringVar()
        self.hotkey_var = tk.StringVar()
        self.search_var = tk.StringVar()
        self.mode_var = tk.StringVar(value="paste")
        self.enter_var = tk.BooleanVar(value=False)
        self.enabled_var = tk.BooleanVar(value=True)
        self.autostart_var = tk.BooleanVar(value=self.config.autostart)
        self.start_min_var = tk.BooleanVar(value=self.config.start_minimized)
        self.restore_clip_var = tk.BooleanVar(value=self.config.restore_clipboard)
        self.delay_var = tk.StringVar(value=str(self.config.send_delay_ms))

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure(".", background=BG_MAIN, foreground=FG_TEXT, font=("Segoe UI", 10))
        style.configure("TLabel", background=BG_CARD, foreground=FG_TEXT)
        style.configure("Title.TLabel", background=BG_MAIN, foreground=FG_TEXT, font=("Segoe UI", 15, "bold"))
        style.configure("Subtitle.TLabel", background=BG_MAIN, foreground=FG_MUTED, font=("Segoe UI", 9))
        style.configure("Section.TLabel", background=BG_CARD, foreground=ACCENT_CYAN, font=("Segoe UI", 9, "bold"))

        style.configure("TCheckbutton", background=BG_SURFACE, foreground=FG_TEXT, focuscolor=BG_SURFACE)
        style.map("TCheckbutton", background=[("active", BG_SURFACE)], foreground=[("active", FG_TEXT)])

        style.configure("Card.TCheckbutton", background=BG_CARD, foreground=FG_TEXT, focuscolor=BG_CARD)
        style.map("Card.TCheckbutton", background=[("active", BG_CARD)], foreground=[("active", FG_TEXT)])

        style.configure("TRadiobutton", background=BG_CARD, foreground=FG_TEXT, focuscolor=BG_CARD)
        style.map("TRadiobutton", background=[("active", BG_CARD)])

        style.configure(
            "Treeview",
            background=BG_INPUT,
            foreground=FG_TEXT,
            fieldbackground=BG_INPUT,
            borderwidth=0,
            rowheight=30,
            font=("Segoe UI", 9),
        )
        style.configure(
            "Treeview.Heading",
            background="#1A1F2E",
            foreground=FG_TEXT,
            relief="flat",
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "Treeview",
            background=[("selected", "#1D4ED8")],
            foreground=[("selected", "#FFFFFF")],
        )

    def _make_button(
        self,
        parent: tk.Widget,
        text: str,
        command: Callable[[], None],
        bg: str = "#1C2130",
        fg: str = FG_TEXT,
        hover_bg: str = "#283045",
        padx: int = 12,
        pady: int = 6,
    ) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover_bg,
            activeforeground=fg,
            relief="flat",
            bd=0,
            padx=padx,
            pady=pady,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        )

    def _build_shell(self) -> None:
        header = tk.Frame(self.root, bg=BG_MAIN, padx=20, pady=12)
        header.pack(fill="x")

        left_hdr = tk.Frame(header, bg=BG_MAIN)
        left_hdr.pack(side="left")

        self.header_title = ttk.Label(left_hdr, text=APP_NAME, style="Title.TLabel")
        self.header_title.pack(side="left")

        self.status_badge = tk.Label(
            left_hdr,
            text="",
            bg=BG_SURFACE,
            fg=GREEN,
            padx=10,
            pady=3,
            font=("Segoe UI", 9, "bold"),
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        self.status_badge.pack(side="left", padx=(12, 0))

        header_actions = tk.Frame(header, bg=BG_MAIN)
        header_actions.pack(side="right")

        self.update_btn = self._make_button(
            header_actions,
            "Buscar actualización",
            lambda: self._check_for_updates(silent=False),
        )
        self.update_btn.pack(side="left", padx=(0, 8))

        self._make_button(
            header_actions,
            "Actualizar USB",
            self._refresh_and_redraw,
        ).pack(side="left", padx=(0, 8))

        self.pause_btn = self._make_button(
            header_actions,
            "Pausar todo",
            self.toggle_global_pause,
        )
        self.pause_btn.pack(side="left", padx=(0, 8))

        self._make_button(
            header_actions,
            "Minimizar a bandeja",
            self.hide_to_tray,
            bg=ACCENT_CYAN,
            hover_bg=ACCENT_CYAN_HOVER,
        ).pack(side="left", padx=(0, 8))

        self._make_button(
            header_actions,
            "Cerrar",
            self.exit_app,
            bg="#7F1D1D",
            hover_bg="#991B1B",
        ).pack(side="left")

        tk.Frame(self.root, bg=BORDER, height=1).pack(fill="x", padx=20)

        self.stage = tk.Frame(self.root, bg=BG_MAIN)
        self.stage.pack(fill="both", expand=True, padx=20, pady=12)

        settings_card = tk.Frame(
            self.root,
            bg=BG_SURFACE,
            padx=16,
            pady=9,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        settings_card.pack(fill="x", padx=20, pady=(0, 4))

        ttk.Checkbutton(
            settings_card,
            text="Iniciar con Windows",
            variable=self.autostart_var,
            command=self._on_general_setting_changed,
        ).pack(side="left", padx=(0, 16))

        ttk.Checkbutton(
            settings_card,
            text="Iniciar minimizado",
            variable=self.start_min_var,
            command=self._on_general_setting_changed,
        ).pack(side="left", padx=(0, 16))

        ttk.Checkbutton(
            settings_card,
            text="Restaurar portapapeles",
            variable=self.restore_clip_var,
            command=self._on_general_setting_changed,
        ).pack(side="left", padx=(0, 16))

        delay_box = tk.Frame(settings_card, bg=BG_SURFACE)
        delay_box.pack(side="right")
        tk.Label(delay_box, text="Retraso (ms):", bg=BG_SURFACE, fg=FG_MUTED, font=("Segoe UI", 9)).pack(
            side="left", padx=(0, 6)
        )
        delay_spin = tk.Spinbox(
            delay_box,
            from_=0,
            to=2000,
            increment=10,
            width=6,
            textvariable=self.delay_var,
            command=self._on_general_setting_changed,
            bg=BG_INPUT,
            fg=FG_TEXT,
            buttonbackground=BG_CARD,
            relief="flat",
        )
        delay_spin.pack(side="left")
        delay_spin.bind("<FocusOut>", lambda _e: self._on_general_setting_changed())
        delay_spin.bind("<Return>", lambda _e: self._on_general_setting_changed())

        self.devices_bar = tk.Label(
            self.root,
            text="",
            bg="#080A0F",
            fg=ACCENT_CYAN,
            anchor="w",
            padx=20,
            pady=4,
            font=("Segoe UI", 8, "bold"),
        )
        self.devices_bar.pack(fill="x")

        self.status_bar = tk.Label(
            self.root,
            text=f"Listo. Al cerrar esta ventana, {APP_NAME} seguirá activo en la bandeja del sistema.",
            bg=BG_MAIN,
            fg=FG_MUTED,
            anchor="w",
            padx=20,
            pady=5,
            font=("Segoe UI", 9),
        )
        self.status_bar.pack(fill="x")

        self._update_pause_ui()

    def _clear_stage(self) -> None:
        self._interactive_canvas = None
        for child in self.stage.winfo_children():
            child.destroy()

    def _refresh_devices(self) -> None:
        self._devices = [d for d in list_input_devices() if d.device_type == "keyboard"]
        _, layout_name = get_active_keyboard_layout()
        if self._devices:
            kb = self._devices[0]
            self.devices_bar.configure(
                text=f"Teclado detectado: {kb.name}  •  {kb.vid_pid}  •  {kb.connection}  •  Idioma: {layout_name}"
            )
        else:
            self.devices_bar.configure(text=f"Teclado: Estándar HID  •  Idioma: {layout_name}")

    def _refresh_and_redraw(self) -> None:
        self._refresh_devices()
        self._show_keyboard_view()
        self._set_status("Teclado USB actualizado.")

    def _show_keyboard_view(self) -> None:
        device = self._devices[0] if self._devices else InputDeviceInfo(
            device_type="keyboard",
            name="Teclado HID Estándar",
            manufacturer="Windows HID",
            vid="",
            pid="",
            count=104,
            brand="Windows HID",
            connection="USB",
        )
        self._active_device = device
        self.header_title.configure(text=f"{APP_NAME} — {device.name}")
        self._clear_stage()

        # Layout responsivo en 2 filas:
        # Fila 0: Diagrama interactivo del teclado a lo ancho (auto-resize)
        # Fila 1: 2 columnas espaciosas (Izquierda: Asignaciones | Derecha: Editor)
        self.stage.columnconfigure(0, weight=5, uniform="bottomcols")
        self.stage.columnconfigure(1, weight=6, uniform="bottomcols")
        self.stage.rowconfigure(0, weight=5, minsize=240)
        self.stage.rowconfigure(1, weight=6, minsize=290)

        # 1. Panel Superior: Diagrama Interactivo del Teclado (ancho completo)
        center_box = tk.Frame(
            self.stage,
            bg=BG_MAIN,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        center_box.grid(row=0, column=0, columnspan=2, sticky="nsew", pady=(0, 10))

        diagram_hdr = tk.Frame(center_box, bg=BG_SURFACE, padx=14, pady=6)
        diagram_hdr.pack(fill="x")
        tk.Label(
            diagram_hdr,
            text=f"{device.brand}  •  {device.vid_pid}  •  {device.connection}",
            bg=BG_SURFACE,
            fg=ACCENT_CYAN,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")
        tk.Label(
            diagram_hdr,
            text="Haz clic en una tecla del teclado para asignar o editar su texto",
            bg=BG_SURFACE,
            fg=FG_MUTED,
            font=("Segoe UI", 8),
        ).pack(side="right")

        self._interactive_canvas = InteractiveKeyboardCanvas(
            center_box,
            on_select_trigger=self._on_diagram_trigger_selected,
        )
        self._interactive_canvas.pack(fill="both", expand=True)

        # 2. Panel Inferior Izquierdo: Asignaciones
        left_card = tk.Frame(
            self.stage,
            bg=BG_CARD,
            padx=12,
            pady=10,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        left_card.grid(row=1, column=0, sticky="nsew", padx=(0, 6))

        top_left = tk.Frame(left_card, bg=BG_CARD)
        top_left.pack(fill="x", pady=(0, 6))
        tk.Label(top_left, text="ASIGNACIONES", bg=BG_CARD, fg=FG_TEXT, font=("Segoe UI", 11, "bold")).pack(
            side="left"
        )
        tk.Label(
            top_left,
            text="Incluye AltGr, Ñ y < >",
            bg=BG_CARD,
            fg=FG_MUTED,
            font=("Segoe UI", 8),
        ).pack(side="right")

        search_entry = tk.Entry(
            left_card,
            textvariable=self.search_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief="flat",
            highlightbackground=BORDER,
            highlightthickness=1,
            font=("Segoe UI", 9),
        )
        search_entry.pack(fill="x", ipady=4, pady=(0, 6))
        search_entry.bind("<KeyRelease>", lambda _e: self._refresh_macro_list())

        tree_frame = tk.Frame(left_card, bg=BG_INPUT)
        tree_frame.pack(fill="both", expand=True)

        columns = ("estado", "tecla", "nombre")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("estado", text="Estado")
        self.tree.heading("tecla", text="Tecla")
        self.tree.heading("nombre", text="Nombre")
        self.tree.column("estado", width=65, anchor="center", stretch=False)
        self.tree.column("tecla", width=115, anchor="w", stretch=False)
        self.tree.column("nombre", width=160, anchor="w")

        scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        list_btns = tk.Frame(left_card, bg=BG_CARD, pady=6)
        list_btns.pack(fill="x")
        self._make_button(
            list_btns,
            "+ Nuevo",
            self._new_macro,
            bg=ACCENT_CYAN,
            hover_bg=ACCENT_CYAN_HOVER,
            padx=12,
            pady=5,
        ).pack(side="left", padx=(0, 6))
        self._make_button(list_btns, "Activar/Pausar", self._toggle_selected_macro, padx=10, pady=5).pack(
            side="left", padx=(0, 6)
        )
        self._make_button(
            list_btns,
            "Eliminar",
            self._delete_selected_macro,
            bg="#7F1D1D",
            hover_bg="#991B1B",
            padx=10,
            pady=5,
        ).pack(side="right")

        # 3. Panel Inferior Derecho: Editor de Macro
        right_card = tk.Frame(
            self.stage,
            bg=BG_CARD,
            padx=14,
            pady=10,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        right_card.grid(row=1, column=1, sticky="nsew", padx=(6, 0))

        ttk.Label(right_card, text="CONFIGURAR ATAJO", style="Section.TLabel").pack(anchor="w", pady=(0, 8))

        meta_row = tk.Frame(right_card, bg=BG_CARD)
        meta_row.pack(fill="x", pady=(0, 8))
        meta_row.columnconfigure(0, weight=1)
        meta_row.columnconfigure(1, weight=1)

        name_col = tk.Frame(meta_row, bg=BG_CARD)
        name_col.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        ttk.Label(name_col, text="Nombre o descripción:").pack(anchor="w")
        self.name_entry = tk.Entry(
            name_col,
            textvariable=self.name_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief="flat",
            highlightbackground=BORDER,
            highlightthickness=1,
            font=("Segoe UI", 10),
        )
        self.name_entry.pack(fill="x", ipady=5, pady=(3, 0))

        hk_col = tk.Frame(meta_row, bg=BG_CARD)
        hk_col.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        ttk.Label(hk_col, text="Tecla asignada:").pack(anchor="w")
        hk_row = tk.Frame(hk_col, bg=BG_CARD)
        hk_row.pack(fill="x", pady=(3, 0))

        self.hotkey_entry = tk.Entry(
            hk_row,
            textvariable=self.hotkey_var,
            bg=BG_INPUT,
            fg=ACCENT_CYAN,
            insertbackground=FG_TEXT,
            relief="flat",
            highlightbackground=BORDER,
            highlightthickness=1,
            font=("Consolas", 10, "bold"),
        )
        self.hotkey_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 6))

        self.capture_btn = self._make_button(
            hk_row,
            "Capturar...",
            self._start_key_capture,
            bg=ACCENT_PURPLE,
            hover_bg=ACCENT_PURPLE_HOVER,
            padx=10,
            pady=5,
        )
        self.capture_btn.pack(side="right")

        ttk.Label(right_card, text="Texto automático a enviar:").pack(anchor="w")
        self.text_box = tk.Text(
            right_card,
            height=4,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief="flat",
            highlightbackground=BORDER,
            highlightthickness=1,
            wrap="word",
            font=("Segoe UI", 10),
            padx=8,
            pady=6,
        )
        self.text_box.pack(fill="both", expand=True, pady=(3, 8))

        bottom_controls = tk.Frame(right_card, bg=BG_CARD)
        bottom_controls.pack(fill="x")

        opts_col = tk.Frame(bottom_controls, bg=BG_CARD)
        opts_col.pack(side="left", fill="x", expand=True)

        mode_frame = tk.Frame(opts_col, bg=BG_CARD)
        mode_frame.pack(fill="x", pady=(0, 4))
        ttk.Radiobutton(mode_frame, text="Pegar (Ctrl+V)", variable=self.mode_var, value="paste").pack(
            side="left", padx=(0, 12)
        )
        ttk.Radiobutton(mode_frame, text="Escribir letra por letra", variable=self.mode_var, value="type").pack(
            side="left"
        )

        opts_frame = tk.Frame(opts_col, bg=BG_CARD)
        opts_frame.pack(fill="x")
        ttk.Checkbutton(
            opts_frame,
            text="Enter al final",
            variable=self.enter_var,
            style="Card.TCheckbutton",
        ).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(
            opts_frame,
            text="Atajo activo",
            variable=self.enabled_var,
            style="Card.TCheckbutton",
        ).pack(side="left")

        self._make_button(
            bottom_controls,
            "Guardar atajo",
            self._save_current_macro,
            bg=ACCENT_CYAN,
            hover_bg=ACCENT_CYAN_HOVER,
            padx=18,
            pady=8,
        ).pack(side="right", anchor="s")

        self._refresh_macro_list()
        children = self.tree.get_children()
        if children:
            self._select_macro_by_id(children[0])
        else:
            self._clear_editor()
        self._sync_diagram()

    def _on_diagram_trigger_selected(self, trigger: str) -> None:
        norm = normalize_hotkey(trigger)
        existing = next((m for m in self.config.macros if normalize_hotkey(m.hotkey) == norm), None)
        if existing is not None:
            self._select_macro_by_id(existing.id)
            self._set_status(f"Editando '{existing.name}' ({format_trigger_label(norm)}).")
        else:
            if hasattr(self, "tree"):
                self.tree.selection_remove(self.tree.selection())
            self._clear_editor()
            self.hotkey_var.set(norm)
            self.name_var.set(f"Atajo {format_trigger_label(norm)}")
            self.text_box.focus_set()
            self._set_status(f"Seleccionado {format_trigger_label(norm)}. Escribe tu texto y presiona 'Guardar atajo'.")
        self._sync_diagram()

    def _sync_diagram(self) -> None:
        if self._interactive_canvas is not None:
            self._interactive_canvas.set_state(self.config.macros, self.hotkey_var.get())

    def _sync_autostart_on_boot(self) -> None:
        if self.config.autostart:
            ok, msg = set_autostart(True, minimized=self.config.start_minimized)
            if not ok:
                self._set_status(msg, is_error=True)
        elif is_autostart_enabled():
            set_autostart(False)

    def _update_pause_ui(self) -> None:
        if self.config.paused:
            self.status_badge.configure(text="● PAUSADO", fg=AMBER)
            self.pause_btn.configure(text="Reanudar todo")
        else:
            self.status_badge.configure(text="● ACTIVO", fg=GREEN)
            self.pause_btn.configure(text="Pausar todo")
        self.tray.refresh()

    def _set_status(self, message: str, is_error: bool = False) -> None:
        self.status_bar.configure(text=message, fg=RED if is_error else FG_MUTED)

    def _macros_for_active_device(self) -> list[MacroItem]:
        query = self.search_var.get().strip().lower()
        items = self.config.macros
        if query:
            items = [
                m
                for m in items
                if query in m.name.lower() or query in m.hotkey.lower() or query in m.text.lower()
            ]
        return items

    def _refresh_macro_list(self) -> None:
        if not hasattr(self, "tree"):
            return
        for row in self.tree.get_children():
            self.tree.delete(row)

        for macro in self._macros_for_active_device():
            estado = "Activo" if macro.enabled else "Pausado"
            self.tree.insert(
                "",
                "end",
                iid=macro.id,
                values=(estado, format_trigger_label(macro.hotkey), macro.name),
            )
        self._sync_diagram()

    def _select_macro_by_id(self, macro_id: str) -> None:
        if hasattr(self, "tree") and macro_id in self.tree.get_children():
            self.tree.selection_set(macro_id)
            self.tree.focus(macro_id)
            self._load_macro_into_editor(macro_id)

    def _find_macro(self, macro_id: str | None) -> MacroItem | None:
        if not macro_id:
            return None
        for m in self.config.macros:
            if m.id == macro_id:
                return m
        return None

    def _on_tree_select(self, _event: object) -> None:
        selection = self.tree.selection()
        if selection:
            self._load_macro_into_editor(selection[0])

    def _load_macro_into_editor(self, macro_id: str) -> None:
        macro = self._find_macro(macro_id)
        if not macro:
            return
        self._selected_id = macro.id
        self.name_var.set(macro.name)
        self.hotkey_var.set(macro.hotkey)
        self.text_box.delete("1.0", "end")
        self.text_box.insert("1.0", macro.text)
        self.mode_var.set(macro.mode)
        self.enter_var.set(macro.press_enter)
        self.enabled_var.set(macro.enabled)
        self._sync_diagram()

    def _clear_editor(self) -> None:
        self._selected_id = None
        self.name_var.set("")
        self.hotkey_var.set("")
        if hasattr(self, "text_box"):
            self.text_box.delete("1.0", "end")
        self.mode_var.set("paste")
        self.enter_var.set(False)
        self.enabled_var.set(True)
        self._sync_diagram()

    def _new_macro(self) -> None:
        if hasattr(self, "tree"):
            self.tree.selection_remove(self.tree.selection())
        self._clear_editor()
        self.name_var.set("Nuevo atajo")
        if hasattr(self, "name_entry"):
            self.name_entry.focus_set()
        self._set_status("Selecciona una tecla en el diagrama o usa 'Capturar...'.")

    def _start_key_capture(self) -> None:
        self._refresh_devices()
        _, layout_name = get_active_keyboard_layout()
        self.capture_btn.configure(text="Presiona...", state="disabled")
        self._set_status(f"Esperando tecla ({layout_name})... Ej: F8, AltGr, Ñ, <, Ctrl+Alt+1")

        def on_captured(hk: str) -> None:
            self.root.after(0, lambda: self._finish_key_capture(hk))

        def on_err(err: str) -> None:
            self.root.after(0, lambda: self._finish_key_capture("", err))

        self.engine.capture_hotkey_async(on_captured=on_captured, on_error=on_err)

    def _finish_key_capture(self, hk: str, error: str | None = None) -> None:
        if hasattr(self, "capture_btn") and self.capture_btn.winfo_exists():
            self.capture_btn.configure(text="Capturar...", state="normal")
        if error:
            self._set_status(f"Error al capturar: {error}", is_error=True)
            return
        self.hotkey_var.set(hk)
        self._sync_diagram()
        self._set_status(f"Tecla capturada: {format_trigger_label(hk)} ({hk}). No olvides guardar.")

    def _save_current_macro(self) -> None:
        name = self.name_var.get().strip() or "Atajo sin nombre"
        hotkey = normalize_hotkey(self.hotkey_var.get())
        text = self.text_box.get("1.0", "end-1c")

        if not hotkey:
            messagebox.showwarning("Falta la tecla", "Asigna una tecla o combinación.", parent=self.root)
            return
        if not text:
            messagebox.showwarning("Falta el texto", "Escribe el texto que se enviará automáticamente.", parent=self.root)
            return

        for other in self.config.macros:
            if other.id != self._selected_id and other.enabled and normalize_hotkey(other.hotkey) == hotkey:
                if self.enabled_var.get():
                    messagebox.showwarning(
                        "Atajo duplicado",
                        f"La tecla '{hotkey}' ya está asignada a '{other.name}'.",
                        parent=self.root,
                    )
                    return

        existing = self._find_macro(self._selected_id)
        if existing:
            existing.name = name
            existing.hotkey = hotkey
            existing.text = text
            existing.mode = self.mode_var.get()
            existing.press_enter = self.enter_var.get()
            existing.enabled = self.enabled_var.get()
            saved_id = existing.id
        else:
            new_item = MacroItem(
                id=uuid.uuid4().hex[:8],
                name=name,
                hotkey=hotkey,
                text=text,
                mode=self.mode_var.get(),
                press_enter=self.enter_var.get(),
                enabled=self.enabled_var.get(),
            )
            self.config.macros.append(new_item)
            saved_id = new_item.id

        save_config(self.config)
        if self.config.paused and self.enabled_var.get():
            if messagebox.askyesno(
                "Atajos en pausa",
                "Todos los atajos están actualmente PAUSADOS.\n\n¿Deseas reanudarlos ahora para que este atajo funcione?",
                parent=self.root,
            ):
                self.config.paused = False
                save_config(self.config)
                self._update_pause_ui()

        warnings = self.engine.reload(self.config)
        self._refresh_macro_list()
        self._select_macro_by_id(saved_id)
        self._sync_diagram()

        if warnings:
            self._set_status(" | ".join(warnings), is_error=True)
        else:
            self._set_status(f"Atajo '{name}' ({format_trigger_label(hotkey)}) guardado y activo.")

    def _toggle_selected_macro(self) -> None:
        macro = self._find_macro(self._selected_id)
        if not macro:
            return
        macro.enabled = not macro.enabled
        save_config(self.config)
        self.engine.reload(self.config)
        self._refresh_macro_list()
        self._select_macro_by_id(macro.id)
        estado = "activado" if macro.enabled else "pausado"
        self._set_status(f"Atajo '{macro.name}' {estado}.")

    def _delete_selected_macro(self) -> None:
        macro = self._find_macro(self._selected_id)
        if not macro:
            return
        if not messagebox.askyesno(
            "Eliminar atajo",
            f"¿Seguro que deseas eliminar '{macro.name}' ({macro.hotkey})?",
            parent=self.root,
        ):
            return
        self.config.macros = [m for m in self.config.macros if m.id != macro.id]
        save_config(self.config)
        self.engine.reload(self.config)
        self._refresh_macro_list()
        children = self.tree.get_children() if hasattr(self, "tree") else ()
        if children:
            self._select_macro_by_id(children[0])
        else:
            self._clear_editor()
        self._set_status(f"Atajo '{macro.name}' eliminado.")

    def _on_general_setting_changed(self) -> None:
        self.config.autostart = self.autostart_var.get()
        self.config.start_minimized = self.start_min_var.get()
        self.config.restore_clipboard = self.restore_clip_var.get()
        try:
            delay = max(0, min(2000, int(self.delay_var.get())))
        except ValueError:
            delay = 80
            self.delay_var.set("80")
        self.config.send_delay_ms = delay

        save_config(self.config)
        ok, msg = set_autostart(self.config.autostart, minimized=self.config.start_minimized)
        if not ok:
            self._set_status(msg, is_error=True)
        else:
            self._set_status("Configuración general guardada.")

    def toggle_global_pause(self) -> None:
        self.config.paused = not self.config.paused
        save_config(self.config)
        self.engine.reload(self.config)
        self._update_pause_ui()
        estado = "pausados" if self.config.paused else "activos"
        self._set_status(f"Todos los atajos están {estado}.")

    def _on_macro_triggered_threadsafe(self, macro: MacroItem) -> None:
        self.root.after(0, lambda: self._set_status(f"Enviado: '{macro.name}' ({macro.hotkey})"))

    def _on_engine_error_threadsafe(self, error: str) -> None:
        self.root.after(0, lambda: self._set_status(error, is_error=True))

    def _check_for_updates(self, silent: bool = False) -> None:
        if not silent:
            self._pending_manual_update_ui = True
            self.update_btn.configure(text="Buscando...", state="disabled")
            self._set_status("Buscando actualizaciones en GitHub...")

        if self._update_check_in_progress:
            return
        self._update_check_in_progress = True

        def worker() -> None:
            try:
                release = check_latest_release(current_version=__version__)
                self.root.after(0, lambda rel=release: self._on_update_checked(rel, silent=silent))
            except Exception as exc:
                err_msg = str(exc)
                self.root.after(0, lambda msg=err_msg: self._on_update_error(msg, silent=silent))

        threading.Thread(target=worker, daemon=True).start()

    def _on_update_error(self, error: str, silent: bool) -> None:
        self._update_check_in_progress = False
        show_ui = (not silent) or self._pending_manual_update_ui
        self._pending_manual_update_ui = False
        if hasattr(self, "update_btn") and self.update_btn.winfo_exists():
            self.update_btn.configure(text="Buscar actualización", state="normal")
        if show_ui:
            self._set_status(f"No se pudo verificar actualizaciones: {error}", is_error=True)
            messagebox.showerror(
                "Error al buscar actualización",
                f"No se pudo conectar con GitHub:\n{error}",
                parent=self.root,
            )

    def _on_update_checked(self, release: ReleaseInfo | None, silent: bool) -> None:
        self._update_check_in_progress = False
        show_ui = (not silent) or self._pending_manual_update_ui
        self._pending_manual_update_ui = False
        if hasattr(self, "update_btn") and self.update_btn.winfo_exists():
            self.update_btn.configure(text="Buscar actualización", state="normal")

        if release is None:
            self._set_status(f"✓ Estás en la última versión (v{__version__}).")
            if show_ui:
                messagebox.showinfo(
                    "Actualizaciones",
                    f"{APP_NAME} ya está actualizado a la última versión (v{__version__}).",
                    parent=self.root,
                )
            return

        if hasattr(self, "update_btn") and self.update_btn.winfo_exists():
            self.update_btn.configure(
                text=f"Actualizar a {release.tag}",
                bg=ACCENT_PURPLE,
                hover_bg=ACCENT_PURPLE_HOVER,
                command=lambda r=release: self._prompt_and_install_update(r),
            )
        self._set_status(f"Nueva versión disponible en GitHub: {release.tag}.")
        if show_ui or (self.root.state() != "withdrawn" and self._prompted_update_tag != release.tag):
            self._prompted_update_tag = release.tag
            self._prompt_and_install_update(release)

    def _prompt_and_install_update(self, release: ReleaseInfo) -> None:
        notes_preview = f"\n\nNovedades:\n{release.notes[:280]}" if release.notes else ""
        if not messagebox.askyesno(
            "Actualización disponible",
            f"Hay una nueva versión disponible en GitHub: {release.tag} (actual: v{__version__})."
            f"{notes_preview}\n\n¿Deseas descargarla e instalarla automáticamente ahora?",
            parent=self.root,
        ):
            return

        self.update_btn.configure(text="Descargando...", state="disabled")
        self._set_status(f"Descargando {release.tag} desde GitHub...")

        def worker() -> None:
            try:
                ok, msg = download_and_launch_updater(
                    release,
                    on_progress=lambda m: self.root.after(0, lambda txt=m: self._set_status(txt)),
                )
            except Exception as exc:
                ok, msg = False, f"Error al actualizar: {exc}"
            self.root.after(0, lambda: self._finish_update_install(ok, msg))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_update_install(self, ok: bool, msg: str) -> None:
        if not ok:
            if hasattr(self, "update_btn") and self.update_btn.winfo_exists():
                self.update_btn.configure(text="Buscar actualización", state="normal")
            self._set_status(msg, is_error=True)
            messagebox.showwarning("Actualización", msg, parent=self.root)
            return
        self._set_status(msg)
        self.exit_app()

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.state("normal")
        self.root.lift()
        self.root.focus_force()
        self.root.after(400, lambda: self._check_for_updates(silent=True))

    def hide_to_tray(self) -> None:
        self.root.withdraw()
        if not self._notified_tray_once:
            self._notified_tray_once = True
            self.tray.notify(
                f"{APP_NAME} sigue activo",
                "La aplicación se minimizó a la bandeja del sistema. Haz clic en el ícono para abrir o salir.",
            )

    def exit_app(self) -> None:
        self.engine.stop()
        self.tray.stop()
        self.root.quit()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()
