"""Auto-actualizador desde GitHub Releases para TextBind Keyboard."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from . import APP_NAME, __version__

GITHUB_REPO = "Ruiz-RS/TextBind-Keyboard"
LATEST_RELEASE_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
PREFERRED_ASSET_NAME = "TextBindKeyboard.exe"


@dataclass(frozen=True)
class ReleaseInfo:
    version: str
    tag: str
    download_url: str
    asset_name: str
    html_url: str
    notes: str = ""


def parse_version(version_str: str) -> tuple[int, ...]:
    """Convierte 'v2.4.0' o '2.4.0' en una tupla comparable (2, 4, 0)."""
    nums = re.findall(r"\d+", version_str or "")
    if not nums:
        return (0,)
    return tuple(int(n) for n in nums)


def is_newer_version(remote: str, current: str) -> bool:
    """Retorna True si la versión remota es estrictamente mayor que la actual."""
    r_parts = list(parse_version(remote))
    c_parts = list(parse_version(current))
    max_len = max(len(r_parts), len(c_parts))
    r_parts.extend([0] * (max_len - len(r_parts)))
    c_parts.extend([0] * (max_len - len(c_parts)))
    return tuple(r_parts) > tuple(c_parts)


def parse_release_payload(payload: dict[str, object], current_version: str = __version__) -> ReleaseInfo | None:
    """Extrae la información de actualización si la release es más reciente."""
    tag = str(payload.get("tag_name") or "").strip()
    if not tag or not is_newer_version(tag, current_version):
        return None

    assets = payload.get("assets")
    if not isinstance(assets, list):
        return None

    chosen_url = ""
    chosen_name = ""
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        name = str(asset.get("name") or "")
        url = str(asset.get("browser_download_url") or "")
        if name == PREFERRED_ASSET_NAME and url.startswith("https://"):
            chosen_url = url
            chosen_name = name
            break

    if not chosen_url:
        return None

    return ReleaseInfo(
        version=tag.lstrip("vV"),
        tag=tag,
        download_url=chosen_url,
        asset_name=chosen_name,
        html_url=str(payload.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases/tag/{tag}"),
        notes=str(payload.get("body") or "").strip(),
    )


def check_latest_release(current_version: str = __version__, timeout_s: float = 6.0) -> ReleaseInfo | None:
    """Consulta la última release en GitHub y devuelve ReleaseInfo si hay actualización."""
    req = urllib.request.Request(
        LATEST_RELEASE_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{APP_NAME.replace(' ', '')}/{current_version}",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if not isinstance(data, dict):
        return None
    return parse_release_payload(data, current_version=current_version)


def download_and_launch_updater(
    release: ReleaseInfo,
    on_progress: Callable[[str], None] | None = None,
) -> tuple[bool, str]:
    """Descarga el nuevo TextBindKeyboard.exe desde GitHub y programa su reemplazo automático."""
    if not getattr(sys, "frozen", False):
        return False, f"Ejecución desde código fuente. Descarga la release {release.tag} en {release.html_url}"

    target_exe = Path(sys.executable).resolve()
    temp_dir = Path(tempfile.gettempdir())
    staged_exe = temp_dir / "TextBindKeyboard_update.exe"
    updater_bat = temp_dir / "textbind_self_update.bat"

    if on_progress:
        on_progress(f"Descargando {release.tag} desde GitHub...")

    req = urllib.request.Request(
        release.download_url,
        headers={"User-Agent": f"{APP_NAME.replace(' ', '')}/{__version__}"},
    )
    with urllib.request.urlopen(req, timeout=45.0) as resp:
        data = resp.read()

    if len(data) < 1_000_000 or not data.startswith(b"MZ"):
        return False, "El archivo descargado desde GitHub no es un ejecutable válido."

    staged_exe.write_bytes(data)

    if on_progress:
        on_progress("Aplicando actualización y reiniciando...")

    bat_content = (
        "@echo off\n"
        "timeout /t 1 /nobreak >nul\n"
        ":waitloop\n"
        f'move /y "{staged_exe}" "{target_exe}" >nul 2>&1\n'
        "if errorlevel 1 (\n"
        "  timeout /t 1 /nobreak >nul\n"
        "  goto waitloop\n"
        ")\n"
        f'start "" "{target_exe}"\n'
        'del /f /q "%~f0" >nul 2>&1\n'
    )
    updater_bat.write_text(bat_content, encoding="utf-8")

    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        ["cmd.exe", "/c", str(updater_bat)],
        creationflags=creation_flags,
        close_fds=True,
    )
    return True, f"Actualización {release.tag} descargada. Reiniciando {APP_NAME}..."
