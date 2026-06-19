import json
from copy import deepcopy
from pathlib import Path


DEFAULT_CONFIG = {
    "camera": {"index": 0, "width": 1280, "height": 720, "flip": True},
    "detector": {"max_hands": 1, "detection_confidence": 0.8, "tracking_confidence": 0.5},
    "control_region": {"x1": 100, "y1": 100, "x2": 1000, "y2": 500},
    "mouse": {
        "smooth": 6,
        "click_distance": 43,
        "click_release_distance": 58,
        "stable_frames": 3,
        "click_confirm_frames": 5,
        "double_click_confirm_frames": 5,
        "right_click_confirm_frames": 6,
        "drag_confirm_frames": 4,
        "move_deadzone": 3,
        "drag_smooth": 2.2,
        "drag_deadzone": 0.5,
        "edge_margin": 0.08,
        "system_double_click_gap": 0.06,
    },
    "presentation": {"start_confirm_frames": 12, "exit_ignore_seconds": 1.0},
    "media": {"play_confirm_frames": 6},
    "cooldowns": {
        "left_click": 0.8,
        "right_click": 0.9,
        "presentation_key": 0.75,
        "presentation_slide": 1.0,
        "media_track": 2.0,
        "media_play": 0.25,
        "media_pause": 0.25,
        "volume": 0.10,
    },
    "apps": {
        "presentation_processes": ["powerpnt.exe", "wpp.exe"],
        "music_processes": ["cloudmusic.exe", "qqmusic.exe", "spotify.exe", "music.ui.exe", "wmplayer.exe"],
        "music_title_keywords": ["音乐", "music", "网易云", "qq音乐", "spotify", "media player"],
    },
    "ui": {"show_panel": True, "show_region": True, "show_landmarks": True},
    "metrics": {"enabled": True, "output_file": "gesture_metrics.csv"},
    "calibration": {"enabled": True, "file": "calibration.json"},
    "logging": {"verbose": False},
}


def _deep_update(base, override):
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _deep_update(base[key], value)
        else:
            base[key] = value
    return base


def load_config(path="config.json"):#加载配置文件
    config_path = Path(path)
    config = deepcopy(DEFAULT_CONFIG)
    if config_path.exists():
        with config_path.open("r", encoding="utf-8") as file:
            _deep_update(config, json.load(file))
    return config


def load_calibration(config):#读取校准文件
    cal = config.get("calibration", {})
    if not cal.get("enabled", True):
        return {}
    path = Path(cal.get("file", "calibration.json"))
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_calibration(data, config):
    cal = config.get("calibration", {})
    path = Path(cal.get("file", "calibration.json"))
    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
