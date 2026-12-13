"""Panel de configuración gráfico (Tkinter) estilo Logitech G HUB para TextBind Keyboard."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
import uuid
from typing import Callable

from PIL import ImageTk

from . import APP_NAME, __version__
from .autostart import is_autostart_enabled, set_autostart
from .config import AppConfig, MacroItem, save_config
from .devices import InputDeviceInfo, format_device_summary, list_input_devices
from .ghub_canvas import (
    ACCENT_CYAN,
    ACCENT_CYAN_HOVER,
    ACCENT_PURPLE,
    ACCENT_PURPLE_HOVER,
    AMBER,
    BG_CARD,
    BG_CARD_HOVER,
    BG_INPUT,
    BG_MAIN,
    BG_SURFACE,
    BORDER,
    FG_MUTED,
    FG_TEXT,
    GREEN,
    RED,
    InteractiveKeyboardCanvas,
    InteractiveMouseCanvas,
    draw_keyboard_thumbnail,
    draw_mouse_thumbnail,
)
from .hotkey_engine import HotkeyEngine, normalize_hotkey
from .mouse_hook import format_trigger_label, is_mouse_trigger
from .tray import TrayController, create_brand_icon_image


class TextBindApp:
    """Aplicación principal con GUI estilo Logitech G HUB, motor de hotkeys y bandeja."""

    def __init__(self, config: AppConfig, start_minimized: bool = False) -> None:
        self.config = config
        self._notified_tray_once = False
        self._selected_id: str | None = None
        self._devices: list[InputDeviceInfo] = []
        self._active_device: InputDeviceInfo | None = None
        self._interactive_canvas: InteractiveMouseCanvas | InteractiveKeyboardCanvas | None = None

        self.root = tk.Tk()
        self.root.title(f"{APP_NAME} v{__version__} — Device Studio")
        self.root.geometry("1160x730")
        self.root.minsize(960, 620)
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
        self._show_home_view()
        self._sync_autostart_on_boot()

        warnings = self.engine.reload(self.config)
        if warnings:
            self._set_status(" | ".join(warnings), is_error=True)

        self.tray.start()

        if start_minimized:
            self.root.withdraw()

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
        # Barra superior fija estilo G HUB
        header = tk.Frame(self.root, bg=BG_MAIN, padx=20, pady=12)
        header.pack(fill="x")

        left_hdr = tk.Frame(header, bg=BG_MAIN)
        left_hdr.pack(side="left")

        self.back_btn = self._make_button(
            left_hdr,
            "← Dispositivos",
            self._show_home_view,
            bg=BG_CARD,
            hover_bg=BG_CARD_HOVER,
        )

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

        # Contenedor principal dinámico (Home o Workspace del dispositivo)
        self.stage = tk.Frame(self.root, bg=BG_MAIN)
        self.stage.pack(fill="both", expand=True, padx=20, pady=12)

        # Barra inferior de configuración general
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

        # Barra de dispositivos y estado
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
        self._devices = list_input_devices()
        self.devices_bar.configure(text=format_device_summary(self._devices))

    def _refresh_and_redraw(self) -> None:
        self._refresh_devices()
        if self._active_device is None:
            self._show_home_view()
        else:
            matched = next(
                (d for d in self._devices if d.device_type == self._active_device.device_type and d.vid_pid == self._active_device.vid_pid),
                None,
            )
            if matched is not None:
                self._show_device_view(matched)
            else:
                self._show_home_view()
        self._set_status(f"Dispositivos USB actualizados: {len(self._devices)} periférico(s) detectado(s).")

    def _count_macros_for_type(self, dev_type: str) -> int:
        if dev_type == "mouse":
            return sum(1 for m in self.config.macros if m.enabled and is_mouse_trigger(m.hotkey))
        return sum(1 for m in self.config.macros if m.enabled and not is_mouse_trigger(m.hotkey))

    def _show_home_view(self) -> None:
        self._active_device = None
        self.back_btn.pack_forget()
        self.header_title.configure(text=APP_NAME)
        self._clear_stage()

        intro = tk.Frame(self.stage, bg=BG_MAIN)
        intro.pack(fill="x", pady=(4, 16))
        tk.Label(
            intro,
            text="ELIGE EL DISPOSITIVO QUE QUIERES CONFIGURAR",
            bg=BG_MAIN,
            fg=FG_TEXT,
            font=("Segoe UI", 13, "bold"),
        ).pack(anchor="w")
        tk.Label(
            intro,
            text="Se muestran únicamente tu teclado y mouse USB / 2.4G conectados en este equipo.",
            bg=BG_MAIN,
            fg=FG_MUTED,
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(2, 0))

        grid_wrap = tk.Frame(self.stage, bg=BG_MAIN)
        grid_wrap.pack(fill="both", expand=True)

        if not self._devices:
            empty = tk.Frame(grid_wrap, bg=BG_CARD, padx=30, pady=40, highlightbackground=BORDER, highlightthickness=1)
            empty.pack(expand=True)
            tk.Label(
                empty,
                text="No se detectaron teclados o ratones HID/USB.",
                bg=BG_CARD,
                fg=FG_TEXT,
                font=("Segoe UI", 12, "bold"),
            ).pack()
            self._make_button(empty, "Reintentar detección", self._refresh_and_redraw, bg=ACCENT_CYAN).pack(pady=(12, 0))
            return

        cols = min(len(self._devices), 2)
        for col_idx in range(cols):
            grid_wrap.columnconfigure(col_idx, weight=1, uniform="devcards")
        grid_wrap.rowconfigure(0, weight=1)

        for idx, dev in enumerate(self._devices):
            row = idx // cols
            col = idx % cols
            self._build_device_card(grid_wrap, dev, row, col)

    def _build_device_card(self, parent: tk.Widget, dev: InputDeviceInfo, row: int, col: int) -> None:
        card = tk.Frame(
            parent,
            bg=BG_CARD,
            padx=20,
            pady=18,
            highlightbackground=BORDER,
            highlightthickness=1,
            cursor="hand2",
        )
        card.grid(row=row, column=col, sticky="nsew", padx=10, pady=8)

        top_row = tk.Frame(card, bg=BG_CARD)
        top_row.pack(fill="x")

        type_badge = "TECLADO" if dev.device_type == "keyboard" else "MOUSE"
        tk.Label(
            top_row,
            text=type_badge,
            bg="#0F293D",
            fg=ACCENT_CYAN,
            padx=8,
            pady=2,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="left")

        tk.Label(
            top_row,
            text=f"● {dev.connection}  •  {dev.vid_pid}",
            bg=BG_CARD,
            fg=GREEN,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="right")

        tk.Label(
            card,
            text=dev.name,
            bg=BG_CARD,
            fg=FG_TEXT,
            font=("Segoe UI", 13, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(10, 2))

        cap_txt = f"{dev.count} teclas" if dev.device_type == "keyboard" else f"{dev.count} botones"
        tk.Label(
            card,
            text=f"{dev.brand or dev.manufacturer or 'HID Estándar'}  •  {cap_txt}",
            bg=BG_CARD,
            fg=FG_MUTED,
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        preview = tk.Canvas(card, width=280, height=170, bg=BG_CARD, highlightthickness=0, bd=0, cursor="hand2")
        preview.pack(expand=True, pady=6)
        if dev.device_type == "mouse":
            draw_mouse_thumbnail(preview, width=280, height=170)
        else:
            draw_keyboard_thumbnail(preview, width=280, height=170)

        footer = tk.Frame(card, bg=BG_CARD)
        footer.pack(fill="x", pady=(8, 0))

        active_count = self._count_macros_for_type(dev.device_type)
        tk.Label(
            footer,
            text=f"{active_count} atajo(s) activo(s)",
            bg=BG_CARD,
            fg=ACCENT_PURPLE if active_count else FG_MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="left")

        open_cmd = lambda d=dev: self._show_device_view(d)
        self._make_button(
            footer,
            "Configurar →",
            open_cmd,
            bg=ACCENT_CYAN,
            hover_bg=ACCENT_CYAN_HOVER,
            padx=16,
            pady=6,
        ).pack(side="right")

        def on_enter(_e: object) -> None:
            card.configure(highlightbackground=ACCENT_CYAN)

        def on_leave(_e: object) -> None:
            card.configure(highlightbackground=BORDER)

        for widget in (card, preview):
            widget.bind("<Button-1>", lambda _e, fn=open_cmd: fn())
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)

    def _show_device_view(self, device: InputDeviceInfo) -> None:
        self._active_device = device
        self.back_btn.pack(side="left", padx=(0, 12), before=self.header_title)
        short_type = "Teclado" if device.device_type == "keyboard" else "Mouse"
        self.header_title.configure(text=f"{short_type} — {device.name}")
        self._clear_stage()

        self.stage.columnconfigure(0, weight=3, minsize=270)
        self.stage.columnconfigure(1, weight=5, minsize=430)
        self.stage.columnconfigure(2, weight=4, minsize=320)
        self.stage.rowconfigure(0, weight=1)

        # 1. Panel Izquierdo: Asignaciones (Estilo G HUB)
        left_card = tk.Frame(
            self.stage,
            bg=BG_CARD,
            padx=12,
            pady=12,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        tk.Label(left_card, text="ASIGNACIONES", bg=BG_CARD, fg=FG_TEXT, font=("Segoe UI", 12, "bold")).pack(
            anchor="w", pady=(0, 4)
        )
        tk.Label(
            left_card,
            text="Haz clic en una tecla/botón del diagrama o selecciona un atajo.",
            bg=BG_CARD,
            fg=FG_MUTED,
            font=("Segoe UI", 8),
            wraplength=240,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))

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
        search_entry.pack(fill="x", ipady=4, pady=(0, 8))
        search_entry.bind("<KeyRelease>", lambda _e: self._refresh_macro_list())

        tree_frame = tk.Frame(left_card, bg=BG_INPUT)
        tree_frame.pack(fill="both", expand=True)

        columns = ("estado", "tecla", "nombre")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("estado", text="Estado")
        self.tree.heading("tecla", text="Disparador")
        self.tree.heading("nombre", text="Nombre")
        self.tree.column("estado", width=58, anchor="center", stretch=False)
        self.tree.column("tecla", width=105, anchor="w", stretch=False)
        self.tree.column("nombre", width=110, anchor="w")

        scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        list_btns = tk.Frame(left_card, bg=BG_CARD, pady=8)
        list_btns.pack(fill="x")
        self._make_button(
            list_btns,
            "+ Nuevo",
            self._new_macro,
            bg=ACCENT_CYAN,
            hover_bg=ACCENT_CYAN_HOVER,
            padx=10,
            pady=5,
        ).pack(side="left", padx=(0, 4))
        self._make_button(list_btns, "Activar/Pausar", self._toggle_selected_macro, padx=8, pady=5).pack(
            side="left", padx=(0, 4)
        )
        self._make_button(
            list_btns,
            "Eliminar",
            self._delete_selected_macro,
            bg="#7F1D1D",
            hover_bg="#991B1B",
            padx=8,
            pady=5,
        ).pack(side="right")

        # 2. Panel Central: Diagrama Interactivo del Dispositivo
        center_box = tk.Frame(
            self.stage,
            bg=BG_MAIN,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        center_box.grid(row=0, column=1, sticky="nsew", padx=8)

        diagram_hdr = tk.Frame(center_box, bg=BG_SURFACE, padx=14, pady=8)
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
            text="Haz clic en un botón/tecla para asignar",
            bg=BG_SURFACE,
            fg=FG_MUTED,
            font=("Segoe UI", 8),
        ).pack(side="right")

        if device.device_type == "mouse":
            self._interactive_canvas = InteractiveMouseCanvas(
                center_box,
                on_select_trigger=self._on_diagram_trigger_selected,
            )
        else:
            self._interactive_canvas = InteractiveKeyboardCanvas(
                center_box,
                on_select_trigger=self._on_diagram_trigger_selected,
            )
        self._interactive_canvas.pack(fill="both", expand=True)

        # 3. Panel Derecho: Editor de Macro
        right_card = tk.Frame(
            self.stage,
            bg=BG_CARD,
            padx=14,
            pady=12,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        right_card.grid(row=0, column=2, sticky="nsew", padx=(8, 0))

        ttk.Label(right_card, text="CONFIGURAR ATAJO", style="Section.TLabel").pack(anchor="w", pady=(0, 10))

        ttk.Label(right_card, text="Nombre o descripción:").pack(anchor="w")
        self.name_entry = tk.Entry(
            right_card,
            textvariable=self.name_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief="flat",
            highlightbackground=BORDER,
            highlightthickness=1,
            font=("Segoe UI", 10),
        )
        self.name_entry.pack(fill="x", ipady=5, pady=(3, 10))

        ttk.Label(right_card, text="Tecla o botón asignado:").pack(anchor="w")
        hk_row = tk.Frame(right_card, bg=BG_CARD)
        hk_row.pack(fill="x", pady=(3, 10))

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
            height=7,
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
        self.text_box.pack(fill="both", expand=True, pady=(3, 10))

        mode_frame = tk.Frame(right_card, bg=BG_CARD)
        mode_frame.pack(fill="x", pady=(0, 8))
        ttk.Radiobutton(mode_frame, text="Pegar (Ctrl+V)", variable=self.mode_var, value="paste").pack(
            side="left", padx=(0, 10)
        )
        ttk.Radiobutton(mode_frame, text="Escribir tecla por tecla", variable=self.mode_var, value="type").pack(
            side="left"
        )

        opts_frame = tk.Frame(right_card, bg=BG_CARD)
        opts_frame.pack(fill="x", pady=(0, 12))
        ttk.Checkbutton(
            opts_frame,
            text="Presionar Enter al final",
            variable=self.enter_var,
            style="Card.TCheckbutton",
        ).pack(side="left", padx=(0, 12))
        ttk.Checkbutton(
            opts_frame,
            text="Atajo activo",
            variable=self.enabled_var,
            style="Card.TCheckbutton",
        ).pack(side="left")

        save_row = tk.Frame(right_card, bg=BG_CARD)
        save_row.pack(fill="x")
        self._make_button(
            save_row,
            "Guardar atajo",
            self._save_current_macro,
            bg=ACCENT_CYAN,
            hover_bg=ACCENT_CYAN_HOVER,
            padx=18,
            pady=8,
        ).pack(side="right")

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
        if self._active_device is not None:
            want_mouse = self._active_device.device_type == "mouse"
            items = [m for m in items if is_mouse_trigger(m.hotkey) == want_mouse]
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
        self._set_status("Selecciona una tecla/botón en el diagrama o usa 'Capturar...'.")

    def _start_key_capture(self) -> None:
        self.capture_btn.configure(text="Presiona...", state="disabled")
        self._set_status("Esperando tecla o botón del mouse... (Ej: F8, Ctrl+Alt+1, Mouse Lateral X1/X2)")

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
        self._set_status(f"Disparador capturado: {format_trigger_label(hk)} ({hk}). No olvides guardar.")

    def _save_current_macro(self) -> None:
        name = self.name_var.get().strip() or "Atajo sin nombre"
        hotkey = normalize_hotkey(self.hotkey_var.get())
        text = self.text_box.get("1.0", "end-1c")

        if not hotkey:
            messagebox.showwarning("Falta el disparador", "Asigna una tecla o botón del mouse.", parent=self.root)
            return
        if hotkey == "mouse:left":
            messagebox.showwarning(
                "Botón protegido",
                "El clic izquierdo sin modificadores interferiría con Windows. Usa 'ctrl+mouse:left' o un botón lateral.",
                parent=self.root,
            )
            return
        if not text:
            messagebox.showwarning("Falta el texto", "Escribe el texto que se enviará automáticamente.", parent=self.root)
            return

        for other in self.config.macros:
            if other.id != self._selected_id and other.enabled and normalize_hotkey(other.hotkey) == hotkey:
                if self.enabled_var.get():
                    messagebox.showwarning(
                        "Atajo duplicado",
                        f"El disparador '{hotkey}' ya está asignado a '{other.name}'.",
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

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.state("normal")
        self.root.lift()
        self.root.focus_force()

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
