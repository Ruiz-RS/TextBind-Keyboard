"""Punto de entrada principal de TextBind Keyboard."""

from __future__ import annotations

import argparse
import ctypes
import sys

from textbind import APP_NAME
from textbind.config import load_config
from textbind.gui import TextBindApp

MUTEX_NAME = "Global\\TextBindKeyboardSingleInstanceMutex"
ERROR_ALREADY_EXISTS = 183


def enable_dpi_awareness() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def acquire_single_instance() -> object | None:
    """Evita abrir múltiples instancias simultáneas en Windows."""
    if sys.platform != "win32":
        return object()
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not handle:
        return object()
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return None
    return handle


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} - Automatizador de textos")
    parser.add_argument(
        "--minimized",
        action="store_true",
        help="Inicia directamente minimizado en la bandeja del sistema.",
    )
    args = parser.parse_args()

    mutex_handle = acquire_single_instance()
    if mutex_handle is None:
        if not args.minimized and sys.platform == "win32":
            ctypes.windll.user32.MessageBoxW(
                None,
                f"{APP_NAME} ya se está ejecutando en la bandeja del sistema (junto al reloj de Windows).",
                APP_NAME,
                0x40,
            )
        return 0

    enable_dpi_awareness()
    config = load_config()
    start_min = args.minimized and config.start_minimized

    app = TextBindApp(config=config, start_minimized=start_min)
    try:
        app.run()
    finally:
        if sys.platform == "win32" and mutex_handle is not None:
            ctypes.windll.kernel32.CloseHandle(mutex_handle)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
