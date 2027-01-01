"""生成演示/测试用的合成关键点 JSONL 文件."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from airink.core.calibration import ScreenRect  # noqa: E402
from airink.core.synthetic import Storyboard  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="生成合成关键点回放数据")
    parser.add_argument("--out", default=str(ROOT / "data"))
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--seconds", type=float, default=None)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    screen = ScreenRect(0, 0, 1920, 1080)
    for scenario in ("mouse_demo", "draw_demo"):
        board = Storyboard(scenario, screen, 0.8)
        duration = args.seconds or board.duration
        path = out / f"{scenario}.jsonl"
        count = 0
        with path.open("w", encoding="utf-8") as fh:
            t = 0.0
            while t < duration:
                sample = board.sample(t)
                fh.write(
                    json.dumps(
                        {
                            "t": round(t, 4),
                            "label": sample.label,
                            "pose": sample.gesture,
                            "landmarks": sample.landmarks.tolist(),
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                count += 1
                t += 1.0 / args.fps
        print(f"{path}  {count} frames  {duration:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
