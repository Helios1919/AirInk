"""下载 MediaPipe HandLandmarker 模型到 models/hand_landmarker.task."""

from __future__ import annotations

import argparse
import hashlib
import sys
import urllib.request
from pathlib import Path

URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "models" / "hand_landmarker.task"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="下载 HandLandmarker 模型")
    parser.add_argument("--force", action="store_true", help="覆盖已有文件")
    parser.add_argument("--url", default=URL)
    args = parser.parse_args()
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    if TARGET.exists() and not args.force:
        print(f"模型已存在: {TARGET} ({TARGET.stat().st_size} bytes)")
        print(f"sha256: {sha256(TARGET)}")
        return 0
    tmp = TARGET.with_suffix(".download")
    print(f"下载 {args.url}")
    try:
        req = urllib.request.Request(args.url, headers={"User-Agent": "AirInk/1.0"})
        with urllib.request.urlopen(req, timeout=60) as resp, tmp.open("wb") as fh:
            total = int(resp.headers.get("Content-Length", "0") or 0)
            done = 0
            while True:
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                fh.write(chunk)
                done += len(chunk)
                if total:
                    print(f"\r  {done/1e6:.1f}/{total/1e6:.1f} MB", end="", flush=True)
        print()
        if tmp.stat().st_size < 1_000_000:
            raise RuntimeError("下载文件过小，可能下载失败")
        tmp.replace(TARGET)
    except Exception as exc:
        if tmp.exists():
            tmp.unlink()
        print(f"下载失败: {exc}", file=sys.stderr)
        print("可手动下载后放到 models/hand_landmarker.task：", file=sys.stderr)
        print(URL, file=sys.stderr)
        return 1
    print(f"已保存: {TARGET}")
    print(f"sha256: {sha256(TARGET)}")
    print("来源：Google MediaPipe 官方模型库（Hand Landmarker，float16/1）。许可证与归属见 THIRD_PARTY_NOTICES.md。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
