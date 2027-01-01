from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from airink.config import (
    ConfigError,
    GestureConfig,
    ProfileConfig,
    default_config_path,
    load_config,
    match_profile,
    reset_to_defaults,
    save_config,
)
from airink.system.hotkeys import parse_hotkey


def test_load_default_config():
    cfg = load_config(default_config_path())
    assert cfg.mode == "mouse"
    assert cfg.tracking.source == "camera"
    assert cfg.gestures.pinch_enter == pytest.approx(0.30)
    assert "mspaint" in cfg.profiles
    cfg.validate()


def test_save_config_roundtrip(tmp_path: Path):
    cfg = load_config(default_config_path())
    cfg.mode = "draw"
    cfg.gestures.pinch_enter = 0.27
    cfg.ui.hud = False
    path = tmp_path / "config.yaml"
    save_config(cfg, path)
    again = load_config(path)
    assert again.mode == "draw"
    assert again.gestures.pinch_enter == pytest.approx(0.27)
    assert again.ui.hud is False
    assert again.tracking.source == cfg.tracking.source


def test_invalid_gesture_thresholds():
    with pytest.raises(ConfigError):
        GestureConfig(pinch_enter=0.5, pinch_exit=0.4)
    with pytest.raises(ConfigError):
        GestureConfig(confirm_frames=0)
    with pytest.raises(ConfigError):
        GestureConfig(pressure_min=0.9, pressure_max=0.5)


def test_profile_matching_priority_and_title():
    cfg = load_config(default_config_path())
    cfg.profiles["acme"] = ProfileConfig(["acme-tool.exe"], "mouse", "system", "Slide Show")
    found = match_profile(cfg, "mspaint.exe")
    assert found is not None and found[0] == "mspaint" and found[1].mode == "draw"
    found2 = match_profile(cfg, "Krita.EXE")
    assert found2 is not None and found2[1].mode == "draw"
    assert match_profile(cfg, "acme-tool.exe", "Lecture") is None
    assert match_profile(cfg, "acme-tool.exe", "Slide Show") is not None
    assert match_profile(cfg, "unknown.exe") is None


def test_reset_to_defaults():
    cfg = reset_to_defaults()
    assert cfg.mode == "mouse"
    assert cfg.gestures.pinch_exit == pytest.approx(0.45)
    assert cfg.security.start_paused is True


def test_parse_hotkey():
    assert parse_hotkey("Ctrl+Alt+P") == (0x0002 | 0x0001, ord("P"))
    assert parse_hotkey("ctrl+shift+f2")[1] == 0x71
    assert parse_hotkey("Win+Space")[0] & 0x0008
    with pytest.raises(ValueError):
        parse_hotkey("Ctrl+Alt+")
    with pytest.raises(ValueError):
        parse_hotkey("Hyper+P")
