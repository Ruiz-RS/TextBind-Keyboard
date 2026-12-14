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
    """Diagrama interactivo del teclado Terport Z11 60% ISO Español estilo G HUB."""

    # (key_id, label, width_units, style_kind)
    # style_kind: "yellow" | "white" | "grey" | "hw" (FN hardware)
    ROWS: list[list[tuple[str, str, float, str]]] = [
        [
            ("esc", "ESC", 1.0, "yellow"),
            ("1", "1", 1.0, "grey"),
            ("2", "2", 1.0, "grey"),
            ("3", "3", 1.0, "grey"),
            ("4", "4", 1.0, "grey"),
            ("5", "5", 1.0, "white"),
            ("6", "6", 1.0, "white"),
            ("7", "7", 1.0, "white"),
            ("8", "8", 1.0, "white"),
            ("9", "9", 1.0, "grey"),
            ("0", "0", 1.0, "grey"),
            ("'", "'", 1.0, "grey"),
            ("¿", "¿", 1.0, "grey"),
            ("backspace", "⌫", 2.0, "yellow"),
        ],
        [
            ("tab", "TAB", 1.5, "white"),
            ("q", "Q", 1.0, "grey"),
            ("w", "W", 1.0, "grey"),
            ("e", "E", 1.0, "grey"),
            ("r", "R", 1.0, "grey"),
            ("t", "T", 1.0, "grey"),
            ("y", "Y", 1.0, "grey"),
            ("u", "U", 1.0, "grey"),
            ("i", "I", 1.0, "grey"),
            ("o", "O", 1.0, "grey"),
            ("p", "P", 1.0, "grey"),
            ("´", "´", 1.0, "grey"),
            ("plus", "+", 1.0, "grey"),
            ("enter", "ENTER", 1.5, "white"),
        ],
        [
            ("caps lock", "BLOQ", 1.75, "white"),
            ("a", "A", 1.0, "grey"),
            ("s", "S", 1.0, "grey"),
            ("d", "D", 1.0, "grey"),
            ("f", "F", 1.0, "grey"),
            ("g", "G", 1.0, "grey"),
            ("h", "H", 1.0, "grey"),
            ("j", "J", 1.0, "grey"),
            ("k", "K", 1.0, "grey"),
            ("l", "L", 1.0, "grey"),
            ("ñ", "Ñ", 1.0, "grey"),
            ("{", "{", 1.0, "grey"),
            ("}", "}", 1.0, "grey"),
            ("enter", "↵", 1.25, "white"),
        ],
        [
            ("left shift", "SHIFT", 1.25, "white"),
            ("<", "< >", 1.0, "white"),
            ("z", "Z", 1.0, "grey"),
            ("x", "X", 1.0, "grey"),
            ("c", "C", 1.0, "grey"),
            ("v", "V", 1.0, "grey"),
            ("b", "B", 1.0, "grey"),
            ("n", "N", 1.0, "grey"),
            ("m", "M", 1.0, "grey"),
            (",", ",", 1.0, "grey"),
            (".", ".", 1.0, "grey"),
            ("minus", "-", 1.0, "grey"),
            ("right shift", "SHIFT", 2.75, "white"),
        ],
        [
            ("left ctrl", "CTRL", 1.25, "white"),
            ("left windows", "WIN", 1.25, "white"),
            ("left alt", "ALT", 1.25, "white"),
            ("space", "SPACE • Z11", 6.25, "yellow"),
            ("alt gr", "ALT GR", 1.25, "white"),
            ("__fn__", "FN", 1.25, "hw"),
            ("menu", "MENÚ", 1.25, "white"),
            ("right ctrl", "CTRL", 1.25, "white"),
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
        w = max(self.winfo_width(), 640)
        h = max(self.winfo_height(), 230)

        kb_w = min(w - 32, 860)
        kb_h = min(h - 24, int(kb_w * 0.36))
        if kb_h > h - 20:
            kb_h = max(h - 20, 180)
            kb_w = min(w - 32, int(kb_h / 0.36))
        x0 = (w - kb_w) // 2
        y0 = (h - kb_h) // 2
        x1 = x0 + kb_w
        y1 = y0 + kb_h

        # Chasis compacto 60% del Z11
        self.create_rectangle(x0 - 3, y0 - 3, x1 + 3, y1 + 3, fill="#090C14", outline="#28334A", width=1)
        self.create_rectangle(x0, y0, x1, y1, fill="#11141C", outline="#323B52", width=2)

        pad = 12
        row_h = (kb_h - pad * 2) / len(self.ROWS)

        for r_idx, row in enumerate(self.ROWS):
            total_units = sum(u for _, _, u, _ in row)
            unit_w = (kb_w - pad * 2) / total_units
            cur_x = x0 + pad
            ky0 = y0 + pad + r_idx * row_h + 2.5
            ky1 = y0 + pad + (r_idx + 1) * row_h - 2.5

            for key_id, label, units, style_kind in row:
                kw = units * unit_w
                kx0 = cur_x + 2
                kx1 = cur_x + kw - 2
                cur_x += kw

                is_hw = style_kind == "hw"
                is_selected = not is_hw and self._selected_trigger == key_id
                bound = None if is_hw else self._bound_macros.get(key_id)

                if is_selected:
                    fill = "#3B1B5E"
                    outline = ACCENT_PURPLE
                    fg = "#FFFFFF"
                elif bound:
                    fill = "#0D2D44"
                    outline = ACCENT_CYAN
                    fg = ACCENT_CYAN
                elif style_kind == "yellow":
                    fill = "#3C4614"
                    outline = "#B8D92A"
                    fg = "#ECFCCB"
                elif style_kind == "white":
                    fill = "#272D3D"
                    outline = "#4B556B"
                    fg = "#F8FAFC"
                elif is_hw:
                    fill = "#181C26"
                    outline = "#2C3344"
                    fg = "#64748B"
                else:
                    fill = "#191E2A"
                    outline = "#31394D"
                    fg = "#E2E8F0"

                tag = f"key::{key_id}::{r_idx}"
                self.create_rectangle(
                    kx0,
                    ky0,
                    kx1,
                    ky1,
                    fill=fill,
                    outline=outline,
                    width=2 if (is_selected or bound) else 1,
                    tags=(tag,),
                )
                self.create_text(
                    (kx0 + kx1) / 2,
                    (ky0 + ky1) / 2,
                    text=label,
                    fill=fg,
                    font=("Segoe UI", 7 if len(label) > 4 else 8, "bold" if (is_selected or bound or style_kind == "yellow") else "normal"),
                    tags=(tag,),
                )
                if not is_hw:
                    self.tag_bind(tag, "<Button-1>", lambda _e, k=key_id: self._on_select_trigger(k))
                    self.tag_bind(tag, "<Enter>", lambda _e: self.configure(cursor="hand2"))
                    self.tag_bind(tag, "<Leave>", lambda _e: self.configure(cursor=""))
