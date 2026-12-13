"""Ícono y menú de bandeja del sistema (System Tray) para TextBind Keyboard."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

import pystray
from PIL import Image, ImageDraw, ImageFont

from . import APP_NAME


def create_brand_icon_image(paused: bool = False, size: int = 64) -> Image.Image:
    """Genera un ícono futurista (fondo espacial + borde púrpura neón / azul)."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    bg_color = (10, 6, 30, 255) if not paused else (30, 22, 16, 255)
    border_color = (168, 85, 247, 255) if not paused else (245, 158, 11, 255)
    inner_glow = (59, 130, 246, 180) if not paused else (217, 119, 6, 180)

    margin = max(2, size // 24)
    radius = max(6, size // 4)
    stroke = max(2, size // 20)

    draw.rounded_rectangle(
        [margin, margin, size - margin - 1, size - margin - 1],
        radius=radius,
        fill=bg_color,
        outline=border_color,
        width=stroke,
    )
    inner_m = margin + stroke + 1
    draw.rounded_rectangle(
        [inner_m, inner_m, size - inner_m - 1, size - inner_m - 1],
        radius=max(4, radius - 3),
        outline=inner_glow,
        width=max(1, stroke // 2),
    )

    font_size = max(10, int(size * 0.44))
    try:
        font = ImageFont.truetype("segoeuib.ttf", font_size)
    except OSError:
        try:
            font = ImageFont.truetype("segoeui.ttf", font_size)
        except OSError:
            font = ImageFont.load_default()

    label = "TB"
    bbox = draw.textbbox((0, 0), label, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = (size - tw) // 2 - bbox[0]
    ty = (size - th) // 2 - bbox[1] - max(1, size // 32)
    draw.text((tx, ty), label, fill=(248, 250, 252, 255), font=font)

    dot_r = max(3, size // 9)
    dot_color = (34, 197, 94, 255) if not paused else (245, 158, 11, 255)
    cx = size - margin - dot_r - 2
    cy = size - margin - dot_r - 2
    draw.ellipse(
        [cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r],
        fill=dot_color,
        outline=bg_color,
        width=max(1, size // 32),
    )
    return img


def save_brand_ico(output_path: Path) -> Path:
    """Genera y guarda un archivo .ico multi-resolución para Windows."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    base = create_brand_icon_image(paused=False, size=256)
    base.save(
        output_path,
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    return output_path


class TrayController:
    """Controlador del ícono en la bandeja del sistema."""

    def __init__(
        self,
        on_open: Callable[[], None],
        on_toggle_pause: Callable[[], None],
        on_exit: Callable[[], None],
        is_paused: Callable[[], bool],
    ) -> None:
        self._on_open = on_open
        self._on_toggle_pause = on_toggle_pause
        self._on_exit = on_exit
        self._is_paused = is_paused
        self._icon: pystray.Icon | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._icon is not None:
            return
        paused = self._is_paused()
        menu = pystray.Menu(
            pystray.MenuItem(
                "Abrir panel de configuración",
                lambda icon, item: self._on_open(),
                default=True,
            ),
            pystray.MenuItem(
                "Pausar atajos",
                lambda icon, item: self._on_toggle_pause(),
                checked=lambda item: self._is_paused(),
            ),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                f"Salir ({APP_NAME})",
                lambda icon, item: self._on_exit(),
            ),
        )
        self._icon = pystray.Icon(
            name=APP_NAME,
            icon=create_brand_icon_image(paused=paused, size=64),
            title=self._build_title(paused),
            menu=menu,
        )
        self._thread = threading.Thread(target=self._icon.run, daemon=True)
        self._thread.start()

    def _build_title(self, paused: bool) -> str:
        estado = "Pausado" if paused else "Activo"
        return f"{APP_NAME} ({estado})"

    def refresh(self) -> None:
        if self._icon is None:
            return
        paused = self._is_paused()
        self._icon.icon = create_brand_icon_image(paused=paused, size=64)
        self._icon.title = self._build_title(paused)
        try:
            self._icon.update_menu()
        except Exception:
            pass

    def notify(self, title: str, message: str) -> None:
        if self._icon is not None:
            try:
                self._icon.notify(message, title)
            except Exception:
                pass

    def stop(self) -> None:
        if self._icon is not None:
            try:
                self._icon.stop()
            except Exception:
                pass
            self._icon = None
