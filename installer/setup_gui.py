"""Instalador gráfico de Windows para TextBind Keyboard."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

APP_NAME = "TextBind Keyboard"
APP_ID = "TextBindKeyboard"
APP_VERSION = "2.0.0"
EXE_NAME = "TextBindKeyboard.exe"

BG_MAIN = "#030014"
BG_CARD = "#0B0720"
BG_INPUT = "#060314"
FG_TEXT = "#F8FAFC"
FG_MUTED = "#94A3B8"
ACCENT_PURPLE = "#A855F7"
ACCENT_PURPLE_HOVER = "#9333EA"
ACCENT_BLUE = "#3B82F6"
BORDER = "#241B4B"


def get_payload_exe() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "payload" / EXE_NAME  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent / "dist" / EXE_NAME


def default_install_dir() -> Path:
    local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local_app) / "Programs" / APP_NAME


def create_windows_shortcut(shortcut_path: Path, target_exe: Path, working_dir: Path) -> None:
    shortcut_path.parent.mkdir(parents=True, exist_ok=True)
    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{str(shortcut_path).replace(chr(39), chr(39)*2)}'); "
        f"$s.TargetPath = '{str(target_exe).replace(chr(39), chr(39)*2)}'; "
        f"$s.WorkingDirectory = '{str(working_dir).replace(chr(39), chr(39)*2)}'; "
        f"$s.IconLocation = '{str(target_exe).replace(chr(39), chr(39)*2)},0'; "
        "$s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
        check=True,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def register_autostart(target_exe: Path) -> None:
    import winreg

    run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, APP_ID, 0, winreg.REG_SZ, f'"{target_exe}" --minimized')


def write_uninstaller_and_register(install_dir: Path, target_exe: Path) -> Path:
    import winreg

    uninstaller = install_dir / "uninstall.bat"
    desktop = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop" / f"{APP_NAME}.lnk"
    start_menu = (
        Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
        / "Microsoft"
        / "Windows"
        / "Start Menu"
        / "Programs"
        / f"{APP_NAME}.lnk"
    )

    uninstaller.write_text(
        "@echo off\n"
        f'taskkill /IM "{EXE_NAME}" /F >nul 2>&1\n'
        f'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" /v "{APP_ID}" /f >nul 2>&1\n'
        f'reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\{APP_ID}" /f >nul 2>&1\n'
        f'del /f /q "{desktop}" >nul 2>&1\n'
        f'del /f /q "{start_menu}" >nul 2>&1\n'
        f'del /f /q "{target_exe}" >nul 2>&1\n'
        'start "" /b cmd /c "timeout /t 1 /nobreak >nul & rmdir /s /q ""%~dp0"""\n',
        encoding="utf-8",
    )

    uninstall_key = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_ID}"
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, uninstall_key) as key:
        winreg.SetValueEx(key, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(key, "DisplayVersion", 0, winreg.REG_SZ, APP_VERSION)
        winreg.SetValueEx(key, "Publisher", 0, winreg.REG_SZ, "TextBind Keyboard")
        winreg.SetValueEx(key, "InstallLocation", 0, winreg.REG_SZ, str(install_dir))
        winreg.SetValueEx(key, "DisplayIcon", 0, winreg.REG_SZ, str(target_exe))
        winreg.SetValueEx(key, "UninstallString", 0, winreg.REG_SZ, f'cmd /c "{uninstaller}"')
        winreg.SetValueEx(key, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(key, "NoRepair", 0, winreg.REG_DWORD, 1)
    return uninstaller


class InstallerWizard:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title(f"Instalador — {APP_NAME} v{APP_VERSION}")
        self.root.geometry("580x440")
        self.root.resizable(False, False)
        self.root.configure(bg=BG_MAIN)

        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TCheckbutton", background=BG_CARD, foreground=FG_TEXT, focuscolor=BG_CARD)
        style.map("TCheckbutton", background=[("active", BG_CARD)], foreground=[("active", FG_TEXT)])
        style.configure("TProgressbar", troughcolor=BG_INPUT, background=ACCENT_PURPLE, thickness=8)

        self.install_dir_var = tk.StringVar(value=str(default_install_dir()))
        self.desktop_var = tk.BooleanVar(value=True)
        self.startmenu_var = tk.BooleanVar(value=True)
        self.autostart_var = tk.BooleanVar(value=True)
        self.launch_var = tk.BooleanVar(value=True)

        self._build_ui()

    def _build_ui(self) -> None:
        header = tk.Frame(self.root, bg=BG_MAIN, padx=24, pady=18)
        header.pack(fill="x")
        tk.Label(
            header,
            text=f"{APP_NAME}",
            bg=BG_MAIN,
            fg=FG_TEXT,
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")
        tk.Label(
            header,
            text=f"Asistente de instalación • Versión {APP_VERSION}",
            bg=BG_MAIN,
            fg=ACCENT_PURPLE,
            font=("Segoe UI", 10),
        ).pack(anchor="w", pady=(2, 0))

        card = tk.Frame(
            self.root,
            bg=BG_CARD,
            padx=20,
            pady=18,
            highlightbackground=BORDER,
            highlightthickness=1,
        )
        card.pack(fill="both", expand=True, padx=24, pady=(0, 14))

        tk.Label(
            card,
            text="Carpeta de instalación:",
            bg=BG_CARD,
            fg=FG_TEXT,
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")

        path_row = tk.Frame(card, bg=BG_CARD)
        path_row.pack(fill="x", pady=(6, 14))
        tk.Entry(
            path_row,
            textvariable=self.install_dir_var,
            bg=BG_INPUT,
            fg=FG_TEXT,
            insertbackground=FG_TEXT,
            relief="flat",
            highlightbackground=BORDER,
            highlightthickness=1,
            font=("Segoe UI", 9),
        ).pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))

        tk.Button(
            path_row,
            text="Examinar...",
            command=self._browse_dir,
            bg="#1A133B",
            fg=FG_TEXT,
            activebackground="#2A1F5C",
            relief="flat",
            padx=12,
            pady=4,
            cursor="hand2",
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right")

        ttk.Checkbutton(card, text="Crear acceso directo en el Escritorio", variable=self.desktop_var).pack(
            anchor="w", pady=3
        )
        ttk.Checkbutton(card, text="Crear acceso directo en el Menú Inicio", variable=self.startmenu_var).pack(
            anchor="w", pady=3
        )
        ttk.Checkbutton(card, text="Iniciar automáticamente con Windows", variable=self.autostart_var).pack(
            anchor="w", pady=3
        )
        ttk.Checkbutton(card, text=f"Abrir {APP_NAME} al finalizar", variable=self.launch_var).pack(
            anchor="w", pady=3
        )

        self.status_lbl = tk.Label(
            card,
            text="Listo para instalar.",
            bg=BG_CARD,
            fg=FG_MUTED,
            font=("Segoe UI", 9),
        )
        self.status_lbl.pack(anchor="w", pady=(14, 4))

        self.progress = ttk.Progressbar(card, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(0, 6))

        footer = tk.Frame(self.root, bg=BG_MAIN, padx=24, pady=12)
        footer.pack(fill="x")

        self.install_btn = tk.Button(
            footer,
            text="Instalar ahora",
            command=self._start_install,
            bg=ACCENT_PURPLE,
            fg=FG_TEXT,
            activebackground=ACCENT_PURPLE_HOVER,
            relief="flat",
            padx=20,
            pady=8,
            cursor="hand2",
            font=("Segoe UI", 10, "bold"),
        )
        self.install_btn.pack(side="right")

        tk.Button(
            footer,
            text="Cancelar",
            command=self.root.destroy,
            bg="#1A133B",
            fg=FG_TEXT,
            activebackground="#2A1F5C",
            relief="flat",
            padx=16,
            pady=8,
            cursor="hand2",
            font=("Segoe UI", 10),
        ).pack(side="right", padx=(0, 10))

    def _browse_dir(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.install_dir_var.get(), parent=self.root)
        if chosen:
            self.install_dir_var.set(chosen)

    def _set_progress(self, val: int, text: str) -> None:
        self.root.after(0, lambda: (self.progress.configure(value=val), self.status_lbl.configure(text=text)))

    def _start_install(self) -> None:
        self.install_btn.configure(state="disabled")
        threading.Thread(target=self._run_install, daemon=True).start()

    def _run_install(self) -> None:
        try:
            payload = get_payload_exe()
            if not payload.exists():
                raise FileNotFoundError(f"No se encontró el ejecutable empaquetado: {payload}")

            install_dir = Path(self.install_dir_var.get().strip())
            install_dir.mkdir(parents=True, exist_ok=True)
            target_exe = install_dir / EXE_NAME

            self._set_progress(15, "Cerrando instancias previas...")
            subprocess.run(
                ["taskkill", "/IM", EXE_NAME, "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )

            self._set_progress(40, f"Copiando {EXE_NAME}...")
            shutil.copy2(payload, target_exe)

            if self.desktop_var.get():
                self._set_progress(60, "Creando acceso directo en el Escritorio...")
                desktop_lnk = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop" / f"{APP_NAME}.lnk"
                create_windows_shortcut(desktop_lnk, target_exe, install_dir)

            if self.startmenu_var.get():
                self._set_progress(75, "Creando acceso directo en el Menú Inicio...")
                start_lnk = (
                    Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
                    / "Microsoft"
                    / "Windows"
                    / "Start Menu"
                    / "Programs"
                    / f"{APP_NAME}.lnk"
                )
                create_windows_shortcut(start_lnk, target_exe, install_dir)

            if self.autostart_var.get():
                self._set_progress(85, "Configurando inicio automático con Windows...")
                register_autostart(target_exe)

            self._set_progress(95, "Registrando desinstalador...")
            write_uninstaller_and_register(install_dir, target_exe)

            self._set_progress(100, "¡Instalación completada con éxito!")

            if self.launch_var.get():
                subprocess.Popen([str(target_exe)], cwd=str(install_dir))

            self.root.after(
                0,
                lambda: (
                    messagebox.showinfo(
                        "Instalación completada",
                        f"{APP_NAME} se instaló correctamente en:\n{install_dir}",
                        parent=self.root,
                    ),
                    self.root.destroy(),
                ),
            )
        except Exception as exc:
            self.root.after(
                0,
                lambda: (
                    self.install_btn.configure(state="normal"),
                    messagebox.showerror("Error de instalación", str(exc), parent=self.root),
                ),
            )

    def run(self) -> None:
        self.root.mainloop()


if __name__ == "__main__":
    InstallerWizard().run()
