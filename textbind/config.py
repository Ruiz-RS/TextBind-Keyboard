"""Gestión de configuración persistente en JSON para TextBind Keyboard."""

from __future__ import annotations

import json
import os
import sys
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from . import APP_ID


def get_config_dir() -> Path:
    """Devuelve el directorio persistente de configuración.

    Cuando corre empaquetado (.exe), usa %APPDATA%\\TextBindKeyboard para
    garantizar permisos de escritura y persistencia entre actualizaciones.
    """
    if getattr(sys, "frozen", False):
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / APP_ID
        return Path.home() / f".{APP_ID.lower()}"
    return Path(__file__).resolve().parent.parent


CONFIG_PATH = get_config_dir() / "config.json"


@dataclass
class MacroItem:
    id: str
    name: str
    hotkey: str
    text: str
    mode: str = "paste"  # "paste" (Ctrl+V) o "type" (tecla por tecla)
    press_enter: bool = False
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MacroItem:
        mode = data.get("mode", "paste")
        if mode not in ("paste", "type"):
            mode = "paste"
        return cls(
            id=str(data.get("id") or uuid.uuid4().hex[:8]),
            name=str(data.get("name", "Atajo")).strip() or "Atajo",
            hotkey=str(data.get("hotkey", "")).strip().lower(),
            text=str(data.get("text", "")),
            mode=mode,
            press_enter=bool(data.get("press_enter", False)),
            enabled=bool(data.get("enabled", True)),
        )


@dataclass
class AppConfig:
    autostart: bool = True
    start_minimized: bool = True
    restore_clipboard: bool = True
    send_delay_ms: int = 80
    type_interval_ms: int = 8
    paused: bool = False
    macros: list[MacroItem] = field(default_factory=list)

    @classmethod
    def default(cls) -> AppConfig:
        return cls(
            autostart=True,
            start_minimized=True,
            restore_clipboard=True,
            send_delay_ms=80,
            type_interval_ms=8,
            paused=False,
            macros=[
                MacroItem(
                    id="ejemplo1",
                    name="Saludo rápido (Ejemplo)",
                    hotkey="f8",
                    text="¡Hola! Este es un texto automático enviado con TextBind Keyboard.",
                    mode="paste",
                    press_enter=False,
                    enabled=True,
                ),
            ],
        )

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AppConfig:
        raw_macros = data.get("macros", [])
        macros = [MacroItem.from_dict(m) for m in raw_macros if isinstance(m, dict)]
        try:
            delay = max(0, min(2000, int(data.get("send_delay_ms", 80))))
        except (TypeError, ValueError):
            delay = 80
        try:
            interval = max(0, min(200, int(data.get("type_interval_ms", 8))))
        except (TypeError, ValueError):
            interval = 8

        return cls(
            autostart=bool(data.get("autostart", True)),
            start_minimized=bool(data.get("start_minimized", True)),
            restore_clipboard=bool(data.get("restore_clipboard", True)),
            send_delay_ms=delay,
            type_interval_ms=interval,
            paused=bool(data.get("paused", False)),
            macros=macros,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "autostart": self.autostart,
            "start_minimized": self.start_minimized,
            "restore_clipboard": self.restore_clipboard,
            "send_delay_ms": self.send_delay_ms,
            "type_interval_ms": self.type_interval_ms,
            "paused": self.paused,
            "macros": [asdict(m) for m in self.macros],
        }


def load_config(path: Path = CONFIG_PATH) -> AppConfig:
    """Carga la configuración desde JSON o crea una por defecto si no existe."""
    if not path.exists():
        cfg = AppConfig.default()
        save_config(cfg, path)
        return cfg
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return AppConfig.default()
        return AppConfig.from_dict(raw)
    except (OSError, json.JSONDecodeError):
        return AppConfig.default()


def save_config(cfg: AppConfig, path: Path = CONFIG_PATH) -> None:
    """Guarda la configuración de forma atómica en UTF-8."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(
        json.dumps(cfg.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    os.replace(tmp_path, path)
