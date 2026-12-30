"""Build an explicit allowlist; never package cookies, virtualenvs or user files."""
from pathlib import Path
import argparse
import json
import os
import shutil
import subprocess
import sys
import zipfile
from importlib.metadata import distribution

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist-dir", type=Path, default=ROOT / "dist",
                        help="Build separately while an existing app is running")
    args = parser.parse_args()
    dist_dir = args.dist_dir.resolve()
    # PyInstaller cleans the output directory before copying the new build.
    # Check a running/locked EXE first so cleanup cannot leave an incomplete app.
    executable = dist_dir / "VideoDropStudio" / "VideoDropStudio.exe"
    if os.name == "nt" and executable.is_file():
        try:
            with executable.open("r+b"):
                pass
        except PermissionError:
            raise SystemExit("Закройте Video Drop Studio перед пересборкой: Windows блокирует замену EXE. Файлы приложения не изменены.")
    for name in ("yt-dlp.exe", "ffmpeg.exe", "ffprobe.exe", "deno.exe"):
        if not (ROOT / "tools" / name).is_file():
            raise SystemExit("First run scripts/prepare_tools.py; missing " + name)
    guide_image = ROOT / "assets" / "cookies-export.png"
    if not guide_image.is_file():
        raise SystemExit("Missing cookies guide illustration: " + str(guide_image))
    plugin_file = Path("plugins/videodrop/yt_dlp_plugins/extractor/vk_subtitles.py")
    if not (ROOT / plugin_file).is_file():
        raise SystemExit("Missing VK subtitle compatibility plugin")
    # Do not collect native DLLs from unrelated tools on the developer's PATH
    # (e.g. Poppler's icuuc.dll has a different ABI than Windows' ICU shim).
    build_env = os.environ.copy()
    windows = Path(build_env.get("WINDIR", "C:/Windows"))
    build_env["PATH"] = os.pathsep.join(map(str, (Path(sys.executable).parent,
        Path(sys.base_prefix), windows / "System32", windows)))
    subprocess.run([sys.executable, str(ROOT / "scripts" / "make_icon.py")], check=True, cwd=ROOT, env=build_env)
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--icon", str(ROOT / "build" / "videodrop.ico"),
                    "--onedir", "--name", "VideoDropStudio", "--distpath", str(dist_dir),
                    "--exclude-module", "PySide6.QtWebEngineCore",
                    "--hidden-import", "PySide6.support.deprecated",
                    "--exclude-module", "PySide6.QtWebEngineWidgets", "--exclude-module", "PySide6.QtQml",
                    str(ROOT / "launch_app.py")], cwd=ROOT, env=build_env, check=True)
    output = dist_dir / "VideoDropStudio"
    # License files are copied from the exact wheels used in this build.
    for package in ("PySide6-Essentials", "shiboken6", "PyInstaller"):
        dist = distribution(package)
        for entry in dist.files or []:
            if "/licenses/" in str(entry).replace("\\", "/"):
                source = Path(dist.locate_file(entry))
                if source.is_file():
                    target = ROOT / "licenses" / package / source.name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, target)
    (output / "tools").mkdir(exist_ok=True)
    for name in ("yt-dlp.exe", "ffmpeg.exe", "ffprobe.exe", "deno.exe", "manifest.json"):
        shutil.copyfile(ROOT / "tools" / name, output / "tools" / name)
    shutil.copytree(ROOT / "licenses", output / "licenses", dirs_exist_ok=True)
    (output / "ПРОЧТИ МЕНЯ.txt").write_text((ROOT / "README-user.txt").read_text("utf-8"), "utf-8-sig")
    # Explicit source allowlist; no workspace glob can sweep in personal files.
    source_root = output / "source"
    for asset_root in (output, source_root):
        (asset_root / "assets").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(guide_image, asset_root / "assets" / guide_image.name)
        target = asset_root / plugin_file
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / plugin_file, target)
    for name in ("launch_app.py", "requirements-desktop.txt", "README.md"):
        target = source_root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    for folder in ("videodrop", "scripts", "tests"):
        for file in (ROOT / folder).glob("*.py"):
            target = source_root / folder / file.name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, target)
    # Exercise the compiled application before creating a distributable archive.
    # This catches native dependency mistakes that Python-source tests cannot see.
    subprocess.run([sys.executable, str(ROOT / "scripts" / "smoke_packaged.py"), "--app-dir", str(output)],
                   cwd=ROOT, env=build_env, check=True)
    archive_path = dist_dir / "VideoDropStudio-Windows-x64.zip"
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for file in sorted(output.rglob("*")):
            if file.is_file():
                archive.write(file, Path("VideoDropStudio") / file.relative_to(output))
    print(f"Archive: {archive_path} ({archive_path.stat().st_size / 1024**2:.1f} MB)")


if __name__ == "__main__":
    main()
