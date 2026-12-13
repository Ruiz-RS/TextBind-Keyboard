"""Hook nativo de bajo nivel (WH_MOUSE_LL) para detectar todos los botones del mouse en Windows."""

from __future__ import annotations

import ctypes
import sys
import threading
from ctypes import wintypes
from typing import Callable

WH_MOUSE_LL = 14
WM_QUIT = 0x0012

WM_LBUTTONDOWN = 0x0201
WM_RBUTTONDOWN = 0x0204
WM_MBUTTONDOWN = 0x0207
WM_MOUSEWHEEL = 0x020A
WM_XBUTTONDOWN = 0x020B
WM_MOUSEHWHEEL = 0x020E

LLMHF_INJECTED = 0x00000001

VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12

MOUSE_LABELS: dict[str, str] = {
    "mouse:left": "Mouse Izquierdo",
    "mouse:right": "Mouse Derecho",
    "mouse:middle": "Mouse Central (Rueda)",
    "mouse:x1": "Mouse Lateral 1 (Atrás)",
    "mouse:x2": "Mouse Lateral 2 (Adelante)",
    "mouse:wheel_up": "Rueda Arriba",
    "mouse:wheel_down": "Rueda Abajo",
    "mouse:wheel_left": "Rueda Izquierda",
    "mouse:wheel_right": "Rueda Derecha",
}


class _MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", wintypes.POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


def is_mouse_trigger(trigger: str) -> bool:
    """Retorna True si el disparador contiene un evento de mouse."""
    return "mouse:" in trigger.lower()


def format_trigger_label(trigger: str) -> str:
    """Devuelve una etiqueta legible para teclas o botones del mouse."""
    parts = [p.strip().lower() for p in trigger.split("+") if p.strip()]
    mapped = [MOUSE_LABELS.get(p, p.upper() if len(p) <= 3 else p.capitalize()) for p in parts]
    return " + ".join(mapped) if mapped else "—"


def _current_modifiers() -> list[str]:
    user32 = ctypes.windll.user32
    mods: list[str] = []
    if user32.GetAsyncKeyState(VK_CONTROL) & 0x8000:
        mods.append("ctrl")
    if user32.GetAsyncKeyState(VK_MENU) & 0x8000:
        mods.append("alt")
    if user32.GetAsyncKeyState(VK_SHIFT) & 0x8000:
        mods.append("shift")
    return mods


def _decode_mouse_event(wparam: int, mouse_data: int) -> str | None:
    if wparam == WM_LBUTTONDOWN:
        return "mouse:left"
    if wparam == WM_RBUTTONDOWN:
        return "mouse:right"
    if wparam == WM_MBUTTONDOWN:
        return "mouse:middle"
    if wparam == WM_XBUTTONDOWN:
        xbtn = (mouse_data >> 16) & 0xFFFF
        if xbtn == 1:
            return "mouse:x1"
        if xbtn == 2:
            return "mouse:x2"
        return f"mouse:x{xbtn}"
    if wparam == WM_MOUSEWHEEL:
        delta = ctypes.c_short((mouse_data >> 16) & 0xFFFF).value
        if delta > 0:
            return "mouse:wheel_up"
        if delta < 0:
            return "mouse:wheel_down"
    if wparam == WM_MOUSEHWHEEL:
        delta = ctypes.c_short((mouse_data >> 16) & 0xFFFF).value
        if delta > 0:
            return "mouse:wheel_right"
        if delta < 0:
            return "mouse:wheel_left"
    return None


class MouseHookManager:
    """Administra un hook WH_MOUSE_LL en un hilo dedicado."""

    def __init__(
        self,
        on_mouse_event: Callable[[str], None],
        should_suppress: Callable[[str], bool] | None = None,
    ) -> None:
        self._on_mouse_event = on_mouse_event
        self._should_suppress = should_suppress
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._hook_id: int | None = None
        self._ready = threading.Event()
        self._hook_proc = None  # Mantener referencia viva para evitar GC

    def start(self) -> None:
        if sys.platform != "win32" or self._thread is not None:
            return
        self._ready.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=1.5)

    def stop(self) -> None:
        if sys.platform != "win32" or self._thread is None:
            return
        if self._thread_id is not None:
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        self._thread.join(timeout=1.5)
        self._thread = None
        self._thread_id = None
        self._hook_id = None

    def _run_loop(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()

        hook_cb_type = ctypes.WINFUNCTYPE(
            ctypes.c_ssize_t,
            ctypes.c_int,
            wintypes.WPARAM,
            wintypes.LPARAM,
        )

        user32.SetWindowsHookExW.argtypes = [ctypes.c_int, hook_cb_type, wintypes.HINSTANCE, wintypes.DWORD]
        user32.SetWindowsHookExW.restype = wintypes.HHOOK
        user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
        user32.UnhookWindowsHookEx.restype = wintypes.BOOL

        user32.CallNextHookEx.argtypes = [
            wintypes.HHOOK,
            ctypes.c_int,
            wintypes.WPARAM,
            wintypes.LPARAM,
        ]
        user32.CallNextHookEx.restype = ctypes.c_ssize_t

        def low_level_mouse_proc(n_code: int, w_param: int, l_param: int) -> int:
            if n_code >= 0 and l_param:
                info = ctypes.cast(l_param, ctypes.POINTER(_MSLLHOOKSTRUCT)).contents
                if not (info.flags & LLMHF_INJECTED):
                    btn = _decode_mouse_event(int(w_param), int(info.mouseData))
                    if btn is not None:
                        mods = _current_modifiers()
                        trigger = "+".join([*mods, btn]) if mods else btn
                        suppress = bool(
                            trigger != "mouse:left"
                            and self._should_suppress
                            and self._should_suppress(trigger)
                        )
                        threading.Thread(
                            target=self._on_mouse_event,
                            args=(trigger,),
                            daemon=True,
                        ).start()
                        if suppress:
                            return 1
            return user32.CallNextHookEx(self._hook_id, n_code, w_param, l_param)

        self._hook_proc = hook_cb_type(low_level_mouse_proc)
        self._hook_id = user32.SetWindowsHookExW(WH_MOUSE_LL, self._hook_proc, None, 0)
        self._ready.set()

        if not self._hook_id:
            return

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        user32.UnhookWindowsHookEx(self._hook_id)
        self._hook_id = None
