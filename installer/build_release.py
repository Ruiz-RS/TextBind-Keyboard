"""Script de empaquetado para generar TextBindKeyboard.exe y TextBind-Keyboard-Setup.exe."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from textbind.tray import save_brand_ico  # noqa: E402


def run_step(cmd: list[str]) -> None:
    print("+", " ".join(cmd))
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def main() -> int:
    ico_path = ROOT / "assets" / "textbind.ico"
    save_brand_ico(ico_path)
    print(f"Ícono generado en: {ico_path}")

    # 1. Compilar aplicación principal (.exe)
    run_step(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onefile",
            "--windowed",
            f"--icon={ico_path}",
            "--name=TextBindKeyboard",
            str(ROOT / "main.pyw"),
        ]
    )

    app_exe = ROOT / "dist" / "TextBindKeyboard.exe"
    if not app_exe.exists():
        raise FileNotFoundError(f"No se generó {app_exe}")

    # 2. Compilar instalador Windows (.exe) con la app embebida
    run_step(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            "--onefile",
            "--windowed",
            f"--icon={ico_path}",
            f"--add-data={app_exe};payload",
            "--name=TextBind-Keyboard-Setup",
            str(ROOT / "installer" / "setup_gui.py"),
        ]
    )

    setup_exe = ROOT / "dist" / "TextBind-Keyboard-Setup.exe"
    print(f"\nRelease generado:\n- App: {app_exe}\n- Instalador: {setup_exe}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
