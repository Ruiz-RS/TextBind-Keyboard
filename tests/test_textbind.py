"""Pruebas unitarias para TextBind Keyboard."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from textbind.autostart import build_startup_command
from textbind.config import AppConfig, MacroItem, load_config, save_config
from textbind.devices import (
    InputDeviceInfo,
    _friendly_name,
    deduplicate_physical_devices,
    format_device_summary,
)
from textbind.hotkey_engine import HotkeyEngine, normalize_hotkey
from textbind.win32_input import (
    VK_ADD,
    VK_F1,
    VK_OEM_102,
    canonicalize_key_name,
    get_active_keyboard_layout,
    vk_to_key_name,
)
from textbind.mouse_hook import (
    WM_MBUTTONDOWN,
    WM_MOUSEWHEEL,
    WM_XBUTTONDOWN,
    _decode_mouse_event,
    format_trigger_label,
    is_mouse_trigger,
)
from textbind.tray import create_brand_icon_image, save_brand_ico
from textbind.updater import is_newer_version, parse_release_payload, parse_version


class TestConfig(unittest.TestCase):
    def test_default_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = load_config(cfg_path)
            self.assertTrue(cfg_path.exists())
            self.assertTrue(cfg.autostart)
            self.assertEqual(len(cfg.macros), 1)

            cfg.macros.append(
                MacroItem(
                    id="m2",
                    name="Firma",
                    hotkey="mouse:x1",
                    text="Saludos cordiales,\nTextBind",
                    mode="type",
                    press_enter=True,
                    enabled=True,
                )
            )
            cfg.send_delay_ms = 120
            save_config(cfg, cfg_path)

            reloaded = load_config(cfg_path)
            self.assertEqual(reloaded.send_delay_ms, 120)
            self.assertEqual(len(reloaded.macros), 2)
            self.assertEqual(reloaded.macros[1].hotkey, "mouse:x1")
            self.assertTrue(reloaded.macros[1].press_enter)

    def test_invalid_values_are_sanitized(self) -> None:
        cfg = AppConfig.from_dict(
            {
                "send_delay_ms": 99999,
                "macros": [{"name": "Test", "hotkey": " F9 ", "text": "Hola", "mode": "invalid"}],
            }
        )
        self.assertEqual(cfg.send_delay_ms, 2000)
        self.assertEqual(cfg.macros[0].mode, "paste")
        self.assertEqual(cfg.macros[0].hotkey, "f9")


class TestMouseHookAndDevices(unittest.TestCase):
    def test_decode_mouse_events_and_labels(self) -> None:
        self.assertEqual(_decode_mouse_event(WM_MBUTTONDOWN, 0), "mouse:middle")
        self.assertEqual(_decode_mouse_event(WM_XBUTTONDOWN, 1 << 16), "mouse:x1")
        self.assertEqual(_decode_mouse_event(WM_XBUTTONDOWN, 2 << 16), "mouse:x2")
        self.assertEqual(_decode_mouse_event(WM_MOUSEWHEEL, 120 << 16), "mouse:wheel_up")
        self.assertEqual(_decode_mouse_event(WM_MOUSEWHEEL, ((-120) & 0xFFFF) << 16), "mouse:wheel_down")
        self.assertTrue(is_mouse_trigger("ctrl+mouse:x1"))
        self.assertFalse(is_mouse_trigger("ctrl+alt+1"))
        self.assertIn("Lateral 1", format_trigger_label("ctrl+mouse:x1"))

    def test_terport_device_recognition_and_summary(self) -> None:
        kb_name, kb_terport = _friendly_name("Z11 Mechanical Keyboard", "TERPORT", "3151", "5030", "keyboard")
        self.assertTrue(kb_terport)
        self.assertIn("Z11", kb_name)

        ms_name, ms_terport = _friendly_name("S800 Pro Gaming Mouse", "TERPORT", "1234", "5678", "mouse")
        self.assertTrue(ms_terport)
        self.assertIn("S800 Pro", ms_name)

        summary = format_device_summary(
            [
                InputDeviceInfo("keyboard", kb_name, "TERPORT", "3151", "5030", 61, is_terport=True),
                InputDeviceInfo("mouse", ms_name, "TERPORT", "1234", "5678", 7, is_terport=True),
            ]
        )
        self.assertIn("Z11", summary)
        self.assertIn("S800 Pro", summary)

    def test_composite_hid_deduplication_for_eyooso_and_sinowealth(self) -> None:
        raw = [
            InputDeviceInfo("mouse", "Gaming Keyboard", "BY Tech", "258A", "0049", 5),
            InputDeviceInfo("keyboard", "Teclado Mecánico Gaming (BY Tech / SinoWealth)", "BY Tech", "258A", "0049", 264, brand="BY Tech / SinoWealth", connection="USB"),
            InputDeviceInfo("keyboard", "2.4G Wireless Receiver", "Compx", "3554", "F54F", 104),
            InputDeviceInfo("mouse", "E-YOOSO / Compx 2.4G Wireless Mouse", "Compx", "3554", "F54F", 5, brand="E-YOOSO / Compx", connection="2.4G Wireless"),
        ]
        resolved = deduplicate_physical_devices(raw)
        self.assertEqual(len(resolved), 2)
        self.assertEqual(resolved[0].device_type, "keyboard")
        self.assertEqual(resolved[0].vid_pid, "258A:0049")
        self.assertEqual(resolved[1].device_type, "mouse")
        self.assertEqual(resolved[1].vid_pid, "3554:F54F")


class TestHotkeyEngine(unittest.TestCase):
    def test_normalize_hotkey(self) -> None:
        self.assertEqual(normalize_hotkey(" Ctrl + Alt + 1 "), "ctrl+alt+1")
        self.assertEqual(normalize_hotkey("alt+ctrl+1"), "ctrl+alt+1")
        self.assertEqual(normalize_hotkey("F8"), "f8")
        self.assertEqual(normalize_hotkey("alt gr"), "alt gr")
        self.assertEqual(normalize_hotkey("right ctrl"), "right ctrl")
        self.assertEqual(normalize_hotkey("mas"), "plus")
        self.assertEqual(canonicalize_key_name("ctrl derecha"), "right ctrl")
        self.assertEqual(vk_to_key_name(VK_F1 + 7), "f8")
        self.assertEqual(vk_to_key_name(VK_ADD), "plus")
        self.assertEqual(vk_to_key_name(VK_OEM_102), "<")
        lang_id, label = get_active_keyboard_layout()
        self.assertGreater(lang_id, 0)
        self.assertTrue(len(label) > 0)
        self.assertTrue(len(vk_to_key_name(0xC0)) >= 1)

    def test_reload_registers_keyboard_macros(self) -> None:
        cfg = AppConfig(
            paused=False,
            macros=[
                MacroItem(id="1", name="Uno", hotkey="f8", text="A", enabled=True),
                MacroItem(id="2", name="Dos", hotkey="F8", text="B", enabled=True),
                MacroItem(id="3", name="Tres", hotkey="alt gr", text="C", enabled=True),
                MacroItem(id="4", name="Cuatro", hotkey="f9", text="D", enabled=False),
            ],
        )
        engine = HotkeyEngine(cfg)
        with patch.object(engine._kb_hook, "start"):
            warnings = engine.reload(cfg)
            self.assertIn("f8", engine._kb_macros)
            self.assertNotIn("f9", engine._kb_macros)
            self.assertIn("alt gr", engine._kb_macros)
            self.assertEqual(len(warnings), 1)
            self.assertIn("duplicado", warnings[0].lower())

    def test_dispatch_on_kb_events(self) -> None:
        cfg = AppConfig(
            paused=False,
            macros=[
                MacroItem(id="1", name="Uno", hotkey="f8", text="Hola", enabled=True),
                MacroItem(id="2", name="Dos", hotkey="alt gr", text="Mundo", enabled=True),
            ],
        )
        engine = HotkeyEngine(cfg)
        with patch.object(engine._kb_hook, "start"):
            engine.reload(cfg)
        with patch.object(engine, "_dispatch_macro") as mock_dispatch:
            engine._handle_kb_event("F8")
            engine._handle_kb_event("alt gr")
            self.assertEqual(mock_dispatch.call_count, 2)
            self.assertEqual(mock_dispatch.call_args_list[0].args[0].id, "1")
            self.assertEqual(mock_dispatch.call_args_list[1].args[0].id, "2")


class TestAutostartAndTray(unittest.TestCase):
    def test_build_startup_command_frozen_and_source(self) -> None:
        cmd_src = build_startup_command(main_script=Path("C:/TB/main.pyw"), minimized=True)
        self.assertIn("main.pyw", cmd_src)
        self.assertIn("--minimized", cmd_src)

        cmd_exe = build_startup_command(frozen_exe=Path("C:/TB/TextBindKeyboard.exe"), minimized=True)
        self.assertEqual(cmd_exe, '"C:\\TB\\TextBindKeyboard.exe" --minimized')

    def test_tray_icon_and_ico_generation(self) -> None:
        img_active = create_brand_icon_image(paused=False, size=64)
        img_paused = create_brand_icon_image(paused=True, size=64)
        self.assertEqual(img_active.size, (64, 64))
        self.assertEqual(img_paused.size, (64, 64))

        with tempfile.TemporaryDirectory() as tmp:
            ico = save_brand_ico(Path(tmp) / "test.ico")
            self.assertTrue(ico.exists())
            self.assertGreater(ico.stat().st_size, 0)


class TestUpdater(unittest.TestCase):
    def test_version_comparison_and_payload_parsing(self) -> None:
        self.assertEqual(parse_version("v2.4.0"), (2, 4, 0))
        self.assertTrue(is_newer_version("v2.4.0", "2.3.0"))
        self.assertFalse(is_newer_version("v2.4.0", "2.4.0"))

        payload = {
            "tag_name": "v2.5.0",
            "html_url": "https://github.com/Ruiz-RS/TextBind-Keyboard/releases/tag/v2.5.0",
            "body": "Mejoras",
            "assets": [
                {
                    "name": "TextBindKeyboard.exe",
                    "browser_download_url": "https://github.com/Ruiz-RS/TextBind-Keyboard/releases/download/v2.5.0/TextBindKeyboard.exe",
                }
            ],
        }
        rel = parse_release_payload(payload, current_version="2.4.0")
        self.assertIsNotNone(rel)
        assert rel is not None
        self.assertEqual(rel.tag, "v2.5.0")
        self.assertEqual(rel.asset_name, "TextBindKeyboard.exe")
        self.assertIsNone(parse_release_payload(payload, current_version="2.5.0"))


if __name__ == "__main__":
    unittest.main()
