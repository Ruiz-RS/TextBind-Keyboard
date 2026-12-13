"""Motor unificado de atajos globales de teclado y botones del mouse."""

from __future__ import annotations

import threading
import time
from typing import Callable

import keyboard
import pyperclip

from .config import AppConfig, MacroItem
from .mouse_hook import MouseHookManager, is_mouse_trigger

MODIFIER_NAMES = {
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
    """Normaliza una combinación de teclas o botón de mouse."""
    parts = [p.strip().lower() for p in hotkey.split("+") if p.strip()]
    return "+".join(parts)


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
        self._registered_handles: list[object] = []
        self._mouse_macros: dict[str, MacroItem] = {}
        self._mouse_hook = MouseHookManager(on_mouse_event=self._handle_mouse_event)
        self._capturing = False
        self._capture_mouse_cb: Callable[[str], None] | None = None
        self._stopping = False

    def start(self) -> None:
        self._stopping = False
        self._mouse_hook.start()
        self.reload(self._config)

    def stop(self) -> None:
        self._stopping = True
        self._capture_mouse_cb = None
        with self._hook_lock:
            self._clear_hotkeys_locked()
            self._mouse_macros.clear()
        self._mouse_hook.stop()

    def _clear_hotkeys_locked(self) -> None:
        for handle in self._registered_handles:
            try:
                keyboard.remove_hotkey(handle)
            except Exception:
                pass
        self._registered_handles.clear()

    def reload(self, config: AppConfig) -> list[str]:
        """Recarga todos los atajos activos (teclado y mouse) según la configuración."""
        self._config = config
        warnings: list[str] = []

        # Asegurar que el hook de mouse esté iniciado si aún no lo estaba
        if not self._stopping:
            self._mouse_hook.start()

        with self._hook_lock:
            self._clear_hotkeys_locked()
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
                if hk in seen:
                    warnings.append(f"Atajo duplicado '{hk}' en '{macro.name}'.")
                    continue
                seen.add(hk)

                if is_mouse_trigger(hk):
                    self._mouse_macros[hk] = macro
                    continue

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

    def _handle_mouse_event(self, trigger: str) -> None:
        if self._stopping:
            return
        if self._capturing and self._capture_mouse_cb is not None:
            self._capture_mouse_cb(trigger)
            return
        if self._config.paused or self._capturing:
            return
        macro = self._mouse_macros.get(normalize_hotkey(trigger))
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
        timeout_s: float = 15.0,
    ) -> None:
        """Captura la siguiente tecla, combinación o botón del mouse."""
        if self._capturing or self._stopping:
            return

        def worker() -> None:
            self._capturing = True
            with self._hook_lock:
                self._clear_hotkeys_locked()
                self._mouse_macros.clear()

            done = threading.Event()
            result: list[str] = []
            kb_hook = None

            def finish_with(val: str) -> None:
                if not done.is_set():
                    result.append(normalize_hotkey(val))
                    done.set()

            def on_kb(event: keyboard.KeyboardEvent) -> None:
                if event.event_type != keyboard.KEY_DOWN:
                    return
                name = (event.name or "").strip().lower()
                if not name or name in MODIFIER_NAMES:
                    return
                mods: list[str] = []
                if keyboard.is_pressed("ctrl"):
                    mods.append("ctrl")
                if keyboard.is_pressed("alt"):
                    mods.append("alt")
                if keyboard.is_pressed("shift"):
                    mods.append("shift")
                combo = "+".join([*mods, name]) if mods else name
                finish_with(combo)

            def on_mouse(trigger: str) -> None:
                # Ignorar clic izquierdo sin modificadores para no interferir con la UI
                if trigger == "mouse:left":
                    return
                finish_with(trigger)

            try:
                # Breve pausa para evitar capturar el clic del botón "Capturar..."
                time.sleep(0.22)
                kb_hook = keyboard.hook(on_kb, suppress=False)
                self._capture_mouse_cb = on_mouse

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
                self._capture_mouse_cb = None
                if kb_hook is not None:
                    try:
                        keyboard.unhook(kb_hook)
                    except Exception:
                        pass
                self._capturing = False
                if not self._stopping:
                    self.reload(self._config)

        threading.Thread(target=worker, daemon=True).start()
