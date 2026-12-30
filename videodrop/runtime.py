"""Portable assets, per-user writable state, and checked engine updates."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request


def root_dir() -> Path:
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent


def data_dir() -> Path:
    # Environment override is useful for isolated integration tests and portable deployments.
    base = os.environ.get("VIDEODROP_DATA_DIR")
    result = Path(base) if base else Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "VideoDropStudio"
    result.mkdir(parents=True, exist_ok=True)
    return result


def load_settings() -> dict:
    try:
        return json.loads((data_dir() / "settings.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(settings: dict):
    path = data_dir() / "settings.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(settings, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, path)


def hidden_kwargs() -> dict:
    return {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def engine_path() -> Path:
    return data_dir() / "engine" / "yt-dlp.exe"


def seed_engine():
    target = engine_path()
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        bundled = root_dir() / "tools" / "yt-dlp.exe"
        if not bundled.is_file():
            raise RuntimeError("Не найден компонент загрузки. Распакуйте архив приложения полностью.")
        tmp = target.with_suffix(".seed")
        shutil.copyfile(bundled, tmp)
        os.replace(tmp, target)
    for name in ("ffmpeg.exe", "ffprobe.exe", "deno.exe"):
        if not (root_dir() / "tools" / name).is_file():
            raise RuntimeError(f"Не найден {name}. Распакуйте архив приложения полностью.")


def common_args() -> list[str]:
    tools = root_dir() / "tools"
    return [str(engine_path()), "--ignore-config", "--no-plugin-dirs",
            "--plugin-dirs", str(root_dir() / "plugins"), "--no-update",
            "--no-playlist", "--encoding", "utf-8", "--color", "never",
            "--socket-timeout", "20", "--retries", "3", "--fragment-retries", "3",
            "--ffmpeg-location", str(tools), "--no-js-runtimes",
            "--js-runtimes", f"deno:{tools / 'deno.exe'}"]


def engine_version(path: Path | None = None) -> str:
    result = subprocess.run([str(path or engine_path()), "--version"], capture_output=True,
                            text=True, timeout=12, check=True, **hidden_kwargs())
    return result.stdout.strip()


def fetch(url: str, limit: int, deadline: float) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "VideoDrop/1.0", "Accept": "application/vnd.github+json"})
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Update deadline exceeded")
    with urllib.request.urlopen(request, timeout=min(8, remaining)) as response:
        chunks, total = [], 0
        while True:
            if time.monotonic() >= deadline:
                raise TimeoutError("Update deadline exceeded")
            chunk = response.read(256 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                raise ValueError("Response is too large")
            chunks.append(chunk)
        return b"".join(chunks)


def check_update(status) -> str:
    seed_engine()
    current = engine_version()
    status(f"Проверяем обновления · {current}")
    deadline = time.monotonic() + 35
    release = json.loads(fetch("https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest", 2_000_000, deadline))
    latest = str(release["tag_name"])
    if current == latest:
        return f"Готово · {current}"
    # Do not downgrade an engine that is newer than the current stable release.
    if current.replace(".", "").isdigit() and latest.replace(".", "").isdigit() and current > latest:
        return f"Готово · {current}"
    status(f"Обновляем до {latest}…")
    assets = {asset["name"]: asset for asset in release["assets"]}
    asset = assets["yt-dlp.exe"]
    url = asset["browser_download_url"]
    if not url.startswith("https://github.com/yt-dlp/yt-dlp/releases/download/"):
        raise ValueError("Unexpected update source")
    digest = asset.get("digest") or ""
    if digest.startswith("sha256:"):
        expected = digest.partition(":")[2].lower()
    else:
        sums_url = assets["SHA2-256SUMS"]["browser_download_url"]
        if not sums_url.startswith("https://github.com/yt-dlp/yt-dlp/releases/download/"):
            raise ValueError("Unexpected checksum source")
        sums = fetch(sums_url, 100_000, deadline).decode("utf-8")
        expected = next(line.split()[0] for line in sums.splitlines() if line.split()[-1].lstrip("*") == "yt-dlp.exe")
    payload = fetch(url, 80_000_000, deadline)
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError("SHA-256 mismatch")
    target = engine_path()
    candidate = target.with_name("yt-dlp.new.exe")
    try:
        candidate.write_bytes(payload)
        if engine_version(candidate) != latest:
            raise ValueError("Unexpected engine version")
        shutil.copyfile(target, target.with_suffix(".previous.exe"))
        os.replace(candidate, target)
    finally:
        candidate.unlink(missing_ok=True)
    return f"Готово · {latest} · обновлено"
