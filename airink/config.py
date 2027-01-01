"""配置加载、校验与持久化.

所有可调参数集中在 dataclass 中，运行时配置保存为 YAML。
"""

from __future__ import annotations

import copy
import os
import sys
from dataclasses import asdict, dataclass, field, fields, is_dataclass
from pathlib import Path
from typing import Any

import yaml

APP_NAME = "AirInk"


class ConfigError(ValueError):
    """配置非法或无法读取."""


def project_root() -> Path:
    """返回仓库根目录（airink/ 包的上一级）."""
    return Path(__file__).resolve().parents[1]


def resource_path(*parts: str) -> Path:
    """相对项目根目录定位资源."""
    return project_root().joinpath(*parts)


def user_data_dir() -> Path:
    """用户数据目录：Windows 用 %APPDATA%\\AirInk，其他系统用 ~/.config/AirInk."""
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
        # 兼容旧目录拼写
        path = Path(base) / APP_NAME
        path.mkdir(parents=True, exist_ok=True)
        return path
    path = Path(base) / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def user_config_path() -> Path:
    return user_data_dir() / "config.yaml"


def default_config_path() -> Path:
    return resource_path("configs", "default.yaml")


@dataclass
class CameraConfig:
    index: int = 0
    width: int = 1280
    height: int = 720
    fps: int = 30
    mirror: bool = True
    preview: bool = True


@dataclass
class TrackingConfig:
    model_path: str = "models/hand_landmarker.task"
    max_hands: int = 1
    min_hand_detection_confidence: float = 0.6
    min_hand_presence_confidence: float = 0.6
    min_tracking_confidence: float = 0.6
    source: str = "camera"  # camera / synthetic / replay
    scenario: str = "mouse_demo"
    replay_file: str = ""


@dataclass
class OneEuroConfig:
    min_cutoff: float = 1.0
    beta: float = 0.02
    d_cutoff: float = 1.0


@dataclass
class MappingConfig:
    mode: str = "absolute"
    monitor: str = "primary"
    smoothing: str = "one_euro"  # off / ema / one_euro
    comfort: float = 0.8
    ema_alpha: float = 0.35
    one_euro: OneEuroConfig = field(default_factory=OneEuroConfig)
    calibration: dict[str, Any] | None = None


@dataclass
class GestureConfig:
    pinch_enter: float = 0.30
    pinch_exit: float = 0.45
    pinch_min_index_angle: float = 120.0
    extend_angle: float = 160.0
    extend_tip_ratio: float = 1.12
    click_max_ms: float = 220.0
    click_max_px: float = 6.0
    drag_hold_ms: float = 220.0
    double_click_ms: float = 350.0
    right_click_hold_ms: float = 350.0
    scroll_enter_ms: float = 150.0
    scroll_gain: float = 1200.0
    confirm_frames: int = 2
    cooldown_ms: float = 150.0
    lost_hand_ms: float = 250.0
    palm_pause_ms: float = 150.0
    anchor_wait_ms: float = 80.0
    anchor_max_px: float = 6.0
    pressure_min: float = 0.15
    pressure_max: float = 1.0
    pressure_close: float = 0.05
    pressure_open: float = 0.45
    v_min_spread: float = 0.35
    two_finger_max_spread: float = 0.25
    palm_min_extended: int = 4
    fist_max_extended: int = 1

    def __post_init__(self) -> None:
        if not (0 < self.pinch_enter < self.pinch_exit):
            raise ConfigError("gestures.pinch_enter 必须小于 pinch_exit 且均大于 0")
        if self.confirm_frames < 1:
            raise ConfigError("gestures.confirm_frames 至少为 1")
        if self.click_max_ms <= 0 or self.drag_hold_ms <= 0:
            raise ConfigError("click/drag 时间阈值必须为正数")
        if not (0.0 < self.pressure_min <= self.pressure_max <= 1.0):
            raise ConfigError("pressure_min/max 必须在 (0, 1] 内")


@dataclass
class HotkeyConfig:
    pause: str = "Ctrl+Alt+P"
    mouse: str = "Ctrl+Alt+1"
    draw: str = "Ctrl+Alt+2"
    emergency: str = "Ctrl+Alt+Q"
    undo: str = "Ctrl+Alt+Z"


@dataclass
class SecurityConfig:
    pause_on_own_window: bool = True
    start_paused: bool = True


@dataclass
class UiConfig:
    hud: bool = True
    hud_opacity: float = 0.85
    hud_scale: float = 1.0
    theme: str = "dark"
    show_skeleton: bool = True


@dataclass
class ProfileConfig:
    match_process: list[str] = field(default_factory=list)
    mode: str = "mouse"
    target: str = "system"
    match_title: str = ""


@dataclass
class AppConfig:
    camera: CameraConfig = field(default_factory=CameraConfig)
    tracking: TrackingConfig = field(default_factory=TrackingConfig)
    mapping: MappingConfig = field(default_factory=MappingConfig)
    gestures: GestureConfig = field(default_factory=GestureConfig)
    mode: str = "mouse"
    auto_profile: bool = True
    hotkeys: HotkeyConfig = field(default_factory=HotkeyConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    ui: UiConfig = field(default_factory=UiConfig)
    profiles: dict[str, ProfileConfig] = field(
        default_factory=lambda: {
            "mspaint": ProfileConfig(["mspaint.exe"], "draw"),
            "krita": ProfileConfig(["krita.exe"], "draw"),
            "explorer": ProfileConfig(["explorer.exe"], "mouse"),
        }
    )

    def validate(self) -> None:
        if self.mode not in ("mouse", "draw"):
            raise ConfigError(f"未知模式: {self.mode}")
        if self.tracking.source not in ("camera", "synthetic", "replay"):
            raise ConfigError(f"未知输入源: {self.tracking.source}")
        if self.mapping.smoothing not in ("off", "ema", "one_euro"):
            raise ConfigError(f"未知平滑方式: {self.mapping.smoothing}")
        if not (0.2 <= self.mapping.comfort <= 1.0):
            raise ConfigError("mapping.comfort 必须在 [0.2, 1.0]")
        if self.mapping.mode != "absolute":
            raise ConfigError("当前版本仅支持 absolute 映射")
        if self.tracking.max_hands not in (1, 2):
            raise ConfigError("tracking.max_hands 仅支持 1 或 2")
        for name, prof in self.profiles.items():
            if prof.mode not in ("mouse", "draw"):
                raise ConfigError(f"profile {name} 的模式非法: {prof.mode}")
        if not (0.0 < self.ui.hud_opacity <= 1.0):
            raise ConfigError("ui.hud_opacity 必须在 (0, 1]")
        if not (0.4 <= self.ui.hud_scale <= 3.0):
            raise ConfigError("ui.hud_scale 必须在 [0.4, 3.0]")


def _merge_dict(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge_dict(out[key], value)
        else:
            out[key] = copy.deepcopy(value)
    return out


def _construct(cls: type, data: dict[str, Any]) -> Any:
    """根据 dataclass 字段从字典构造对象，忽略未知字段."""
    if not is_dataclass(cls):
        return data
    kwargs: dict[str, Any] = {}
    for f in fields(cls):
        if f.name not in data:
            continue
        value = data[f.name]
        if is_dataclass(f.type) and isinstance(value, dict):
            kwargs[f.name] = _construct(f.type, value)  # type: ignore[arg-type]
        else:
            kwargs[f.name] = value
    return cls(**kwargs)


def config_from_dict(data: dict[str, Any]) -> AppConfig:
    """从字典构造配置并校验."""
    cfg = _construct(AppConfig, data)
    # 嵌套的手动转换（dataclass 字段类型的字符串化在 from __future__ 下不可靠）
    cfg.camera = _construct(CameraConfig, data.get("camera", {}))
    cfg.tracking = _construct(TrackingConfig, data.get("tracking", {}))
    mapping_raw = copy.deepcopy(data.get("mapping", {}))
    if isinstance(mapping_raw.get("one_euro"), dict):
        mapping_raw["one_euro"] = _construct(OneEuroConfig, mapping_raw["one_euro"])
    cfg.mapping = _construct(MappingConfig, mapping_raw)
    cfg.gestures = _construct(GestureConfig, data.get("gestures", {}))
    cfg.hotkeys = _construct(HotkeyConfig, data.get("hotkeys", {}))
    cfg.security = _construct(SecurityConfig, data.get("security", {}))
    cfg.ui = _construct(UiConfig, data.get("ui", {}))
    profiles: dict[str, ProfileConfig] = {}
    for name, raw in (data.get("profiles") or {}).items():
        profiles[str(name)] = _construct(ProfileConfig, raw or {})
    cfg.profiles = profiles
    cfg.validate()
    return cfg


def config_to_dict(cfg: AppConfig) -> dict[str, Any]:
    return asdict(cfg)


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = yaml.safe_load(fh) or {}
    except FileNotFoundError as exc:
        raise ConfigError(f"找不到配置文件: {path}") from exc
    except yaml.YAMLError as exc:
        raise ConfigError(f"配置文件 YAML 解析失败: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"配置文件顶层必须是映射: {path}")
    return data


def load_config(path: str | Path | None = None) -> AppConfig:
    """加载配置.

    path 为空时：以 configs/default.yaml 为底，叠加用户配置。
    path 指定时：只读取该文件（仍会补全缺失字段的默认值）。
    """
    defaults = _read_yaml(default_config_path())
    if path is None:
        user_path = user_config_path()
        if user_path.exists():
            data = _merge_dict(defaults, _read_yaml(user_path))
        else:
            data = defaults
    else:
        file_path = Path(path)
        if not file_path.is_absolute():
            file_path = resource_path(str(path))
        data = _merge_dict(defaults, _read_yaml(file_path))
    return config_from_dict(data)


def save_config(cfg: AppConfig, path: str | Path | None = None) -> Path:
    """保存配置（原子写入）."""
    target = Path(path) if path is not None else user_config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        yaml.safe_dump(
            config_to_dict(cfg), fh, allow_unicode=True, sort_keys=False, default_flow_style=False
        )
    tmp.replace(target)
    return target


def match_profile(cfg: AppConfig, process_name: str | None, window_title: str = "") -> tuple[str, ProfileConfig] | None:
    """按进程名（优先）与标题匹配 Profile，返回 (名称, Profile)."""
    if not process_name:
        return None
    name_lower = process_name.lower()
    stem = Path(name_lower).stem
    for name, prof in cfg.profiles.items():
        processes = [p.lower() for p in prof.match_process]
        matched = any(
            p == name_lower or Path(p).stem == stem for p in processes
        )
        if not matched:
            continue
        if prof.match_title and prof.match_title.lower() not in window_title.lower():
            continue
        return name, prof
    return None


def reset_to_defaults(cfg: AppConfig | None = None) -> AppConfig:
    """恢复默认配置."""
    return config_from_dict(_read_yaml(default_config_path()))
