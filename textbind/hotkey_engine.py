"""Motor unificado de atajos globales de teclado y botones del mouse (Win32 nativo)."""

from __future__ import annotations

import threading
import time
from typing import Callable

import pyperclip

from .config import AppConfig, MacroItem
from .mouse_hook import MouseHookManager, is_mouse_trigger
from .win32_input import (
    KeyboardHookManager,
    canonicalize_key_name,
    send_ctrl_v,
    send_enter,
    send_unicode_text,
)

MODIFIER_ORDER = ("ctrl", "alt", "shift", "windows")
MODIFIER_ALIASES = {
    "ctrl",
    "left ctrl",
    "right ctrl",
    "alt",
    "left alt",
    "right alt",
    "alt gr",
    "shift",
    "left shift",
    "right shift",
    "windows",
    "left windows",
    "right windows",
}


def normalize_hotkey(hotkey: str) -> str:
    """Normaliza una combinación de teclas o botón de mouse en orden canónico."""
    raw_parts = [canonicalize_key_name(p) for p in hotkey.split("+") if p.strip()]
    if not raw_parts:
        return ""

    mods: set[str] = set()
    main_parts: list[str] = []
    for part in raw_parts:
        if part in ("ctrl", "left ctrl", "right ctrl"):
            mods.add("ctrl")
        elif part in ("alt", "left alt", "right alt", "alt gr"):
            mods.add("alt")
        elif part in ("shift", "left shift", "right shift"):
            mods.add("shift")
        elif part in ("windows", "left windows", "right windows"):
            mods.add("windows")
        else:
            main_parts.append(part)

    ordered_mods = [m for m in MODIFIER_ORDER if m in mods]
    return "+".join([*ordered_mods, *main_parts])


class HotkeyEngine:
    """Administra el registro de hotkeys de teclado, botones de mouse y ejecución de macros."""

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
        self._kb_macros: dict[str, MacroItem] = {}
        self._mouse_macros: dict[str, MacroItem] = {}
        self._kb_hook = KeyboardHookManager(
            on_key_combo=self._handle_kb_event,
            should_suppress=self._should_suppress_trigger,
        )
        self._mouse_hook = MouseHookManager(
            on_mouse_event=self._handle_mouse_event,
            should_suppress=self._should_suppress_trigger,
        )
        self._capturing = False
        self._capture_cb: Callable[[str], None] | None = None
        self._stopping = False

    def _should_suppress_trigger(self, trigger: str) -> bool:
        if self._stopping or self._capturing or self._config.paused:
            return False
        norm = normalize_hotkey(trigger)
        if not norm:
            return False
        return norm in self._kb_macros or norm in self._mouse_macros

    def start(self) -> None:
        self._stopping = False
        self._kb_hook.start()
        self._mouse_hook.start()
        self.reload(self._config)

    def stop(self) -> None:
        self._stopping = True
        self._capture_cb = None
        with self._hook_lock:
            self._kb_macros.clear()
            self._mouse_macros.clear()
        self._kb_hook.stop()
        self._mouse_hook.stop()

    def reload(self, config: AppConfig) -> list[str]:
        """Recarga todos los atajos activos (teclado y mouse) según la configuración."""
        self._config = config
        warnings: list[str] = []

        if not self._stopping:
            self._kb_hook.start()
            self._mouse_hook.start()

        with self._hook_lock:
            self._kb_macros.clear()
            self._mouse_macros.clear()
            if self._stopping or config.paused or self._capturing:
                return warnings

            seen: set[str] = set()
            for macro in config.macros:
                if not macro.enabled:
                    continue
                hk = normalize_hotkey(macro.hotkey)
                if not hk or not macro.text:
                    continue
                if hk in MODIFIER_ALIASES:
                    warnings.append(
                        f"El atajo '{macro.name}' solo tiene un modificador ('{hk}'); asigna una tecla o botón."
                    )
                    continue
                if hk in seen:
                    warnings.append(f"Atajo duplicado '{hk}' en '{macro.name}'.")
                    continue
                seen.add(hk)

                if is_mouse_trigger(hk):
                    self._mouse_macros[hk] = macro
                else:
                    self._kb_macros[hk] = macro

        return warnings

    def _handle_kb_event(self, combo: str) -> None:
        if self._stopping:
            return
        norm = normalize_hotkey(combo)
        if not norm:
            return
        if self._capturing and self._capture_cb is not None:
            self._capture_cb(norm)
            return
        if self._config.paused or self._capturing:
            return
        with self._hook_lock:
            macro = self._kb_macros.get(norm)
        if macro is not None:
            self._dispatch_macro(macro)

    def _handle_mouse_event(self, trigger: str) -> None:
        if self._stopping:
            return
        norm = normalize_hotkey(trigger)
        if not norm:
            return
        if self._capturing and self._capture_cb is not None:
            if norm == "mouse:left":
                return
            self._capture_cb(norm)
            return
        if self._config.paused or self._capturing:
            return
        with self._hook_lock:
            macro = self._mouse_macros.get(norm)
        if macro is not None:
            self._dispatch_macro(macro)

    def _dispatch_macro(self, macro: MacroItem) -> None:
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
                    send_unicode_text(macro.text, interval_s=interval_s)
                    if macro.press_enter:
                        time.sleep(0.03)
                        send_enter()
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
        time.sleep(0.03)
        send_ctrl_v()

        if macro.press_enter:
            time.sleep(0.035)
            send_enter()

        if self._config.restore_clipboard and prev_clip is not None:
            time.sleep(0.18)
            try:
                pyperclip.copy(prev_clip)
            except Exception:
                pass

    def capture_hotkey_async(
        self,
        on_captured: Callable[[str], None],
        on_error: Callable[[str], None] | None = None,
        timeout_s: float = 15.0,
    ) -> None:
        """Captura la siguiente tecla, combinación o botón del mouse."""
        if self._capturing or self._stopping:
            return

        def worker() -> None:
            self._capturing = True
            with self._hook_lock:
                self._kb_macros.clear()
                self._mouse_macros.clear()

            done = threading.Event()
            result: list[str] = []

            def finish_with(val: str) -> None:
                norm = normalize_hotkey(val)
                if norm and not done.is_set():
                    result.append(norm)
                    done.set()

            try:
                self._kb_hook.start()
                self._mouse_hook.start()
                # Breve pausa para evitar capturar el clic del botón "Capturar..."
                time.sleep(0.22)
                self._capture_cb = finish_with

                if not done.wait(timeout=timeout_s):
                    if on_error and not self._stopping:
                        on_error("Tiempo agotado sin detectar tecla o botón de mouse.")
                    return

                if result and not self._stopping:
                    on_captured(result[0])
            except Exception as exc:
                if on_error and not self._stopping:
                    on_error(str(exc))
            finally:
                self._capture_cb = None
                self._capturing = False
                if not self._stopping:
                    self.reload(self._config)

        threading.Thread(target=worker, daemon=True).start()
