"""Detección nativa de teclados y ratones HID/RawInput en Windows (incluyendo Terport)."""

from __future__ import annotations

import ctypes
import re
import sys
from ctypes import wintypes
from dataclasses import dataclass

RIM_TYPEMOUSE = 0
RIM_TYPEKEYBOARD = 1
RIM_TYPEHID = 2

RIDI_DEVICENAME = 0x20000007
RIDI_DEVICEINFO = 0x2000000B

VID_PID_RE = re.compile(r"VID_([0-9A-Fa-f]{4})&PID_([0-9A-Fa-f]{4})")

# Perfiles conocidos: (VID, PID) -> (tipo_primario, nombre_amigable, marca, conexión)
KNOWN_DEVICE_PROFILES: dict[tuple[str, str], tuple[str, str, str, str]] = {
    # Ratones E-YOOSO / Compx (eyspc.cn) y receptores 2.4G
    ("3554", "F54F"): ("mouse", "E-YOOSO / Compx 2.4G Wireless Mouse", "E-YOOSO / Compx", "2.4G Wireless"),
    ("3554", "F50D"): ("mouse", "E-YOOSO / Compx 2.4G Gaming Mouse", "E-YOOSO / Compx", "2.4G Wireless"),
    ("3554", "F58F"): ("mouse", "E-YOOSO / Compx 2.4G Gaming Mouse", "E-YOOSO / Compx", "2.4G Wireless"),
    ("3554", "F52F"): ("mouse", "E-YOOSO / Compx Gaming Mouse", "E-YOOSO / Compx", "USB"),
    ("3554", "FA09"): ("mouse", "E-YOOSO / Compx 2.4G Wireless Mouse", "E-YOOSO / Compx", "2.4G Wireless"),
    ("25A7", "FA61"): ("mouse", "E-YOOSO 2.4G Wireless Mouse", "E-YOOSO", "2.4G Wireless"),
    ("25A7", "FA70"): ("mouse", "E-YOOSO 2.4G Wireless Mouse", "E-YOOSO", "2.4G Wireless"),
    ("093A", "2533"): ("mouse", "E-YOOSO Gaming Mouse (PixArt)", "E-YOOSO", "USB"),
    ("093A", "2521"): ("mouse", "E-YOOSO Optical Mouse (PixArt)", "E-YOOSO", "USB"),
    ("258A", "1007"): ("mouse", "Mouse Gaming (SinoWealth)", "SinoWealth", "USB"),
    # Teclados SinoWealth / BY Tech / E-YOOSO / Terport
    ("258A", "0049"): ("keyboard", "Teclado Mecánico Gaming (BY Tech / SinoWealth)", "BY Tech / SinoWealth", "USB"),
    ("258A", "002A"): ("keyboard", "Teclado Mecánico Gaming (SinoWealth)", "SinoWealth", "USB"),
    ("258A", "003C"): ("keyboard", "Teclado Mecánico Gaming (SinoWealth)", "SinoWealth", "USB"),
    ("258A", "0090"): ("keyboard", "Teclado Mecánico Gaming (SinoWealth)", "SinoWealth", "USB"),
    ("258A", "010C"): ("keyboard", "Teclado Mecánico Gaming (SinoWealth)", "SinoWealth", "USB"),
    ("3151", "5030"): ("keyboard", "Teclado Mecánico 60%/68% (Chipset 3151)", "Terport / E-YOOSO", "USB"),
}

KNOWN_VENDORS: dict[str, str] = {
    "3554": "Compx / E-YOOSO",
    "258A": "SinoWealth / BY Tech",
    "3151": "Chipset 3151",
    "093A": "PixArt / E-YOOSO",
    "25A7": "E-YOOSO 2.4G",
    "046D": "Logitech",
    "1532": "Razer",
    "1B1C": "Corsair",
    "0951": "HyperX",
}

TERPORT_KEYWORDS = ("terport", "z11", "s800")


@dataclass(frozen=True)
class InputDeviceInfo:
    device_type: str  # "keyboard" | "mouse"
    name: str
    manufacturer: str
    vid: str
    pid: str
    count: int  # número de teclas o botones reportados por HID
    has_hwheel: bool = False
    is_terport: bool = False
    raw_path: str = ""
    brand: str = ""
    connection: str = "USB"

    @property
    def vid_pid(self) -> str:
        if self.vid and self.pid:
            return f"{self.vid}:{self.pid}"
        return "N/D"


class _RAWINPUTDEVICELIST(ctypes.Structure):
    _fields_ = [
        ("hDevice", wintypes.HANDLE),
        ("dwType", wintypes.DWORD),
    ]


class _RID_DEVICE_INFO_MOUSE(ctypes.Structure):
    _fields_ = [
        ("dwId", wintypes.DWORD),
        ("dwNumberOfButtons", wintypes.DWORD),
        ("dwSampleRate", wintypes.DWORD),
        ("fHasHorizontalWheel", wintypes.BOOL),
    ]


class _RID_DEVICE_INFO_KEYBOARD(ctypes.Structure):
    _fields_ = [
        ("dwType", wintypes.DWORD),
        ("dwSubType", wintypes.DWORD),
        ("dwKeyboardMode", wintypes.DWORD),
        ("dwNumberOfFunctionKeys", wintypes.DWORD),
        ("dwNumberOfIndicators", wintypes.DWORD),
        ("dwNumberOfKeysTotal", wintypes.DWORD),
    ]


class _RID_DEVICE_INFO_HID(ctypes.Structure):
    _fields_ = [
        ("dwVendorId", wintypes.DWORD),
        ("dwProductId", wintypes.DWORD),
        ("dwVersionNumber", wintypes.DWORD),
        ("usUsagePage", wintypes.USHORT),
        ("usUsage", wintypes.USHORT),
    ]


class _RID_DEVICE_INFO_UNION(ctypes.Union):
    _fields_ = [
        ("mouse", _RID_DEVICE_INFO_MOUSE),
        ("keyboard", _RID_DEVICE_INFO_KEYBOARD),
        ("hid", _RID_DEVICE_INFO_HID),
    ]


class _RID_DEVICE_INFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("dwType", wintypes.DWORD),
        ("u", _RID_DEVICE_INFO_UNION),
    ]


def _read_hid_strings(device_path: str) -> tuple[str, str]:
    """Lee ProductString y ManufacturerString sin requerir privilegios de administrador."""
    if not device_path or device_path.startswith(r"\\?\Microsoft"):
        return "", ""

    kernel32 = ctypes.windll.kernel32
    hid = ctypes.windll.hid
    invalid_handle = wintypes.HANDLE(-1).value

    handle = kernel32.CreateFileW(device_path, 0, 3, None, 3, 0, None)
    if not handle or handle == invalid_handle:
        return "", ""

    try:
        prod_buf = ctypes.create_unicode_buffer(128)
        mfg_buf = ctypes.create_unicode_buffer(128)
        prod = prod_buf.value.strip() if hid.HidD_GetProductString(handle, prod_buf, ctypes.sizeof(prod_buf)) else ""
        mfg = mfg_buf.value.strip() if hid.HidD_GetManufacturerString(handle, mfg_buf, ctypes.sizeof(mfg_buf)) else ""
        return prod, mfg
    finally:
        kernel32.CloseHandle(handle)


def _friendly_name(raw_prod: str, raw_mfg: str, vid: str, pid: str, dev_type: str) -> tuple[str, bool]:
    combined = f"{raw_mfg} {raw_prod}".strip()
    lower = combined.lower()
    is_terport = any(k in lower for k in TERPORT_KEYWORDS)

    if "z11" in lower and "terport" not in lower and dev_type == "keyboard":
        return f"Terport Z11 Teclado Mecánico ({raw_prod})", True
    if "s800" in lower and "terport" not in lower and dev_type == "mouse":
        return f"TERPORT S800 Pro ({raw_prod})", True
    if is_terport and raw_prod:
        return raw_prod, True

    profile = KNOWN_DEVICE_PROFILES.get((vid.upper(), pid.upper()))
    if profile and profile[0] == dev_type:
        return profile[1], is_terport

    if raw_prod:
        return raw_prod, is_terport

    if profile:
        return profile[1], False

    fallback = "Teclado HID" if dev_type == "keyboard" else "Mouse HID"
    if vid and pid:
        return f"{fallback} ({vid}:{pid})", False
    return fallback, False


def _infer_brand_and_connection(raw_prod: str, raw_mfg: str, vid: str, pid: str) -> tuple[str, str]:
    profile = KNOWN_DEVICE_PROFILES.get((vid.upper(), pid.upper()))
    if profile:
        return profile[2], profile[3]

    brand = raw_mfg.strip() or KNOWN_VENDORS.get(vid.upper(), "")
    lower = f"{raw_mfg} {raw_prod}".lower()
    if "2.4g" in lower or "wireless" in lower or "receiver" in lower:
        conn = "2.4G Wireless"
    elif "bluetooth" in lower or "bt" in lower:
        conn = "Bluetooth"
    else:
        conn = "USB"
    return brand or "HID Estándar", conn


def _resolve_primary_type(candidates: list[InputDeviceInfo]) -> str:
    """Resuelve el tipo físico real cuando un mismo VID:PID expone teclado y mouse virtuales."""
    if len(candidates) == 1:
        return candidates[0].device_type

    sample = candidates[0]
    profile = KNOWN_DEVICE_PROFILES.get((sample.vid.upper(), sample.pid.upper()))
    if profile:
        return profile[0]

    for c in candidates:
        lower = f"{c.manufacturer} {c.name}".lower()
        if "keyboard" in lower or "teclado" in lower:
            return "keyboard"
        if "mouse" in lower or ("2.4g wireless receiver" in lower and c.vid.upper() == "3554"):
            return "mouse"

    # Preferir el de mayor capacidad o mouse si tiene varios botones
    best = max(candidates, key=lambda d: d.count)
    return best.device_type


def deduplicate_physical_devices(raw_devices: list[InputDeviceInfo]) -> list[InputDeviceInfo]:
    """Agrupa interfaces HID compuestas por VID:PID físico para evitar falsos duplicados."""
    grouped: dict[tuple[str, str], list[InputDeviceInfo]] = {}
    for dev in raw_devices:
        key = (dev.vid.upper(), dev.pid.upper()) if (dev.vid and dev.pid) else ("RAW", dev.raw_path or dev.name)
        grouped.setdefault(key, []).append(dev)

    resolved: list[InputDeviceInfo] = []
    for entries in grouped.values():
        primary_type = _resolve_primary_type(entries)
        matching = [e for e in entries if e.device_type == primary_type]
        if not matching:
            matching = entries
        best = max(matching, key=lambda d: d.count)
        resolved.append(best)

    resolved.sort(key=lambda d: (0 if d.device_type == "keyboard" else 1, not d.is_terport, d.name.lower()))
    return resolved


def list_input_devices() -> list[InputDeviceInfo]:
    """Lista teclados y ratones conectados mediante Windows Raw Input + HID."""
    if sys.platform != "win32":
        return []

    user32 = ctypes.windll.user32
    count = wintypes.UINT(0)
    if user32.GetRawInputDeviceList(None, ctypes.byref(count), ctypes.sizeof(_RAWINPUTDEVICELIST)) != 0:
        return []
    if count.value == 0:
        return []

    raw_list = (_RAWINPUTDEVICELIST * count.value)()
    if user32.GetRawInputDeviceList(raw_list, ctypes.byref(count), ctypes.sizeof(_RAWINPUTDEVICELIST)) == -1:
        return []

    dedup: dict[tuple[str, str, str], InputDeviceInfo] = {}

    for entry in raw_list:
        if entry.dwType not in (RIM_TYPEMOUSE, RIM_TYPEKEYBOARD):
            continue
        dev_type = "mouse" if entry.dwType == RIM_TYPEMOUSE else "keyboard"

        name_len = wintypes.UINT(0)
        user32.GetRawInputDeviceInfoW(entry.hDevice, RIDI_DEVICENAME, None, ctypes.byref(name_len))
        if name_len.value == 0:
            continue
        name_buf = ctypes.create_unicode_buffer(name_len.value)
        user32.GetRawInputDeviceInfoW(entry.hDevice, RIDI_DEVICENAME, name_buf, ctypes.byref(name_len))
        path = name_buf.value

        if path.startswith(r"\\?\Microsoft") or "RDP_" in path or "SYNTHETIC" in path.upper():
            continue

        info = _RID_DEVICE_INFO()
        info.cbSize = ctypes.sizeof(_RID_DEVICE_INFO)
        info_size = wintypes.UINT(ctypes.sizeof(_RID_DEVICE_INFO))
        btn_or_key_count = 0
        has_hwheel = False
        if user32.GetRawInputDeviceInfoW(entry.hDevice, RIDI_DEVICEINFO, ctypes.byref(info), ctypes.byref(info_size)) > 0:
            if dev_type == "mouse":
                btn_or_key_count = int(info.u.mouse.dwNumberOfButtons)
                has_hwheel = bool(info.u.mouse.fHasHorizontalWheel)
            else:
                btn_or_key_count = int(info.u.keyboard.dwNumberOfKeysTotal)

        match = VID_PID_RE.search(path)
        vid = match.group(1).upper() if match else ""
        pid = match.group(2).upper() if match else ""

        prod, mfg = _read_hid_strings(path)
        friendly, is_terport = _friendly_name(prod, mfg, vid, pid, dev_type)
        brand, connection = _infer_brand_and_connection(prod, mfg, vid, pid)

        dedup_key = (dev_type, vid or friendly, pid or path)
        existing = dedup.get(dedup_key)
        if existing is None or btn_or_key_count > existing.count:
            dedup[dedup_key] = InputDeviceInfo(
                device_type=dev_type,
                name=friendly,
                manufacturer=mfg,
                vid=vid,
                pid=pid,
                count=btn_or_key_count,
                has_hwheel=has_hwheel,
                is_terport=is_terport,
                raw_path=path,
                brand=brand,
                connection=connection,
            )

    return deduplicate_physical_devices(list(dedup.values()))


def format_device_summary(devices: list[InputDeviceInfo]) -> str:
    """Genera un resumen corto de teclado y mouse detectados para la barra de estado."""
    kbs = [d.name for d in devices if d.device_type == "keyboard"]
    mice = [d.name for d in devices if d.device_type == "mouse"]
    kb_txt = kbs[0] if kbs else "No detectado"
    mouse_txt = mice[0] if mice else "No detectado"
    if len(kbs) > 1:
        kb_txt += f" (+{len(kbs) - 1})"
    if len(mice) > 1:
        mouse_txt += f" (+{len(mice) - 1})"
    return f"Teclado: {kb_txt}  |  Mouse: {mouse_txt}"
