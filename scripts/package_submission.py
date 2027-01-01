"""生成提交包：源码 zip、提交材料 zip 与 Windows 提交文件夹."""
from __future__ import annotations
import shutil, subprocess, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WIN = Path("/mnt/d/@Learning/AirInk_隔空绘控组_提交包")
PROJECT_WIN = Path("/mnt/d/Projects/AirInk")
REPORT = ROOT / "docs" / "report" / "AirInk_隔空绘控组_实验报告.docx"
SUBMISSION = ROOT / "docs" / "submission" / "AirInk_隔空绘控组_提交文档.docx"
VIDEO = ROOT / "docs" / "video" / "AirInk_隔空绘控组_演示视频.mp4"
SOURCE_ZIP = ROOT / "AirInk_隔空绘控组_源码.zip"

EXCLUDE_DIRS = {".venv", "__pycache__", ".pytest_cache", ".git", "dist", "build", "data", "dist_submission"}
EXCLUDE_PREFIXES = [
    "docs/video/frames/", "docs/video/build/", "docs/video/preview/", "docs/video/audio/", "docs/video/slides/",
]
EXCLUDE_FILES = {"run_out.log", "run_err.log", "build_log.txt", "build_err.txt", "AirInk.spec"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo"}


def included(rel: Path) -> bool:
    parts = rel.parts
    if any(p in EXCLUDE_DIRS for p in parts[:-1]):
        return False
    s = rel.as_posix()
    if any(s.startswith(p) for p in EXCLUDE_PREFIXES):
        return False
    if s in EXCLUDE_FILES or rel.suffix in EXCLUDE_SUFFIXES:
        return False
    if s == "docs/video/AirInk_隔空绘控组_演示视频.mp4":
        return False
    if s.endswith(".mp4") or s.endswith(".mp3"):
        return False
    return True


def make_source_zip() -> None:
    if SOURCE_ZIP.exists():
        SOURCE_ZIP.unlink()
    with zipfile.ZipFile(SOURCE_ZIP, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for path in sorted(ROOT.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT)
            if not included(rel):
                continue
            zf.write(path, Path("AirInk") / rel)
    print("source_zip", SOURCE_ZIP, SOURCE_ZIP.stat().st_size / 1e6, "MB")


def make_readme() -> str:
    return """AirInk 隔空绘控 — 期末提交包说明
====================================

课程：Python 课程设计（2027 年 1 月）
项目：AirInk 隔空绘控 —— 基于 MediaPipe 的 Windows 隔空鼠标与绘画交互系统
标题/组名：AirInk_隔空绘控组
GitHub：https://github.com/Helios1919/AirInk
组员：王海兵（2513204）、赵增豪（2512349）、陈绘羽（2510543）、郭宇情（2512401）
指导教师：课程要求与官方提交文档模板均未设置该字段，无需填写；如学校另有要求再补。
提交链接：https://nankai.feishu.cn/share/base/form/shrcnjyxBe2ZNlvs0TKSZKo4Iub
组队链接：https://nankai.feishu.cn/share/base/form/shrcnEPLTWRAo072cUoyx8KhIlb

本包包含
--------
1. AirInk_隔空绘控组_实验报告.docx —— 应用型实验报告（功能、思路、技术栈、环境、交互、测试、部署等）。
2. AirInk_隔空绘控组_提交文档.docx —— 已按官方 Submission document 模板的五节结构重排（Introduction / Source Code / Lab Report / Member division of labor / Others）。
3. AirInk_隔空绘控组_演示视频.mp4 —— 3 分 55 秒演示视频（1920×1080，中文旁白）。
4. AirInk_隔空绘控组_源码.zip —— 源码、模型、配置、测试、脚本、文档与截图（不含视频/运行包/演示帧，以控制体积）。
5. AirInk_隔空绘控组_可运行包.zip —— 可选：PyInstaller onedir Windows 可运行包（解压后约 439 MB，zip 约 191 MB）。
6. AirInk_隔空绘控组_提交材料.zip —— 将 1~4 与说明打包在一起，便于上传（不含可运行包）。
7. 提交说明.txt —— 本文件。

提交前需确认的事项
------------------
[x] 组员信息已填入实验报告与提交文档：王海兵（2513204）、赵增豪（2512349）、陈绘羽（2510543）、郭宇情（2512401）。
[x] 提交文档已按官方 Submission document 模板的五节结构重排；模板原件存于源码包 docs/submission/。
[x] 课程要求与官方模板均没有“指导教师”字段，无需填写（如学校另有要求再补）。
[x] Github link 已填入提交文档第 2 节：https://github.com/Helios1919/AirInk；源码也随包附 zip。
[x] 本次提交**不做真实场景测试**：演示视频与评测数据以合成关键点回放为主，实验报告 6.5 节已如实说明；
    真实手部与外部绘画软件场景测试不作为本次提交内容，相关流程保留作为后续工作。
[ ] 确认演示视频 ≤5 分钟、提交文档和实验报告文件名/标题符合“项目名称_组名”的要求。
[ ] 在飞书表单中按课程要求提交：演示视频 + 提交文档 + 实验报告（以及表单要求的源码）。

运行与验证
----------
- 源码运行：在源码目录执行 python main.py；首次需 python scripts\\download_model.py。
- 无摄像头体验：python main.py --config configs\\demo_mouse.yaml。
- 可运行包（可选）：解压后运行 AirInk\\AirInk.exe，默认会弹出首次使用向导。
- 可运行包已在本机以离屏方式冒烟启动通过；干净机器上的完整 GUI/摄像头/热键验收未纳入本次提交。
- 源码与视频均由程序在离屏/合成输入下生成，HUD 与画板使用应用的真实组件。

原创性与 AI 辅助
----------------
项目参考了公开开源项目的思路（未复制代码），第三方依赖、模型与论文引用见源码包内
THIRD_PARTY_NOTICES.md 与实验报告参考文献。实现与文档整理使用了 AI 编程助手作为辅助工具，
需求定义、方案取舍、运行验证、测试与最终提交由项目组负责。
"""


def main() -> int:
    make_source_zip()
    WIN.mkdir(parents=True, exist_ok=True)
    for f in WIN.glob("*"):
        if f.is_file():
            f.unlink()
    shutil.copy2(REPORT, WIN / REPORT.name)
    shutil.copy2(SUBMISSION, WIN / SUBMISSION.name)
    shutil.copy2(VIDEO, WIN / VIDEO.name)
    shutil.copy2(SOURCE_ZIP, WIN / "AirInk_隔空绘控组_源码.zip")
    readme = make_readme()
    (WIN / "提交说明.txt").write_text(readme, encoding="utf-8")

    # 小体积提交材料 zip（不含可运行包）
    materials = WIN / "AirInk_隔空绘控组_提交材料.zip"
    if materials.exists():
        materials.unlink()
    with zipfile.ZipFile(materials, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for name in (REPORT.name, SUBMISSION.name, VIDEO.name, "AirInk_隔空绘控组_源码.zip", "提交说明.txt"):
            zf.write(WIN / name, name)
    print("materials_zip", materials, materials.stat().st_size / 1e6, "MB")

    # 可运行包 zip：从 Windows dist 压缩（如果存在）
    runtime_zip = WIN / "AirInk_隔空绘控组_可运行包.zip"
    dist_dir = PROJECT_WIN / "dist" / "AirInk"
    if dist_dir.exists():
        if runtime_zip.exists():
            runtime_zip.unlink()
        ps = (
            "Compress-Archive -Path 'D:\\Projects\\AirInk\\dist\\AirInk' "
            f"-DestinationPath 'D:\\@Learning\\AirInk_隔空绘控组_提交包\\AirInk_隔空绘控组_可运行包.zip' "
            "-CompressionLevel Fastest -Force"
        )
        print("compressing runnable package...")
        proc = subprocess.run(
            ["powershell.exe", "-NoLogo", "-NoProfile", "-Command", ps],
            capture_output=True, text=True,
        )
        if proc.returncode != 0:
            print("Compress-Archive failed", proc.stderr[-1000:])
            print("可运行包未打包；仍可使用 D:\\Projects\\AirInk\\dist\\AirInk")
        else:
            print("runtime_zip", runtime_zip, runtime_zip.stat().st_size / 1e6, "MB")
    else:
        print("dist not found; runtime zip skipped")

    print("FILES:")
    for p in sorted(WIN.iterdir()):
        if p.is_file():
            print(" ", p.name, round(p.stat().st_size / 1e6, 2), "MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
