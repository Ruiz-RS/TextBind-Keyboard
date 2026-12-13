"""Componentes visuales interactivos estilo Logitech G HUB para Mouse y Teclado."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from .config import MacroItem
from .hotkey_engine import normalize_hotkey

# Paleta estilo Logitech G HUB + acentos TextBind
BG_MAIN = "#0B0D12"
BG_SURFACE = "#12151E"
BG_CARD = "#161A25"
BG_CARD_HOVER = "#1E2333"
BG_INPUT = "#0E1118"
BORDER = "#262C3D"
FG_TEXT = "#F1F5F9"
FG_MUTED = "#8B95A5"
ACCENT_CYAN = "#00A8FC"
ACCENT_CYAN_HOVER = "#008FD6"
ACCENT_PURPLE = "#A855F7"
ACCENT_PURPLE_HOVER = "#9333EA"
GREEN = "#22C55E"
AMBER = "#F59E0B"
RED = "#EF4444"


def draw_mouse_thumbnail(canvas: tk.Canvas, width: int = 240, height: int = 165) -> None:
    """Dibuja una ilustración vectorial limpia de mouse gaming estilo G HUB."""
    canvas.delete("all")
    cx = width // 2
    cy = height // 2

    # Sombra sutil
    canvas.create_oval(cx - 46, cy - 66, cx + 46, cy + 72, fill="#080A0F", outline="")
    # Cuerpo principal del mouse
    canvas.create_oval(cx - 42, cy - 68, cx + 42, cy + 68, fill="#23293A", outline="#384158", width=2)
    # División botones L / R
    canvas.create_line(cx, cy - 68, cx, cy - 10, fill="#0E1118", width=2)
    canvas.create_arc(cx - 41, cy - 26, cx + 41, cy + 10, start=180, extent=180, style="arc", outline="#0E1118", width=2)
    # Rueda central iluminada
    canvas.create_rectangle(cx - 5, cy - 50, cx + 5, cy - 24, fill=ACCENT_CYAN, outline="#0E1118", width=1)
    # Botones laterales izquierdos
    canvas.create_rectangle(cx - 45, cy - 16, cx - 40, cy - 2, fill=ACCENT_PURPLE, outline="")
    canvas.create_rectangle(cx - 45, cy + 2, cx - 40, cy + 16, fill="#475569", outline="")
    # Emblema inferior
    canvas.create_oval(cx - 8, cy + 26, cx + 8, cy + 42, fill="", outline=ACCENT_CYAN, width=2)


def draw_keyboard_thumbnail(canvas: tk.Canvas, width: int = 260, height: int = 165) -> None:
    """Dibuja una ilustración vectorial limpia de teclado mecánico estilo G HUB."""
    canvas.delete("all")
    x0, y0 = 18, 34
    x1, y1 = width - 18, height - 30

    # Marco del teclado con brillo sutil
    canvas.create_rectangle(x0 - 2, y0 - 2, x1 + 2, y1 + 2, fill="#0D1524", outline=ACCENT_CYAN, width=1)
    canvas.create_rectangle(x0, y0, x1, y1, fill="#1E2433", outline="#384158", width=2)

    rows = 5
    cols = 14
    pad_x = 8
    pad_y = 8
    avail_w = (x1 - x0) - pad_x * 2
    avail_h = (y1 - y0) - pad_y * 2
    kw = avail_w / cols
    kh = avail_h / rows

    for r in range(rows):
        c = 0
        while c < cols:
            span = 1
            if r == rows - 1 and c == 4:
                span = 5  # Barra espaciadora
            kx0 = x0 + pad_x + c * kw + 1.5
            ky0 = y0 + pad_y + r * kh + 1.5
            kx1 = x0 + pad_x + (c + span) * kw - 1.5
            ky1 = y0 + pad_y + (r + 1) * kh - 1.5

            if r == 0 and c == 0:
                fill = ACCENT_CYAN
            elif r == 0 and 1 <= c <= 4:
                fill = "#2B354B"
            else:
                fill = "#131722"
            canvas.create_rectangle(kx0, ky0, kx1, ky1, fill=fill, outline="#2D3548", width=1)
            c += span


class InteractiveMouseCanvas(tk.Canvas):
    """Diagrama interactivo de Mouse estilo Logitech G HUB con nodos asignables."""

    # (trigger, label, anchor_dx, anchor_dy, label_dx, label_dy, align)
    NODES: list[tuple[str, str, int, int, int, int, str]] = [
        ("mouse:middle", "Clic Central (Rueda)", 0, -95, 0, -148, "center"),
        ("ctrl+mouse:left", "Clic Primario (Ctrl+Clic)", -38, -72, -195, -72, "e"),
        ("mouse:x2", "Lateral 2 (Adelante)", -72, -22, -195, -22, "e"),
        ("mouse:x1", "Lateral 1 (Atrás)", -72, 24, -195, 24, "e"),
        ("mouse:right", "Clic Derecho", 38, -72, 195, -72, "w"),
        ("mouse:wheel_up", "Rueda Arriba", 12, -108, 195, -108, "w"),
        ("mouse:wheel_down", "Rueda Abajo", 12, -35, 195, -35, "w"),
    ]

    def __init__(
        self,
        parent: tk.Widget,
        on_select_trigger: Callable[[str], None],
        **kwargs: object,
    ) -> None:
        super().__init__(
            parent,
            bg=BG_MAIN,
            highlightthickness=0,
            bd=0,
            **kwargs,
        )
        self._on_select_trigger = on_select_trigger
        self._selected_trigger: str = ""
        self._bound_macros: dict[str, MacroItem] = {}
        self.bind("<Configure>", lambda _e: self.redraw())

    def set_state(self, macros: list[MacroItem], selected_trigger: str) -> None:
        self._bound_macros = {
            normalize_hotkey(m.hotkey): m for m in macros if m.enabled and normalize_hotkey(m.hotkey)
        }
        self._selected_trigger = normalize_hotkey(selected_trigger)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 480)
        h = max(self.winfo_height(), 360)
        cx = w // 2
        cy = h // 2 + 24

        # Fondo sutil con halo radial
        self.create_oval(cx - 120, cy - 150, cx + 120, cy + 150, fill="#0F131D", outline="")
        # Cuerpo del mouse
        self.create_oval(cx - 74, cy - 130, cx + 74, cy + 130, fill="#1E2434", outline="#384158", width=2)
        # Botones laterales
        self.create_rectangle(cx - 78, cy - 36, cx - 71, cy - 8, fill="#334155", outline="#475569")
        self.create_rectangle(cx - 78, cy + 8, cx - 71, cy + 38, fill="#334155", outline="#475569")
        # Separación L / R y rueda
        self.create_line(cx, cy - 130, cx, cy - 20, fill="#0B0D12", width=3)
        self.create_arc(cx - 72, cy - 52, cx + 72, cy + 18, start=180, extent=180, style="arc", outline="#0B0D12", width=2)
        self.create_rectangle(cx - 9, cy - 108, cx + 9, cy - 60, fill="#111622", outline=ACCENT_CYAN, width=2)
        # Logo sutil
        self.create_oval(cx - 14, cy + 48, cx + 14, cy + 76, fill="", outline="#3B4763", width=2)

        for trigger, label, adx, ady, ldx, ldy, anchor in self.NODES:
            ax, ay = cx + adx, cy + ady
            lx, ly = cx + ldx, cy + ldy
            is_selected = self._selected_trigger == trigger
            bound = self._bound_macros.get(trigger)

            line_color = ACCENT_PURPLE if is_selected else (ACCENT_CYAN if bound else "#475569")
            node_fill = ACCENT_PURPLE if is_selected else (ACCENT_CYAN if bound else "#E2E8F0")
            text_color = ACCENT_PURPLE if is_selected else (ACCENT_CYAN if bound else FG_TEXT)

            # Línea guía estilo G HUB
            self.create_line(ax, ay, lx, ly, fill=line_color, width=2 if (is_selected or bound) else 1)

            # Punto objetivo clickable
            tag = f"node::{trigger}"
            r = 7 if (is_selected or bound) else 5
            self.create_oval(ax - r, ay - r, ax + r, ay + r, fill=node_fill, outline=BG_MAIN, width=2, tags=(tag,))

            # Etiqueta clickable
            tx = lx + (0 if anchor == "center" else (-6 if anchor == "e" else 6))
            ty = ly - (10 if anchor == "center" else 0)
            display_txt = f"{label}"
            if bound:
                display_txt = f"{label}\n[{bound.name}]"
            self.create_text(
                tx,
                ty,
                text=display_txt,
                fill=text_color,
                anchor=anchor,
                font=("Segoe UI", 9, "bold" if (is_selected or bound) else "normal"),
                tags=(tag,),
            )
            self.tag_bind(tag, "<Button-1>", lambda _e, t=trigger: self._on_select_trigger(t))
            self.tag_bind(tag, "<Enter>", lambda _e: self.configure(cursor="hand2"))
            self.tag_bind(tag, "<Leave>", lambda _e: self.configure(cursor=""))


class InteractiveKeyboardCanvas(tk.Canvas):
    """Diagrama interactivo de Teclado estilo Logitech G HUB con teclas asignables."""

    ROWS: list[list[tuple[str, str, float]]] = [
        [
            ("esc", "ESC", 1.1),
            ("f1", "F1", 1), ("f2", "F2", 1), ("f3", "F3", 1), ("f4", "F4", 1),
            ("f5", "F5", 1), ("f6", "F6", 1), ("f7", "F7", 1), ("f8", "F8", 1),
            ("f9", "F9", 1), ("f10", "F10", 1), ("f11", "F11", 1), ("f12", "F12", 1),
            ("plus", "+", 1.2),
        ],
        [
            ("1", "1", 1), ("2", "2", 1), ("3", "3", 1), ("4", "4", 1), ("5", "5", 1),
            ("6", "6", 1), ("7", "7", 1), ("8", "8", 1), ("9", "9", 1), ("0", "0", 1),
            ("minus", "-", 1), ("backspace", "⌫", 2.1),
        ],
        [
            ("tab", "TAB", 1.4), ("q", "Q", 1), ("w", "W", 1), ("e", "E", 1), ("r", "R", 1),
            ("t", "T", 1), ("y", "Y", 1), ("u", "U", 1), ("i", "I", 1), ("o", "O", 1),
            ("p", "P", 1), ("enter", "ENTER", 1.7),
        ],
        [
            ("caps lock", "CAPS", 1.6), ("a", "A", 1), ("s", "S", 1), ("d", "D", 1), ("f", "F", 1),
            ("g", "G", 1), ("h", "H", 1), ("j", "J", 1), ("k", "K", 1), ("l", "L", 1),
            ("ñ", "Ñ", 1), ("right", "→", 1.5),
        ],
        [
            ("shift", "SHIFT", 1.8), ("z", "Z", 1), ("x", "X", 1), ("c", "C", 1), ("v", "V", 1),
            ("b", "B", 1), ("n", "N", 1), ("m", "M", 1), ("space", "SPACE", 2.4),
            ("alt gr", "ALT GR", 1.3), ("right ctrl", "R-CTRL", 1.3),
        ],
    ]

    def __init__(
        self,
        parent: tk.Widget,
        on_select_trigger: Callable[[str], None],
        **kwargs: object,
    ) -> None:
        super().__init__(
            parent,
            bg=BG_MAIN,
            highlightthickness=0,
            bd=0,
            **kwargs,
        )
        self._on_select_trigger = on_select_trigger
        self._selected_trigger: str = ""
        self._bound_macros: dict[str, MacroItem] = {}
        self.bind("<Configure>", lambda _e: self.redraw())

    def set_state(self, macros: list[MacroItem], selected_trigger: str) -> None:
        self._bound_macros = {
            normalize_hotkey(m.hotkey): m for m in macros if m.enabled and normalize_hotkey(m.hotkey)
        }
        self._selected_trigger = normalize_hotkey(selected_trigger)
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 520)
        h = max(self.winfo_height(), 280)

        kb_w = min(w - 32, 660)
        kb_h = min(h - 44, 250)
        x0 = (w - kb_w) // 2
        y0 = (h - kb_h) // 2
        x1 = x0 + kb_w
        y1 = y0 + kb_h

        # Chasis del teclado
        self.create_rectangle(x0 - 2, y0 - 2, x1 + 2, y1 + 2, fill="#0D1422", outline="#28334A", width=1)
        self.create_rectangle(x0, y0, x1, y1, fill="#161B28", outline="#2E374D", width=2)

        pad = 12
        row_h = (kb_h - pad * 2) / len(self.ROWS)

        for r_idx, row in enumerate(self.ROWS):
            total_units = sum(u for _, _, u in row)
            unit_w = (kb_w - pad * 2) / total_units
            cur_x = x0 + pad
            ky0 = y0 + pad + r_idx * row_h + 3
            ky1 = y0 + pad + (r_idx + 1) * row_h - 3

            for key_id, label, units in row:
                kw = units * unit_w
                kx0 = cur_x + 2
                kx1 = cur_x + kw - 2
                cur_x += kw

                is_selected = self._selected_trigger == key_id
                bound = self._bound_macros.get(key_id)

                if is_selected:
                    fill = "#3B1B5E"
                    outline = ACCENT_PURPLE
                    fg = "#FFFFFF"
                elif bound:
                    fill = "#0D2D44"
                    outline = ACCENT_CYAN
                    fg = ACCENT_CYAN
                else:
                    fill = "#11151F"
                    outline = "#2A3245"
                    fg = FG_TEXT

                tag = f"key::{key_id}"
                self.create_rectangle(kx0, ky0, kx1, ky1, fill=fill, outline=outline, width=2 if (is_selected or bound) else 1, tags=(tag,))
                self.create_text(
                    (kx0 + kx1) / 2,
                    (ky0 + ky1) / 2,
                    text=label,
                    fill=fg,
                    font=("Segoe UI", 8, "bold" if (is_selected or bound) else "normal"),
                    tags=(tag,),
                )
                self.tag_bind(tag, "<Button-1>", lambda _e, k=key_id: self._on_select_trigger(k))
                self.tag_bind(tag, "<Enter>", lambda _e: self.configure(cursor="hand2"))
                self.tag_bind(tag, "<Leave>", lambda _e: self.configure(cursor=""))
