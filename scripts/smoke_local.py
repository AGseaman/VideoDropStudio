"""Real yt-dlp + FFmpeg integration, Qt scheduling, and process-tree cancellation."""
import ctypes
import functools
import http.server
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QFontDatabase, QFont
from videodrop.app import MainWindow
from videodrop.formats import available_formats, exact_selector
from videodrop.process import ProcessTree
from videodrop.runtime import seed_engine, common_args, load_settings
from videodrop.workers import VideoWorker


def until(app, predicate, timeout=45):
    end = time.monotonic() + timeout
    while not predicate():
        app.processEvents()
        if time.monotonic() > end:
            raise AssertionError("Timed out waiting for Qt operation")
        time.sleep(0.01)
    app.processEvents()


def perform(app, url, **kwargs):
    result = []
    worker = VideoWorker(url, **kwargs)
    worker.result.connect(result.append)
    worker.start()
    until(app, lambda: bool(result) and not worker.isRunning())
    assert "error" not in result[0], result[0]
    return result[0]


def packet_hashes(path):
    data = json.loads(subprocess.check_output([str(ROOT / "tools" / "ffprobe.exe"), "-v", "error",
        "-show_packets", "-show_data_hash", "sha256", "-show_entries", "packet=codec_type,data_hash",
        "-of", "json", str(path)], creationflags=subprocess.CREATE_NO_WINDOW))
    # Containers can interleave differently; compare each stream independently.
    return {kind: [p["data_hash"] for p in data["packets"] if p["codec_type"] == kind]
            for kind in ("video", "audio")}


class Handler(http.server.SimpleHTTPRequestHandler):
    fallback_requests = []
    def log_message(self, *_):
        pass

    def do_GET(self):
        if self.path in {"/reject-cookies.html", "/reject-cookies.mp4"}:
            has_cookie = "videodrop_test=allowed" in (self.headers.get("Cookie") or "")
            self.fallback_requests.append((self.path, has_cookie))
            if has_cookie:
                self.send_error(403, "Cookie session rejected")
                return
            self.path = "/video.html" if self.path.endswith(".html") else "/low.mp4"
        if self.path == "/cookie.html":
            if "videodrop_test=allowed" not in (self.headers.get("Cookie") or ""):
                self.send_error(403, "Cookie required")
                return
            self.path = "/video.html"
        if self.path == "/slow.mp4":
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(100_000_000))
            self.end_headers()
            chunk = (Path(self.directory) / "low.mp4").read_bytes()
            try:
                for _ in range(10000):
                    self.wfile.write(chunk)
                    self.wfile.flush()
                    time.sleep(0.1)
            except (ConnectionError, OSError):
                pass
            return
        super().do_GET()


class OfflineUpdate(QThread):
    status = Signal(str)
    result = Signal(bool, str)

    def run(self):
        self.result.emit(True, "Готово · локальная проверка интерфейса")


def main():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"))
    app.setFont(QFont("Segoe UI", 10))
    from videodrop.style import STYLE
    app.setStyleSheet(STYLE)
    (ROOT / ".smoke").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT / ".smoke") as tmp:
        base = Path(tmp)
        os.environ["VIDEODROP_DATA_DIR"] = str(base / "state")
        seed_engine()
        for name, resolution in (("low", "320x180"), ("high", "640x360")):
            subprocess.run([str(ROOT / "tools" / "ffmpeg.exe"), "-hide_banner", "-loglevel", "error",
                "-f", "lavfi", "-i", f"testsrc=size={resolution}:rate=10", "-f", "lavfi", "-i", "sine=frequency=440",
                "-t", "2", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(base / (name + ".mp4"))],
                check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        (base / "video.html").write_text('<html><head><title>Тестовое видео</title></head><body><video controls>'
            '<source src="/low.mp4" type="video/mp4" label="180p">'
            '<source src="/high.mp4" type="video/mp4" label="360p">'
            '</video></body></html>', "utf-8")
        subprocess.run([str(ROOT / "tools" / "ffmpeg.exe"), "-hide_banner", "-loglevel", "error", "-i", str(base / "high.mp4"),
                        "-c", "copy", "-f", "dash", str(base / "manifest.mpd")], cwd=base, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
        (base / "dash.html").write_text('<html><head><meta charset="utf-8"><title>Видео с отдельным звуком</title></head><body>'
            '<video controls><source src="/manifest.mpd" type="application/dash+xml"></video></body></html>', "utf-8")
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(base)))
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/video.html"
        try:
            info = perform(app, url)["info"]
            formats, _ = available_formats(info)
            assert len(formats) == 2, info.get("formats")
            for index, fmt in enumerate(formats):
                folder = base / "Загрузки с пробелами"
                result = perform(app, url, selector=exact_selector(fmt, None), destination=str(folder))
                output = Path(result["path"])
                chosen = next(f for f in info["formats"] if str(f["format_id"]) == fmt.id)
                original = base / chosen["url"].rsplit("/", 1)[-1]
                assert output.read_bytes() == original.read_bytes(), "Wrong selected stream downloaded"
            print("PASS: real yt-dlp extraction and exact-format downloads, Unicode destination", flush=True)

            cookie = base / "Мои cookies.txt"
            cookie.write_text("# Netscape HTTP Cookie File\n127.0.0.1\tFALSE\t/\tFALSE\t" +
                              str(int(time.time()) + 3600) + "\tvideodrop_test\tallowed\n", "utf-8")
            original_cookie = cookie.read_bytes()
            cookie_url = f"http://127.0.0.1:{server.server_port}/cookie.html"
            cookie_info = perform(app, cookie_url, cookies_path=str(cookie))["info"]
            cookie_formats, _ = available_formats(cookie_info)
            cookie_results = []
            cookie_tasks = [VideoWorker(cookie_url, cookies_path=str(cookie),
                selector=exact_selector(cookie_formats[0], None), destination=str(base / "cookie-downloads")) for _ in range(2)]
            for task in cookie_tasks:
                task.result.connect(cookie_results.append)
                task.start()
            until(app, lambda: len(cookie_results) == 2 and all(not task.isRunning() for task in cookie_tasks))
            assert all("path" in result for result in cookie_results), cookie_results
            copies = [task.cookie_copy.name for task in cookie_tasks]
            assert len(set(copies)) == 2 and all(not Path(path).exists() for path in copies)
            assert cookie.read_bytes() == original_cookie, "Source cookies must never change"
            print("PASS: cookie-authenticated probe and parallel downloads; original unchanged, temporary copies removed", flush=True)

            Handler.fallback_requests.clear()
            public_url = f"http://127.0.0.1:{server.server_port}/reject-cookies.html"
            fallback_info = perform(app, public_url, cookies_path=str(cookie))
            assert "info" in fallback_info and fallback_info["cookies_fallback"], fallback_info
            probe_requests = [cookies for path, cookies in Handler.fallback_requests if path.endswith(".html")]
            assert probe_requests[0] is True and probe_requests[-1] is False, probe_requests
            public_file_url = f"http://127.0.0.1:{server.server_port}/reject-cookies.mp4"
            public_info = perform(app, public_file_url)["info"]
            public_formats, _ = available_formats(public_info)
            Handler.fallback_requests.clear()
            retried = perform(app, public_file_url, cookies_path=str(cookie),
                              selector=exact_selector(public_formats[0], None), destination=str(base / "cookie-fallback"))
            assert retried["cookies_fallback"], retried
            assert Path(retried["path"]).read_bytes() == (base / "low.mp4").read_bytes()
            assert len(list((base / "cookie-fallback").iterdir())) == 1, "Retry leaked partial files"
            download_requests = [cookies for path, cookies in Handler.fallback_requests if path.endswith(".mp4")]
            assert download_requests[0] is True and download_requests[-1] is False, download_requests
            assert cookie.read_bytes() == original_cookie
            print("PASS: real cookie-rejected probe and transfer retry without cookies; original file and chosen video preserved", flush=True)

            dash_url = f"http://127.0.0.1:{server.server_port}/dash.html"
            dash_info = perform(app, dash_url)["info"]
            dash_video, dash_audio = available_formats(dash_info)
            assert dash_video and dash_audio and not dash_video[0].has_audio, dash_info
            merged = perform(app, dash_url, selector=exact_selector(dash_video[0], dash_audio[0]), destination=str(base / "merged"))
            assert Path(merged["path"]).suffix == ".mkv", merged
            streams = json.loads(subprocess.check_output([str(ROOT / "tools" / "ffprobe.exe"), "-v", "error", "-show_streams", "-of", "json", merged["path"]], creationflags=subprocess.CREATE_NO_WINDOW))["streams"]
            assert any(s["codec_type"] == "video" and s["height"] == 360 for s in streams), streams
            assert any(s["codec_type"] == "audio" for s in streams), streams
            print("PASS: exact separate video/audio selection and real FFmpeg MKV merge", flush=True)
            mp4 = perform(app, dash_url, selector=exact_selector(dash_video[0], dash_audio[0]),
                          output_container="mp4", destination=str(base / "merged-mp4"))
            assert Path(mp4["path"]).suffix == ".mp4", mp4
            assert packet_hashes(mp4["path"]) == packet_hashes(merged["path"]), "Container switch changed encoded packets"
            single_mkv = perform(app, url, selector=exact_selector(formats[0], None),
                                 output_container="mkv", destination=str(base / "remuxed-mkv"))
            assert Path(single_mkv["path"]).suffix == ".mkv", single_mkv
            assert packet_hashes(single_mkv["path"]) == packet_hashes(base / "high.mp4")
            # Exercise a real WebM target with codecs it actually supports.
            subprocess.run([str(ROOT / "tools" / "ffmpeg.exe"), "-v", "error", "-i", str(base / "low.mp4"),
                "-c:v", "libvpx-vp9", "-deadline", "realtime", "-cpu-used", "8", "-c:a", "libopus",
                str(base / "web-source.mkv")], check=True, creationflags=subprocess.CREATE_NO_WINDOW)
            web_url = f"http://127.0.0.1:{server.server_port}/web-source.mkv"
            web_info = perform(app, web_url)["info"]
            web_video, _ = available_formats(web_info)
            webm = perform(app, web_url, selector=exact_selector(web_video[0], None),
                           output_container="webm", destination=str(base / "remuxed-webm"))
            assert Path(webm["path"]).suffix == ".webm", webm
            assert packet_hashes(webm["path"]) == packet_hashes(base / "web-source.mkv")
            print("PASS: MP4 merge, single-file MKV/WebM remux; encoded audio/video packets unchanged", flush=True)
            errors = []
            with patch("videodrop.workers.common_args", return_value=common_args() +
                       ["--postprocessor-args", "Merger+ffmpeg_o:-videodrop_invalid_option"]):
                failed = VideoWorker(dash_url, selector=exact_selector(dash_video[0], dash_audio[0]),
                                     destination=str(base / "failed-merge"))
                failed.result.connect(errors.append)
                failed.start()
                until(app, lambda: bool(errors) and not failed.isRunning())
            assert "Unrecognized option" in errors[0].get("error", ""), errors
            print("PASS: real FFmpeg failure includes its diagnostic reason", flush=True)

            # The real selector must fail when the selected format is removed; never fallback.
            bad = []
            missing = VideoWorker(url, selector='[format_id="does-not-exist"]', destination=str(base / "bad"))
            missing.result.connect(bad.append)
            missing.start()
            until(app, lambda: bad and not missing.isRunning())
            assert "error" in bad[0]
            assert not list((base / "bad").iterdir()), "Failed task leaked staging files"
            print("PASS: missing format fails and removes only its staging directory", flush=True)

            # Slow real HTTP download and cancellation through the Windows Job Object.
            slow_url = f"http://127.0.0.1:{server.server_port}/slow.mp4"
            slow_info = perform(app, slow_url)["info"]
            slow_formats, _ = available_formats(slow_info)
            events, cancelled = [], []
            task = VideoWorker(slow_url, selector=exact_selector(slow_formats[0], None), destination=str(base / "cancel"))
            task.progress_event.connect(lambda kind, data: events.append(kind))
            task.result.connect(cancelled.append)
            task.start()
            until(app, lambda: "progress" in events)
            task.cancel()
            until(app, lambda: cancelled and not task.isRunning())
            assert cancelled[0].get("cancelled"), cancelled
            assert not list((base / "cancel").iterdir()), "Cancelled task leaked staging files"
            print("PASS: cancellation during transfer and cleanup", flush=True)

            # Parent and child must die together, including a long-running postprocessor.
            child_pid_file = base / "child-pid.txt"
            program = "import subprocess,sys,time; from pathlib import Path; p=subprocess.Popen([sys.executable,'-c','import time; time.sleep(90)']); Path(sys.argv[1]).write_text(str(p.pid)); time.sleep(90)"
            tree = ProcessTree()
            parent = tree.start([sys.executable, "-c", program, str(child_pid_file)])
            until(app, child_pid_file.exists)
            child_pid = int(child_pid_file.read_text())
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
            kernel.OpenProcess.restype = ctypes.c_void_p
            kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            handle = kernel.OpenProcess(0x00100000, False, child_pid)
            assert handle
            tree.kill()
            parent.wait(timeout=5)
            assert kernel.WaitForSingleObject(handle, 5000) == 0, "Child process survived cancellation"
            kernel.CloseHandle(handle)
            tree.close()
            print("PASS: cancellation kills the complete subprocess tree", flush=True)

            # Exercise production cards and scheduling with real local downloads.
            with patch("videodrop.app.UpdateWorker", OfflineUpdate):
                window = MainWindow()
                window.folder.setText(str(base / "parallel"))
                window.MAX_DOWNLOADS = 1
                window.show()
                window.fit_to_screen()
                app.processEvents()
                assert window.screen().availableGeometry().contains(window.frameGeometry())
                until(app, lambda: window.ready and window.updater is None)
                assert not window.active_cookies()
                with patch("videodrop.app.QFileDialog.getOpenFileName", return_value=(str(cookie), "")):
                    window.choose_cookies()
                assert window.active_cookies() == str(cookie)
                assert load_settings()["cookies_path"] == str(cookie)
                assert load_settings()["cookies_enabled"] is True
                window.cookies_toggle.click()
                assert window.cookies_panel.isVisible()
                app.processEvents()
                window.grab().save(str(ROOT / ".smoke" / "cookies-panel.png"))
                window.disable_cookies()
                assert not window.active_cookies()
                window.cookies_toggle.click()
                window.set_engine_status("Готово · 2026.08.19")
                app.processEvents()
                window.grab().save(str(ROOT / ".smoke" / "empty.png"))
                for _ in range(3):
                    window.url.setText(url)
                    window.add_url()
                until(app, lambda: all(c.phase == "ready" for c in window.cards))
                card = window.cards[0]
                card.on_event("progress", {"downloaded_bytes": 100, "total_bytes_estimate": 200})
                assert "≈" in card.status.text() and "оценка" in card.status.text()
                card.on_event("progress", {"downloaded_bytes": 100, "total_bytes": 200})
                assert "≈" not in card.status.text()
                # First low-quality selection remains frozen when queued.
                window.cards[0].quality.setCurrentIndex(1)
                window.cards[0].container.setCurrentIndex(window.cards[0].container.findData("mkv"))
                window.download_all()
                assert window.cards[0].worker.output_container == "mkv"
                assert not window.cards[0].container.isEnabled(), "Queued/running format must stay frozen"
                assert sum(c.worker is not None and c.worker.selector is not None for c in window.cards) == 1
                assert sum(c.phase == "queued" for c in window.cards) == 2
                assert window.cards[1].cancel_button.isVisible(), "Queued task must be cancellable"
                window.cards[1].cancel()
                window.MAX_DOWNLOADS = 2
                window.schedule()
                until(app, lambda: all(c.phase in {"done", "cancelled"} and c.worker is None for c in window.cards))
                outputs = [Path(c.output) for c in window.cards if c.phase == "done"]
                assert len(outputs) == 2 and len(set(outputs)) == 2
                assert all(file.is_file() for file in outputs)
                assert Path(window.cards[0].output).suffix == ".mkv"
                # Capture a reproducible preview of the actual QWidget interface.
                card = window.cards[0]
                card.on_result({"info": dash_info})
                card.open_button.hide()
                web_index = card.container.findData("webm")
                assert not card.container.model().item(web_index).isEnabled(), "H.264 + AAC cannot go into WebM"
                card.container.setCurrentIndex(web_index)
                assert not card.action.isEnabled()
                card.act()
                assert card.phase == "ready" and card.worker is None
                card.container.setCurrentIndex(card.container.findData("mp4"))
                card.settings_button.click()
                app.processEvents()
                assert "MP4" in card.format_hint.text() and "потери качества" in card.format_hint.text()
                assert card.action.isEnabled() and card.audio.isVisible()
                app.processEvents()
                window.grab().save(str(ROOT / ".smoke" / "preview.png"))
                window.close()
                app.processEvents()
            print("PASS: GUI probes, queue limit, parallel jobs, queued cancellation and unique output names", flush=True)
        finally:
            server.shutdown()
            server.server_close()
    print("All local smoke checks passed", flush=True)


if __name__ == "__main__":
    main()
