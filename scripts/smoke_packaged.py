"""Launch the real EXE without Python/FFmpeg on PATH, offline, offscreen."""
import argparse
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--app-dir", type=Path, default=ROOT / "dist" / "VideoDropStudio")
    app_dir = parser.parse_args().app_dir.resolve()
    folder = ROOT / ".smoke" / "packaged"
    folder.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env.update({"QT_QPA_PLATFORM": "offscreen", "VIDEODROP_DATA_DIR": str(folder / "state"),
                "PATH": str(Path(env.get("WINDIR", "C:/Windows")) / "System32"),
                "HTTP_PROXY": "http://127.0.0.1:9", "HTTPS_PROXY": "http://127.0.0.1:9"})
    result_file = folder / "result.json"
    result_file.unlink(missing_ok=True)
    state = folder / "state"
    state.mkdir(exist_ok=True)
    for name in ("videodrop.log", "videodrop.log.1", "videodrop.log.2"):
        (state / name).write_text("obsolete session error", "utf-8")
    proc = subprocess.run([str(app_dir / "VideoDropStudio.exe"), "--smoke-output", str(folder)],
                          env=env, timeout=110, creationflags=subprocess.CREATE_NO_WINDOW)
    assert proc.returncode == 0, proc.returncode
    result = json.loads(result_file.read_text("utf-8"))
    assert result["ready"] and result["frozen"], result
    assert result["cookies_help_ready"], "Packaged cookie guide illustration is missing"
    assert result["app_help_ready"], "Packaged application guide is missing"
    assert result["studio_ui_ready"] and result["application_name"] == "Video Drop Studio", result
    assert (state / "videodrop.log").is_file(), "Log must survive app exit"
    assert "obsolete session error" not in (state / "videodrop.log").read_text("utf-8"), "Old session errors survived startup"
    assert not (state / "videodrop.log.1").exists() and not (state / "videodrop.log.2").exists()
    plugins = app_dir / "plugins"
    offline_info = folder / "offline-info.json"
    offline_info.write_text(json.dumps({"id": "offline", "title": "offline",
        "url": "https://example.invalid/video.mp4", "ext": "mp4", "extractor": "generic"}), "utf-8")
    check = subprocess.run([str(state / "engine" / "yt-dlp.exe"), "--ignore-config", "--no-plugin-dirs",
        "--plugin-dirs", str(plugins), "--verbose", "--simulate", "--load-info-json", str(offline_info)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20,
        env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    assert check.returncode == 0 and "videodrop-subtitles" in check.stderr, check.stderr
    js = subprocess.run([str(app_dir / "tools" / "deno.exe"), "eval", "console.log(6*7)"],
                        capture_output=True, text=True, timeout=10, env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    assert js.returncode == 0 and js.stdout.strip() == "42", (js.returncode, js.stdout, js.stderr)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    print("PASS: standalone EXE starts with no Python on PATH; bundled engine and Deno work offline", flush=True)
    print("PASS: app startup replaces old logs; current log survives exit", flush=True)
    print("PASS: packaged cookie instructions open with their illustration", flush=True)
    print("PASS: packaged engine loads the VK subtitle compatibility plugin", flush=True)


if __name__ == "__main__":
    main()
