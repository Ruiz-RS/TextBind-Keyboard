"""Panel de configuración gráfico (Tkinter) con estética espacial oscura para TextBind Keyboard."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
import uuid
from typing import Callable

from PIL import ImageTk

from . import APP_NAME, __version__
from .autostart import is_autostart_enabled, set_autostart
from .config import AppConfig, MacroItem, save_config
from .devices import format_device_summary, list_input_devices
from .hotkey_engine import HotkeyEngine, normalize_hotkey
from .mouse_hook import format_trigger_label
from .tray import TrayController, create_brand_icon_image

# Paleta espacial futurista (alineada con el sistema de diseño)
BG_MAIN = "#030014"
BG_CARD = "#0B0720"
BG_INPUT = "#060314"
FG_TEXT = "#F8FAFC"
FG_MUTED = "#94A3B8"
ACCENT_PURPLE = "#A855F7"
ACCENT_PURPLE_HOVER = "#9333EA"
ACCENT_BLUE = "#3B82F6"
ACCENT_BLUE_HOVER = "#2563EB"
GREEN = "#22C55E"
AMBER = "#F59E0B"
RED = "#EF4444"
BORDER = "#241B4B"


class TextBindApp:
    """Aplicación principal con GUI Tkinter, motor de hotkeys y bandeja."""

    def __init__(self, config: AppConfig, start_minimized: bool = False) -> None:
        self.config = config
        self._notified_tray_once = False
        self._selected_id: str | None = None

        self.root = tk.Tk()
        self.root.title(f"{APP_NAME} v{__version__} — Panel de Control")
        self.root.geometry("1020x670")
        self.root.minsize(880, 580)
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

        self._configure_styles()
        self._build_ui()
        self._sync_autostart_on_boot()
        self._refresh_macro_list()

        if self.config.macros:
            self._select_macro_by_id(self.config.macros[0].id)
        else:
            self._clear_editor()

        warnings = self.engine.reload(self.config)
        if warnings:
            self._set_status(" | ".join(warnings), is_error=True)

        self.tray.start()

        if start_minimized:
            self.root.withdraw()

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure(".", background=BG_MAIN, foreground=FG_TEXT, font=("Segoe UI", 10))
        style.configure("TLabel", background=BG_CARD, foreground=FG_TEXT)
        style.configure("Title.TLabel", background=BG_MAIN, foreground=FG_TEXT, font=("Segoe UI", 16, "bold"))
        style.configure("Subtitle.TLabel", background=BG_MAIN, foreground=FG_MUTED, font=("Segoe UI", 9))
        style.configure("Section.TLabel", background=BG_CARD, foreground=ACCENT_PURPLE, font=("Segoe UI", 10, "bold"))

        style.configure("TCheckbutton", background=BG_CARD, foreground=FG_TEXT, focuscolor=BG_CARD)
        style.map("TCheckbutton", background=[("active", BG_CARD)], foreground=[("active", FG_TEXT)])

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
            background="#161036",
            foreground=FG_TEXT,
            relief="flat",
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "Treeview",
            background=[("selected", "#581C87")],
            foreground=[("selected", "#FFFFFF")],
        )

    def _make_button(
        self,
        parent: tk.Widget,
        text: str,
        command: Callable[[], None],
        bg: str = "#1A133B",
        fg: str = FG_TEXT,
        hover_bg: str = "#2A1F5C",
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

    def _build_ui(self) -> None:
        # Barra superior
        header = tk.Frame(self.root, bg=BG_MAIN, padx=18, pady=14)
        header.pack(fill="x")

        title_box = tk.Frame(header, bg=BG_MAIN)
        title_box.pack(side="left")

        ttk.Label(title_box, text=APP_NAME, style="Title.TLabel").pack(side="left")
        self.status_badge = tk.Label(
            title_box,
            text="",
            bg="#130D2E",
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
            "Dispositivos HID",
            self._open_devices_dialog,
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
            bg=ACCENT_BLUE,
            hover_bg=ACCENT_BLUE_HOVER,
        ).pack(side="left", padx=(0, 8))

        self._make_button(
            header_actions,
            "Cerrar proceso",
            self.exit_app,
            bg="#7F1D1D",
            hover_bg="#991B1B",
        ).pack(side="left")

        # Línea luminosa sutil bajo el header
        tk.Frame(self.root, bg=ACCENT_PURPLE, height=1).pack(fill="x", padx=18, pady=(0, 12))

        # Contenedor central
        body = tk.Frame(self.root, bg=BG_MAIN, padx=18)
        body.pack(fill="both", expand=True)
        body.columnconfigure(0, weight=5)
        body.columnconfigure(1, weight=6)
        body.rowconfigure(0, weight=1)

        # Panel Izquierdo: Lista de atajos
        left_card = tk.Frame(
            body,
            bg=BG_CARD,
            padx=14,
            pady=12,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        left_card.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

        ttk.Label(left_card, text="ATAJOS CONFIGURADOS", style="Section.TLabel").pack(anchor="w", pady=(0, 8))

        tree_frame = tk.Frame(left_card, bg=BG_INPUT)
        tree_frame.pack(fill="both", expand=True)

        columns = ("estado", "tecla", "nombre", "preview")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("estado", text="Estado")
        self.tree.heading("tecla", text="Tecla")
        self.tree.heading("nombre", text="Nombre")
        self.tree.heading("preview", text="Texto")

        self.tree.column("estado", width=65, anchor="center", stretch=False)
        self.tree.column("tecla", width=100, anchor="w", stretch=False)
        self.tree.column("nombre", width=130, anchor="w")
        self.tree.column("preview", width=165, anchor="w")

        scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        self.tree.bind("<<TreeviewSelect>>", self._on_tree_select)

        list_btns = tk.Frame(left_card, bg=BG_CARD, pady=10)
        list_btns.pack(fill="x")

        self._make_button(
            list_btns,
            "+ Nuevo atajo",
            self._new_macro,
            bg=ACCENT_PURPLE,
            hover_bg=ACCENT_PURPLE_HOVER,
        ).pack(side="left", padx=(0, 6))

        self._make_button(
            list_btns,
            "Activar / Pausar",
            self._toggle_selected_macro,
        ).pack(side="left", padx=(0, 6))

        self._make_button(
            list_btns,
            "Eliminar",
            self._delete_selected_macro,
            bg="#7F1D1D",
            hover_bg="#991B1B",
        ).pack(side="right")

        # Panel Derecho: Editor
        right_card = tk.Frame(
            body,
            bg=BG_CARD,
            padx=16,
            pady=12,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        right_card.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

        ttk.Label(right_card, text="CONFIGURAR ATAJO", style="Section.TLabel").pack(anchor="w", pady=(0, 10))

        ttk.Label(right_card, text="Nombre o descripción:").pack(anchor="w")
        self.name_var = tk.StringVar()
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

        ttk.Label(right_card, text="Tecla, combinación o botón del mouse (ej: f8, mouse:x1, mouse:x2):").pack(
            anchor="w"
        )
        hk_row = tk.Frame(right_card, bg=BG_CARD)
        hk_row.pack(fill="x", pady=(3, 10))

        self.hotkey_var = tk.StringVar()
        self.hotkey_entry = tk.Entry(
            hk_row,
            textvariable=self.hotkey_var,
            bg=BG_INPUT,
            fg=ACCENT_PURPLE,
            insertbackground=FG_TEXT,
            relief="flat",
            highlightbackground=BORDER,
            highlightthickness=1,
            font=("Consolas", 11, "bold"),
        )
        self.hotkey_entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))

        self.capture_btn = self._make_button(
            hk_row,
            "Capturar tecla / mouse...",
            self._start_key_capture,
            bg=ACCENT_BLUE,
            hover_bg=ACCENT_BLUE_HOVER,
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
        ttk.Label(mode_frame, text="Modo de envío:").pack(side="left", padx=(0, 12))

        self.mode_var = tk.StringVar(value="paste")
        ttk.Radiobutton(mode_frame, text="Pegar rápido (Ctrl+V)", variable=self.mode_var, value="paste").pack(
            side="left", padx=(0, 12)
        )
        ttk.Radiobutton(mode_frame, text="Escribir tecla por tecla", variable=self.mode_var, value="type").pack(
            side="left"
        )

        opts_frame = tk.Frame(right_card, bg=BG_CARD)
        opts_frame.pack(fill="x", pady=(0, 12))

        self.enter_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts_frame, text="Presionar Enter al finalizar", variable=self.enter_var).pack(
            side="left", padx=(0, 16)
        )

        self.enabled_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(opts_frame, text="Atajo activo", variable=self.enabled_var).pack(side="left")

        save_row = tk.Frame(right_card, bg=BG_CARD)
        save_row.pack(fill="x")

        self._make_button(
            save_row,
            "Guardar atajo",
            self._save_current_macro,
            bg=ACCENT_PURPLE,
            hover_bg=ACCENT_PURPLE_HOVER,
            padx=20,
            pady=8,
        ).pack(side="right")

        # Panel Inferior: Configuración General
        settings_card = tk.Frame(
            self.root,
            bg=BG_CARD,
            padx=14,
            pady=10,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        settings_card.pack(fill="x", padx=18, pady=(10, 6))

        ttk.Label(settings_card, text="CONFIGURACIÓN GENERAL", style="Section.TLabel").pack(anchor="w", pady=(0, 6))

        settings_row = tk.Frame(settings_card, bg=BG_CARD)
        settings_row.pack(fill="x")

        self.autostart_var = tk.BooleanVar(value=self.config.autostart)
        ttk.Checkbutton(
            settings_row,
            text="Iniciar automáticamente con Windows",
            variable=self.autostart_var,
            command=self._on_general_setting_changed,
        ).pack(side="left", padx=(0, 18))

        self.start_min_var = tk.BooleanVar(value=self.config.start_minimized)
        ttk.Checkbutton(
            settings_row,
            text="Iniciar minimizado en bandeja",
            variable=self.start_min_var,
            command=self._on_general_setting_changed,
        ).pack(side="left", padx=(0, 18))

        self.restore_clip_var = tk.BooleanVar(value=self.config.restore_clipboard)
        ttk.Checkbutton(
            settings_row,
            text="Restaurar portapapeles tras pegar",
            variable=self.restore_clip_var,
            command=self._on_general_setting_changed,
        ).pack(side="left", padx=(0, 18))

        delay_box = tk.Frame(settings_row, bg=BG_CARD)
        delay_box.pack(side="right")
        ttk.Label(delay_box, text="Retraso (ms):").pack(side="left", padx=(0, 6))
        self.delay_var = tk.StringVar(value=str(self.config.send_delay_ms))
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
            buttonbackground="#1A133B",
            relief="flat",
        )
        delay_spin.pack(side="left")
        delay_spin.bind("<FocusOut>", lambda _e: self._on_general_setting_changed())
        delay_spin.bind("<Return>", lambda _e: self._on_general_setting_changed())

        # Barra de estado inferior
        # Barra de dispositivos detectados + estado inferior
        self.devices_bar = tk.Label(
            self.root,
            text=format_device_summary(list_input_devices()),
            bg="#080519",
            fg=ACCENT_BLUE,
            anchor="w",
            padx=18,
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
            padx=18,
            pady=6,
            font=("Segoe UI", 9),
        )
        self.status_bar.pack(fill="x")

        self._update_pause_ui()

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

    def _refresh_macro_list(self) -> None:
        for row in self.tree.get_children():
            self.tree.delete(row)

        for macro in self.config.macros:
            estado = "Activo" if macro.enabled else "Pausado"
            preview = macro.text.replace("\n", " ").strip()
            if len(preview) > 36:
                preview = preview[:33] + "..."
            self.tree.insert(
                "",
                "end",
                iid=macro.id,
                values=(estado, format_trigger_label(macro.hotkey), macro.name, preview),
            )

    def _select_macro_by_id(self, macro_id: str) -> None:
        if macro_id in self.tree.get_children():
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

    def _clear_editor(self) -> None:
        self._selected_id = None
        self.name_var.set("")
        self.hotkey_var.set("")
        self.text_box.delete("1.0", "end")
        self.mode_var.set("paste")
        self.enter_var.set(False)
        self.enabled_var.set(True)

    def _new_macro(self) -> None:
        self.tree.selection_remove(self.tree.selection())
        self._clear_editor()
        self.name_var.set("Nuevo atajo")
        self.name_entry.focus_set()
        self._set_status("Configura la tecla y el texto, luego presiona 'Guardar atajo'.")

    def _start_key_capture(self) -> None:
        self.capture_btn.configure(text="Presiona tecla o mouse...", state="disabled")
        self._set_status("Esperando tecla o botón del mouse... (Ej: F8, Ctrl+Alt+1, Mouse Lateral X1/X2)")

        def on_captured(hk: str) -> None:
            self.root.after(0, lambda: self._finish_key_capture(hk))

        def on_err(err: str) -> None:
            self.root.after(0, lambda: self._finish_key_capture("", err))

        self.engine.capture_hotkey_async(on_captured=on_captured, on_error=on_err)

    def _finish_key_capture(self, hk: str, error: str | None = None) -> None:
        self.capture_btn.configure(text="Capturar tecla / mouse...", state="normal")
        if error:
            self._set_status(f"Error al capturar: {error}", is_error=True)
            return
        self.hotkey_var.set(hk)
        self._set_status(f"Disparador capturado: {format_trigger_label(hk)} ({hk}). No olvides guardar.")

    def _open_devices_dialog(self) -> None:
        win = tk.Toplevel(self.root)
        win.title(f"{APP_NAME} — Dispositivos HID Detectados")
        win.geometry("680x360")
        win.configure(bg=BG_MAIN)
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win,
            text="Teclados y Ratones detectados (Windows Raw Input / HID)",
            bg=BG_MAIN,
            fg=FG_TEXT,
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", padx=16, pady=(14, 8))

        cols = ("tipo", "nombre", "vidpid", "capacidad")
        tree = ttk.Treeview(win, columns=cols, show="headings")
        tree.heading("tipo", text="Tipo")
        tree.heading("nombre", text="Dispositivo / Marca")
        tree.heading("vidpid", text="VID:PID")
        tree.heading("capacidad", text="Teclas / Botones")
        tree.column("tipo", width=90, anchor="center", stretch=False)
        tree.column("nombre", width=330, anchor="w")
        tree.column("vidpid", width=95, anchor="center", stretch=False)
        tree.column("capacidad", width=120, anchor="center", stretch=False)
        tree.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        def populate() -> None:
            for item in tree.get_children():
                tree.delete(item)
            devs = list_input_devices()
            self.devices_bar.configure(text=format_device_summary(devs))
            for d in devs:
                tipo = "Teclado" if d.device_type == "keyboard" else "Mouse"
                cap = f"{d.count} teclas" if d.device_type == "keyboard" else f"{d.count} botones"
                tree.insert("", "end", values=(tipo, d.name, d.vid_pid, cap))

        populate()

        btn_row = tk.Frame(win, bg=BG_MAIN, padx=16, pady=10)
        btn_row.pack(fill="x")
        self._make_button(btn_row, "Actualizar lista", populate, bg=ACCENT_BLUE, hover_bg=ACCENT_BLUE_HOVER).pack(
            side="left"
        )
        self._make_button(btn_row, "Cerrar", win.destroy).pack(side="right")

    def _save_current_macro(self) -> None:
        name = self.name_var.get().strip() or "Atajo sin nombre"
        hotkey = normalize_hotkey(self.hotkey_var.get())
        text = self.text_box.get("1.0", "end-1c")

        if not hotkey:
            messagebox.showwarning("Falta la tecla", "Asigna una tecla o combinación para este atajo.", parent=self.root)
            return
        if not text:
            messagebox.showwarning("Falta el texto", "Escribe el texto que se enviará automáticamente.", parent=self.root)
            return

        for other in self.config.macros:
            if other.id != self._selected_id and other.enabled and normalize_hotkey(other.hotkey) == hotkey:
                if self.enabled_var.get():
                    messagebox.showwarning(
                        "Tecla duplicada",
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
        warnings = self.engine.reload(self.config)
        self._refresh_macro_list()
        self._select_macro_by_id(saved_id)

        if warnings:
            self._set_status(" | ".join(warnings), is_error=True)
        else:
            self._set_status(f"Atajo '{name}' ({hotkey}) guardado y activo.")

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
        if self.config.macros:
            self._select_macro_by_id(self.config.macros[0].id)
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
