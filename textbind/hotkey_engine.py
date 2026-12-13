"""Motor global de atajos de teclado y envío automático de texto."""

from __future__ import annotations

import threading
import time
from typing import Callable

import keyboard
import pyperclip

from .config import AppConfig, MacroItem


def normalize_hotkey(hotkey: str) -> str:
    """Normaliza una combinación de teclas para la librería keyboard."""
    parts = [p.strip().lower() for p in hotkey.split("+") if p.strip()]
    return "+".join(parts)


class HotkeyEngine:
    """Administra el registro de hotkeys globales y la ejecución de macros."""

    def __init__(
        self,
        config: AppConfig,
        on_macro_triggered: Callable[[MacroItem], None] | None = None,
        on_error: Callable[[str], None] | None = None,
    ) -> None:
        self._config = config
        self._on_macro_triggered = on_macro_triggered
        self._on_error = on_error
        self._hook_lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._registered_handles: list[object] = []
        self._capturing = False
        self._stopping = False

    def start(self) -> None:
        self._stopping = False
        self.reload(self._config)

    def stop(self) -> None:
        self._stopping = True
        with self._hook_lock:
            self._clear_hotkeys_locked()

    def _clear_hotkeys_locked(self) -> None:
        for handle in self._registered_handles:
            try:
                keyboard.remove_hotkey(handle)
            except Exception:
                pass
        self._registered_handles.clear()

    def reload(self, config: AppConfig) -> list[str]:
        """Recarga todos los atajos activos según la configuración."""
        self._config = config
        warnings: list[str] = []

        with self._hook_lock:
            self._clear_hotkeys_locked()
            if self._stopping or config.paused or self._capturing:
                return warnings

            seen: set[str] = set()
            for macro in config.macros:
                if not macro.enabled:
                    continue
                hk = normalize_hotkey(macro.hotkey)
                if not hk or not macro.text:
                    continue
                if hk in seen:
                    warnings.append(f"Atajo duplicado '{hk}' en '{macro.name}'.")
                    continue
                seen.add(hk)
                try:
                    handle = keyboard.add_hotkey(
                        hk,
                        lambda m=macro: self._dispatch_macro(m),
                        suppress=False,
                        trigger_on_release=True,
                    )
                    self._registered_handles.append(handle)
                except Exception as exc:
                    warnings.append(f"No se pudo registrar '{hk}' ({macro.name}): {exc}")

        return warnings

    def _dispatch_macro(self, macro: MacroItem) -> None:
        """Lanza el envío en un hilo separado para no bloquear el hook de Windows."""
        if self._stopping or self._config.paused or self._capturing:
            return
        threading.Thread(
            target=self._execute_macro,
            args=(macro,),
            daemon=True,
        ).start()

    def _execute_macro(self, macro: MacroItem) -> None:
        with self._send_lock:
            if self._stopping:
                return
            try:
                delay_s = self._config.send_delay_ms / 1000.0
                if delay_s > 0:
                    time.sleep(delay_s)

                if macro.mode == "type":
                    interval_s = self._config.type_interval_ms / 1000.0
                    keyboard.write(macro.text, delay=interval_s)
                    if macro.press_enter:
                        time.sleep(0.03)
                        keyboard.send("enter")
                else:
                    self._send_via_clipboard(macro)

                if self._on_macro_triggered and not self._stopping:
                    self._on_macro_triggered(macro)
            except Exception as exc:
                if self._on_error and not self._stopping:
                    self._on_error(f"Error al enviar '{macro.name}': {exc}")

    def _send_via_clipboard(self, macro: MacroItem) -> None:
        prev_clip: str | None = None
        if self._config.restore_clipboard:
            try:
                prev_clip = pyperclip.paste()
            except Exception:
                prev_clip = None

        pyperclip.copy(macro.text)
        time.sleep(0.025)
        keyboard.send("ctrl+v")

        if macro.press_enter:
            time.sleep(0.035)
            keyboard.send("enter")

        if self._config.restore_clipboard and prev_clip is not None:
            time.sleep(0.16)
            try:
                pyperclip.copy(prev_clip)
            except Exception:
                pass

    def capture_hotkey_async(
        self,
        on_captured: Callable[[str], None],
        on_error: Callable[[str], None] | None = None,
    ) -> None:
        """Captura la siguiente tecla o combinación presionada en segundo plano."""
        if self._capturing or self._stopping:
            return

        def worker() -> None:
            self._capturing = True
            with self._hook_lock:
                self._clear_hotkeys_locked()
            try:
                captured = keyboard.read_hotkey(suppress=False)
                normalized = normalize_hotkey(captured)
                if not self._stopping:
                    on_captured(normalized)
            except Exception as exc:
                if on_error and not self._stopping:
                    on_error(str(exc))
            finally:
                self._capturing = False
                if not self._stopping:
                    self.reload(self._config)

        threading.Thread(target=worker, daemon=True).start()
