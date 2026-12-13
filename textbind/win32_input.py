"""Hook nativo WH_KEYBOARD_LL e inyección fiable vía Win32 SendInput (Unicode y Ctrl+V)."""

from __future__ import annotations

import ctypes
import sys
import threading
import time
from ctypes import wintypes
from typing import Callable

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012

LLKHF_EXTENDED = 0x01
LLKHF_INJECTED = 0x10

INPUT_KEYBOARD = 1
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004

VK_BACK = 0x08
VK_TAB = 0x09
VK_RETURN = 0x0D
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_PAUSE = 0x13
VK_CAPITAL = 0x14
VK_ESCAPE = 0x1B
VK_SPACE = 0x20
VK_PRIOR = 0x21
VK_NEXT = 0x22
VK_END = 0x23
VK_HOME = 0x24
VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28
VK_SNAPSHOT = 0x2C
VK_INSERT = 0x2D
VK_DELETE = 0x2E
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_APPS = 0x5D
VK_NUMPAD0 = 0x60
VK_MULTIPLY = 0x6A
VK_ADD = 0x6B
VK_SUBTRACT = 0x6D
VK_DECIMAL = 0x6E
VK_DIVIDE = 0x6F
VK_F1 = 0x70
VK_F24 = 0x87
VK_NUMLOCK = 0x90
VK_SCROLL = 0x91
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_OEM_1 = 0xBA
VK_OEM_PLUS = 0xBB
VK_OEM_COMMA = 0xBC
VK_OEM_MINUS = 0xBD
VK_OEM_PERIOD = 0xBE
VK_OEM_2 = 0xBF
VK_OEM_3 = 0xC0
VK_OEM_4 = 0xDB
VK_OEM_5 = 0xDC
VK_OEM_6 = 0xDD
VK_OEM_7 = 0xDE
VK_OEM_102 = 0xE2
VK_V = 0x56

MODIFIER_VKS: set[int] = {
    VK_SHIFT,
    VK_CONTROL,
    VK_MENU,
    VK_LSHIFT,
    VK_RSHIFT,
    VK_LCONTROL,
    VK_RCONTROL,
    VK_LMENU,
    VK_RMENU,
    VK_LWIN,
    VK_RWIN,
}

VK_TO_NAME: dict[int, str] = {
    VK_BACK: "backspace",
    VK_TAB: "tab",
    VK_RETURN: "enter",
    VK_PAUSE: "pause",
    VK_CAPITAL: "caps lock",
    VK_ESCAPE: "esc",
    VK_SPACE: "space",
    VK_PRIOR: "page up",
    VK_NEXT: "page down",
    VK_END: "end",
    VK_HOME: "home",
    VK_LEFT: "left",
    VK_UP: "up",
    VK_RIGHT: "right",
    VK_DOWN: "down",
    VK_SNAPSHOT: "print screen",
    VK_INSERT: "insert",
    VK_DELETE: "delete",
    VK_APPS: "menu",
    VK_NUMLOCK: "num lock",
    VK_SCROLL: "scroll lock",
    VK_MULTIPLY: "*",
    VK_ADD: "plus",
    VK_SUBTRACT: "minus",
    VK_DECIMAL: ".",
    VK_DIVIDE: "/",
}

OEM_FALLBACK_NAMES: dict[int, str] = {
    VK_OEM_PLUS: "plus",
    VK_OEM_COMMA: ",",
    VK_OEM_MINUS: "minus",
    VK_OEM_PERIOD: ".",
    VK_OEM_3: "ñ",
    VK_OEM_102: "<",
}

LANGID_LABELS: dict[int, str] = {
    0x080A: "Español (LatAm)",
    0x0C0A: "Español (España)",
    0x040A: "Español (Tradicional)",
    0x0409: "English (US)",
    0x0809: "English (UK)",
    0x0416: "Português (BR)",
    0x040C: "Français",
    0x0407: "Deutsch",
}

STANDALONE_MODIFIER_NAMES: dict[int, str] = {
    VK_RMENU: "alt gr",
    VK_LMENU: "left alt",
    VK_RCONTROL: "right ctrl",
    VK_LCONTROL: "left ctrl",
    VK_RSHIFT: "right shift",
    VK_LSHIFT: "left shift",
    VK_LWIN: "left windows",
    VK_RWIN: "right windows",
}

for _i in range(24):
    VK_TO_NAME[VK_F1 + _i] = f"f{_i + 1}"
for _i in range(10):
    VK_TO_NAME[0x30 + _i] = str(_i)
    VK_TO_NAME[VK_NUMPAD0 + _i] = f"numpad {_i}"
for _i in range(26):
    VK_TO_NAME[0x41 + _i] = chr(ord("a") + _i)

NAME_TO_ALIAS: dict[str, str] = {
    "escape": "esc",
    "return": "enter",
    "del": "delete",
    "supr": "delete",
    "espacio": "space",
    "retroceso": "backspace",
    "mas": "plus",
    "+": "plus",
    "menos": "minus",
    "-": "minus",
    "control": "ctrl",
    "ctrl derecha": "right ctrl",
    "ctrl izquierda": "left ctrl",
    "mayusculas": "shift",
    "mayus": "shift",
    "bloq mayus": "caps lock",
}

if ctypes.sizeof(ctypes.c_void_p) == 8:
    ULONG_PTR = ctypes.c_uint64
else:
    ULONG_PTR = ctypes.c_uint32


class _KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [
        ("mi", _MOUSEINPUT),
        ("ki", _KEYBDINPUT),
        ("hi", _HARDWAREINPUT),
    ]


class _INPUT(ctypes.Structure):
    _fields_ = [
        ("type", wintypes.DWORD),
        ("u", _INPUT_UNION),
    ]


def canonicalize_key_name(name: str) -> str:
    """Normaliza nombres de teclas (incluyendo alias en español) a formato canónico."""
    cleaned = name.strip().lower()
    return NAME_TO_ALIAS.get(cleaned, cleaned)


def get_foreground_hkl() -> int:
    """Obtiene el Keyboard Layout Handle (HKL) de la ventana activa en primer plano."""
    if sys.platform != "win32":
        return 0
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetKeyboardLayout.argtypes = [wintypes.DWORD]
    user32.GetKeyboardLayout.restype = wintypes.HKL

    hwnd = user32.GetForegroundWindow()
    tid = user32.GetWindowThreadProcessId(hwnd, None) if hwnd else 0
    hkl = user32.GetKeyboardLayout(tid)
    if not hkl:
        hkl = user32.GetKeyboardLayout(0)
    return int(hkl or 0)


def get_active_keyboard_layout() -> tuple[int, str]:
    """Devuelve (LANGID, nombre legible) del idioma/distribución de teclado activo."""
    hkl = get_foreground_hkl()
    lang_id = hkl & 0xFFFF
    if lang_id == 0:
        return 0, "Estándar"
    label = LANGID_LABELS.get(lang_id, f"Idioma 0x{lang_id:04X}")
    return lang_id, label


def vk_to_key_name(vk_code: int, hkl: int | None = None) -> str:
    """Convierte un Virtual-Key de Windows usando el layout activo (HKL) en tiempo real."""
    if vk_code in VK_TO_NAME:
        return VK_TO_NAME[vk_code]
    if sys.platform == "win32":
        user32 = ctypes.windll.user32
        user32.MapVirtualKeyExW.argtypes = [wintypes.UINT, wintypes.UINT, wintypes.HKL]
        user32.MapVirtualKeyExW.restype = wintypes.UINT
        active_hkl = get_foreground_hkl() if hkl is None else hkl
        if active_hkl:
            mapped = user32.MapVirtualKeyExW(vk_code, 2, wintypes.HKL(active_hkl))
        else:
            mapped = user32.MapVirtualKeyW(vk_code, 2)
        ch = mapped & 0xFFFF  # Ignora bit de tecla muerta (0x80000000) y conserva carácter base
        if ch >= 32:
            c = chr(ch).lower()
            return NAME_TO_ALIAS.get(c, c)
    if vk_code in OEM_FALLBACK_NAMES:
        return OEM_FALLBACK_NAMES[vk_code]
    return f"vk_{vk_code:02x}"


def _current_modifiers() -> list[str]:
    if sys.platform != "win32":
        return []
    user32 = ctypes.windll.user32
    mods: list[str] = []
    if user32.GetAsyncKeyState(VK_CONTROL) & 0x8000:
        mods.append("ctrl")
    if user32.GetAsyncKeyState(VK_MENU) & 0x8000:
        mods.append("alt")
    if user32.GetAsyncKeyState(VK_SHIFT) & 0x8000:
        mods.append("shift")
    if (user32.GetAsyncKeyState(VK_LWIN) & 0x8000) or (user32.GetAsyncKeyState(VK_RWIN) & 0x8000):
        mods.append("windows")
    return mods


def _send_inputs(inputs: list[_INPUT]) -> None:
    if sys.platform != "win32" or not inputs:
        return
    user32 = ctypes.windll.user32
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_INPUT), ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    arr = (_INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(_INPUT))


def _vk_input(vk: int, key_up: bool = False, extended: bool = False) -> _INPUT:
    flags = (KEYEVENTF_KEYUP if key_up else 0) | (KEYEVENTF_EXTENDEDKEY if extended else 0)
    return _INPUT(
        type=INPUT_KEYBOARD,
        u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=0)),
    )


def _unicode_input(char_code: int, key_up: bool = False) -> _INPUT:
    flags = KEYEVENTF_UNICODE | (KEYEVENTF_KEYUP if key_up else 0)
    return _INPUT(
        type=INPUT_KEYBOARD,
        u=_INPUT_UNION(ki=_KEYBDINPUT(wVk=0, wScan=char_code, dwFlags=flags, time=0, dwExtraInfo=0)),
    )


def release_held_modifiers() -> None:
    """Libera modificadores físicamente presionados para no corromper Ctrl+V ni Unicode."""
    if sys.platform != "win32":
        return
    user32 = ctypes.windll.user32
    release: list[_INPUT] = []
    for vk, ext in (
        (VK_LCONTROL, False),
        (VK_RCONTROL, True),
        (VK_LMENU, False),
        (VK_RMENU, True),
        (VK_LSHIFT, False),
        (VK_RSHIFT, False),
        (VK_LWIN, True),
        (VK_RWIN, True),
    ):
        if user32.GetAsyncKeyState(vk) & 0x8000:
            release.append(_vk_input(vk, key_up=True, extended=ext))
    if release:
        _send_inputs(release)
        time.sleep(0.015)


def send_ctrl_v() -> None:
    """Envía Ctrl+V nativo vía Win32 SendInput."""
    release_held_modifiers()
    _send_inputs(
        [
            _vk_input(VK_CONTROL, key_up=False),
            _vk_input(VK_V, key_up=False),
            _vk_input(VK_V, key_up=True),
            _vk_input(VK_CONTROL, key_up=True),
        ]
    )


def send_enter() -> None:
    """Envía Enter nativo vía Win32 SendInput."""
    _send_inputs([_vk_input(VK_RETURN, key_up=False), _vk_input(VK_RETURN, key_up=True)])


def send_unicode_text(text: str, interval_s: float = 0.008) -> None:
    """Escribe texto carácter por carácter usando SendInput KEYEVENTF_UNICODE."""
    release_held_modifiers()
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    for ch in normalized:
        if ch == "\n":
            send_enter()
        else:
            code = ord(ch)
            if code <= 0xFFFF:
                _send_inputs([_unicode_input(code, False), _unicode_input(code, True)])
            else:
                # Par sustituto UTF-16 para emojis/caracteres fuera de BMP
                utf16 = ch.encode("utf-16-le")
                units = [int.from_bytes(utf16[i : i + 2], "little") for i in range(0, len(utf16), 2)]
                downs = [_unicode_input(u, False) for u in units]
                ups = [_unicode_input(u, True) for u in units]
                _send_inputs(downs + ups)
        if interval_s > 0:
            time.sleep(interval_s)


class KeyboardHookManager:
    """Administra un hook WH_KEYBOARD_LL nativo en un hilo dedicado."""

    def __init__(
        self,
        on_key_combo: Callable[[str], None],
        should_suppress: Callable[[str], bool] | None = None,
    ) -> None:
        self._on_key_combo = on_key_combo
        self._should_suppress = should_suppress
        self._thread: threading.Thread | None = None
        self._thread_id: int | None = None
        self._hook_id: int | None = None
        self._ready = threading.Event()
        self._hook_proc = None
        self._pressed_vks: set[int] = set()
        self._suppressed_vks: set[int] = set()
        self._pending_modifier_vk: int | None = None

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
        self._pressed_vks.clear()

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

        def low_level_kb_proc(n_code: int, w_param: int, l_param: int) -> int:
            if n_code >= 0 and l_param:
                info = ctypes.cast(l_param, ctypes.POINTER(_KBDLLHOOKSTRUCT)).contents
                if not (info.flags & LLKHF_INJECTED):
                    vk = int(info.vkCode)
                    msg = int(w_param)
                    if msg in (WM_KEYUP, WM_SYSKEYUP):
                        self._pressed_vks.discard(vk)
                        if vk in self._suppressed_vks:
                            self._suppressed_vks.discard(vk)
                            return 1
                        if vk == self._pending_modifier_vk:
                            self._pending_modifier_vk = None
                            mod_name = STANDALONE_MODIFIER_NAMES.get(vk)
                            if mod_name:
                                threading.Thread(
                                    target=self._on_key_combo,
                                    args=(mod_name,),
                                    daemon=True,
                                ).start()
                    elif msg in (WM_KEYDOWN, WM_SYSKEYDOWN):
                        if vk in MODIFIER_VKS:
                            # AltGr envía VK_LCONTROL seguido de VK_RMENU; priorizar VK_RMENU
                            if vk == VK_RMENU or self._pending_modifier_vk is None:
                                self._pending_modifier_vk = vk
                        else:
                            self._pending_modifier_vk = None
                            mods = _current_modifiers()
                            key_name = vk_to_key_name(vk, hkl=get_foreground_hkl())
                            combo = "+".join([*mods, key_name]) if mods else key_name
                            suppress = bool(self._should_suppress and self._should_suppress(combo))
                            if vk not in self._pressed_vks:
                                self._pressed_vks.add(vk)
                                threading.Thread(
                                    target=self._on_key_combo,
                                    args=(combo,),
                                    daemon=True,
                                ).start()
                            if suppress:
                                self._suppressed_vks.add(vk)
                                return 1
            return user32.CallNextHookEx(self._hook_id, n_code, w_param, l_param)

        self._hook_proc = hook_cb_type(low_level_kb_proc)
        self._hook_id = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._hook_proc, None, 0)
        self._ready.set()

        if not self._hook_id:
            return

        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        user32.UnhookWindowsHookEx(self._hook_id)
        self._hook_id = None
