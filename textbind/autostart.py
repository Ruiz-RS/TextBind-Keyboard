"""Gestión de inicio automático en Windows mediante el Registro (HKCU Run)."""

from __future__ import annotations

import sys
from pathlib import Path

from . import APP_ID

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_REG_NAME = APP_ID


def get_pythonw_executable() -> str:
    """Devuelve la ruta a pythonw.exe para ejecutar sin ventana de consola."""
    exe = Path(sys.executable)
    if exe.name.lower() == "python.exe":
        candidate = exe.with_name("pythonw.exe")
        if candidate.exists():
            return str(candidate)
    return str(exe)


def build_startup_command(
    main_script: Path | None = None,
    minimized: bool = True,
    frozen_exe: Path | None = None,
) -> str:
    """Construye el comando exacto que se registrará en Windows Run."""
    flag = " --minimized" if minimized else ""
    if frozen_exe is not None:
        return f'"{frozen_exe}"{flag}'
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"{flag}'
    if main_script is None:
        main_script = Path(__file__).resolve().parent.parent / "main.pyw"
    python_exe = get_pythonw_executable()
    return f'"{python_exe}" "{main_script}"{flag}'


def is_autostart_enabled(app_name: str = APP_REG_NAME) -> bool:
    """Verifica si la entrada de inicio automático existe en el registro."""
    if sys.platform != "win32":
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, app_name)
            return bool(value)
    except OSError:
        return False


def set_autostart(
    enabled: bool,
    minimized: bool = True,
    main_script: Path | None = None,
    frozen_exe: Path | None = None,
    app_name: str = APP_REG_NAME,
) -> tuple[bool, str]:
    """Activa o desactiva el inicio automático con Windows.

    Retorna (éxito, mensaje).
    """
    if sys.platform != "win32":
        return False, "El inicio automático solo es compatible con Windows."
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            RUN_KEY_PATH,
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_READ,
        ) as key:
            if enabled:
                cmd = build_startup_command(
                    main_script=main_script,
                    minimized=minimized,
                    frozen_exe=frozen_exe,
                )
                winreg.SetValueEx(key, app_name, 0, winreg.REG_SZ, cmd)
                return True, "Inicio automático activado."
            try:
                winreg.DeleteValue(key, app_name)
            except FileNotFoundError:
                pass
            return True, "Inicio automático desactivado."
    except OSError as exc:
        return False, f"No se pudo modificar el registro: {exc}"
