"""Pruebas unitarias para TextBind Keyboard."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from textbind.autostart import build_startup_command
from textbind.config import AppConfig, MacroItem, load_config, save_config
from textbind.hotkey_engine import HotkeyEngine, normalize_hotkey
from textbind.tray import create_brand_icon_image, save_brand_ico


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
                    hotkey="ctrl+alt+f",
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
            self.assertEqual(reloaded.macros[1].mode, "type")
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


class TestHotkeyEngine(unittest.TestCase):
    def test_normalize_hotkey(self) -> None:
        self.assertEqual(normalize_hotkey(" Ctrl + Alt + 1 "), "ctrl+alt+1")
        self.assertEqual(normalize_hotkey("F8"), "f8")

    def test_reload_detects_duplicates_and_respects_pause(self) -> None:
        cfg = AppConfig(
            paused=False,
            macros=[
                MacroItem(id="1", name="Uno", hotkey="f8", text="A", enabled=True),
                MacroItem(id="2", name="Dos", hotkey="F8", text="B", enabled=True),
                MacroItem(id="3", name="Tres", hotkey="f9", text="C", enabled=False),
            ],
        )
        engine = HotkeyEngine(cfg)
        with patch("textbind.hotkey_engine.keyboard.add_hotkey", return_value="h1") as mock_add, patch(
            "textbind.hotkey_engine.keyboard.remove_hotkey"
        ):
            warnings = engine.reload(cfg)
            self.assertEqual(mock_add.call_count, 1)
            self.assertEqual(len(warnings), 1)
            self.assertIn("duplicado", warnings[0].lower())

            cfg.paused = True
            warnings_paused = engine.reload(cfg)
            self.assertEqual(warnings_paused, [])
            self.assertEqual(mock_add.call_count, 1)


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


if __name__ == "__main__":
    unittest.main()
