"""离线评测：合成关键点分类鲁棒性、状态机事件、校准误差与算法耗时.

注意：合成数据只验证算法流程与参数，不代表真实用户的手势成功率。
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from airink.config import GestureConfig  # noqa: E402
from airink.core.calibration import (  # noqa: E402
    CalibrationCollector,
    CursorMapper,
    ScreenRect,
    default_map,
    inverse_default_map,
)
from airink.core.smoother import Smoother  # noqa: E402
from airink.core.synthetic import Storyboard, make_landmarks  # noqa: E402
from airink.vision.features import extract_features  # noqa: E402
from airink.vision.gesture_fsm import GestureFSM  # noqa: E402


def pose_noise_accuracy(cfg: GestureConfig, sigmas, trials=100):
    poses = ["point", "pinch", "v_sign", "two_finger", "open_palm", "fist"]
    rows = []
    for sigma in sigmas:
        rng = np.random.default_rng(42)
        ok = 0
        total = 0
        for pose in poses:
            base = make_landmarks(pose)
            for _ in range(trials):
                noisy = base + rng.normal(0, sigma, base.shape)
                noisy[:, 2] = 0
                got = extract_features(noisy, cfg).pose
                ok += int(got == pose)
                total += 1
        rows.append({"sigma": sigma, "accuracy": ok / total, "trials": total})
    return rows


def simulate_scenario(cfg: GestureConfig, scenario: str, mode: str):
    screen = ScreenRect(0, 0, 1920, 1080)
    board = Storyboard(scenario, screen, 0.8)
    mapper = CursorMapper(screen, 0.8)
    smoother = Smoother("one_euro")
    fsm = GestureFSM(cfg, mode, start_paused=False)
    counts: dict[str, int] = {}
    durations = []
    n = int(round(board.duration * 30))
    for i in range(n):
        t = i / 30.0
        sample = board.sample(t)
        t0 = time.perf_counter()
        features = extract_features(sample.landmarks, cfg)
        pos = smoother.filter(mapper.map(features.index_tip), t)
        events, _ = fsm.update(features, tuple(pos), t)
        durations.append((time.perf_counter() - t0) * 1000.0)
        for event in events:
            counts[event.kind] = counts.get(event.kind, 0) + 1
    return {
        "scenario": scenario,
        "mode": mode,
        "duration_s": board.duration,
        "events": {k: v for k, v in counts.items() if k != "move"},
        "moves": counts.get("move", 0),
        "algorithm_ms_median": statistics.median(durations),
    }


def calibration_noise(cfg: GestureConfig, screen: ScreenRect, sigmas, trials=20):
    rows = []
    for sigma in sigmas:
        errors = []
        centers = []
        for trial in range(trials):
            rng = np.random.default_rng(trial)
            collector = CalibrationCollector(screen, hold_s=0.02, radius_px=400)
            t = 0.0
            for _ in range(5):
                target = collector.current_target
                raw = np.asarray(inverse_default_map(target, screen, 0.8)) + rng.normal(0, sigma, 2)
                mapped = default_map(raw, screen, 0.8)
                collector.update(tuple(mapped), tuple(raw), t)
                t += 0.03
                collector.update(tuple(mapped), tuple(raw), t)
                t += 0.03
            result = collector.result()
            errors.append(result.error_px)
            centers.append(result.center_error_px)
        rows.append(
            {
                "sigma": sigma,
                "mean_corner_error_px": float(np.mean(errors)),
                "mean_center_error_px": float(np.mean(centers)),
            }
        )
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "docs" / "evaluation"))
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cfg = GestureConfig()
    screen = ScreenRect(0, 0, 1920, 1080)
    result = {
        "note": "合成关键点离线评测；不代表真人手部成功率，也不代表目标机性能。",
        "pose_noise_robustness": pose_noise_accuracy(cfg, [0.0, 0.001, 0.002, 0.003, 0.004, 0.006]),
        "scenarios": [
            simulate_scenario(cfg, "mouse_demo", "mouse"),
            simulate_scenario(cfg, "draw_demo", "draw"),
        ],
        "calibration_noise": calibration_noise(cfg, screen, [0.0, 0.001, 0.002, 0.003, 0.005]),
    }
    (out / "offline_metrics.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    lines = [
        "# AirInk 离线合成评测结果",
        "",
        "> " + result["note"],
        "",
        "## 1. 合成关键点姿态分类（加入高斯噪声）",
        "",
        "| 噪声 σ（归一化坐标） | 分类准确率 | 样本数 |",
        "|---|---:|---:|",
    ]
    for row in result["pose_noise_robustness"]:
        lines.append(f"| {row['sigma']:.3f} | {row['accuracy']*100:.1f}% | {row['trials']} |")
    lines += [
        "",
        "σ 为归一化图像坐标（1.0=画面宽度）；0.002 约相当于 640px 画面中的 1.3px 抖动。",
        "",
        "## 2. 剧情回放事件统计",
        "",
        "| 场景 | 模式 | 时长 | 关键事件 | 单帧算法耗时中位数 |",
        "|---|---|---:|---|---:|",
    ]
    for row in result["scenarios"]:
        events = ", ".join(f"{k}×{v}" for k, v in row["events"].items())
        lines.append(
            f"| {row['scenario']} | {row['mode']} | {row['duration_s']:.1f}s | {events} | {row['algorithm_ms_median']:.3f} ms |"
        )
    lines += [
        "",
        "说明：mouse_demo 应产生 2 次左键点击（第二次标为双击）、1 次拖拽、1 次右键与双向滚动；"
        "draw_demo 应产生 2 次落笔/抬笔、压力事件与 1 次右键。",
        "",
        "## 3. 五点校准误差（合成关键点 + 噪声）",
        "",
        "| 噪声 σ | 角点平均误差 | 中心点校验误差 |",
        "|---|---:|---:|",
    ]
    for row in result["calibration_noise"]:
        lines.append(
            f"| {row['sigma']:.3f} | {row['mean_corner_error_px']:.2f} px | {row['mean_center_error_px']:.2f} px |"
        )
    lines += [
        "",
        "角点用 4 点拟合，4 点单应矩阵本身可完美通过 4 点，因此角点误差为 0 属正常；"
        "中心点误差才是泛化与验证指标。",
        "",
    ]
    (out / "offline_metrics.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
