import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from videodrop.formats import (available_formats, codec_name, container_args, container_support, display_text,
                              exact_selector, friendly_error, parse_event, valid_url)
from videodrop.workers import CookieFileError, DownloadAttemptError, VideoWorker, publish_file
from videodrop import runtime
from videodrop.session_log import SessionLog


class FormatTests(unittest.TestCase):
    def test_short_labels_keep_all_variants_and_original_details(self):
        video, audio = available_formats({"formats": [
            {"format_id": "one", "height": 2160, "vcodec": "vp09.02.51.10", "acodec": "none", "tbr": 5000},
            {"format_id": "two", "height": 2160, "vcodec": "vp09.02.51.10", "acodec": "none", "tbr": 4000},
            {"format_id": "audio", "vcodec": "none", "acodec": "mp4a.40.2", "ext": "m4a", "abr": 129.471},
        ]})
        self.assertEqual([v.id for v in video], ["one", "two"])
        self.assertNotEqual(video[0].label, video[1].label)
        self.assertIn("VP9", video[0].label)
        self.assertNotIn("vp09.02", video[0].label)
        self.assertNotIn("ID", video[0].label)
        self.assertIn("vp09.02.51.10", video[0].details)
        self.assertIn("ID: one", video[0].details)
        self.assertIn("AAC", audio[0].label)
        self.assertIn("129 кбит/с", audio[0].label)
        self.assertEqual(codec_name("avc1.640028"), "H.264")
        self.assertEqual(codec_name("av01.0.13M"), "AV1")
        self.assertEqual(codec_name("mp4a.ad"), "Opus")
        self.assertEqual(exact_selector(video[1], audio[0]), 'best*[format_id="two"]+best*[format_id="audio"]')

    def test_container_compatibility_does_not_replace_selected_streams(self):
        video, audio = available_formats({"formats": [
            {"format_id": "h264", "vcodec": "avc1.640028", "acodec": "none", "ext": "mp4"},
            {"format_id": "av1", "vcodec": "av01.0.12M", "acodec": "none", "ext": "mp4"},
            {"format_id": "aac", "vcodec": "none", "acodec": "mp4a.40.2", "ext": "m4a"},
            {"format_id": "opus", "vcodec": "none", "acodec": "opus", "ext": "webm"},
        ]})
        by_id = {f.id: f for f in video + audio}
        self.assertIn("без встроенного звука", by_id["h264"].label)
        self.assertFalse(container_support("webm", by_id["h264"], by_id["opus"]))
        self.assertFalse(container_support("webm", by_id["av1"], by_id["aac"]))
        self.assertTrue(container_support("webm", by_id["av1"], by_id["opus"]))
        for output in ("mp4", "mkv", "webm"):
            self.assertEqual(container_args(output), ["--merge-output-format", output, "--remux-video", output])
        with self.assertRaises(ValueError):
            container_args("--exec")

    def test_cookie_option_does_not_hide_real_error_and_names_are_hidden(self):
        detail = "[debug] Command-line config: ['--cookies', 'cookie.txt']\nERROR: Postprocessing: Conversion failed!"
        self.assertIn("обработать", friendly_error(detail))
        self.assertNotIn("yt-dlp", display_text("ERROR yt-dlp.exe yt_dlp.YoutubeDL"))

    def test_invalid_cookie_file_fails_before_starting_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            cookie = Path(tmp) / "cookies.txt"
            cookie.write_text("not a cookie export", "utf-8")
            worker = VideoWorker("https://youtube.com/watch?v=example", cookies_path=str(cookie))
            with patch("videodrop.workers.ProcessTree.start") as start:
                with self.assertRaisesRegex(CookieFileError, "Неверный формат cookies"):
                    worker._attempt(True)
                start.assert_not_called()
            self.assertFalse(Path(worker.cookie_copy.name).exists())

    def test_cookie_failure_retries_once_and_emits_only_final_result(self):
        worker = VideoWorker("https://example.com/video", cookies_path="chosen.txt")
        results, events = [], []
        worker.result.connect(results.append)
        worker.progress_event.connect(lambda kind, value: events.append(kind))
        with patch.object(worker, "_attempt", side_effect=[DownloadAttemptError("ERROR: login required"),
                           {"info": {"title": "Public video"}}]) as attempt:
            worker.run()
        self.assertEqual([call.args for call in attempt.call_args_list], [(True,), (False,)])
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0]["cookies_fallback"])
        self.assertEqual(events, ["cookies_fallback"])

    def test_both_cookie_attempt_errors_are_preserved(self):
        worker = VideoWorker("https://example.com/video", cookies_path="chosen.txt")
        results = []
        worker.result.connect(results.append)
        with patch.object(worker, "_attempt", side_effect=[DownloadAttemptError("login required"),
                           DownloadAttemptError("HTTP Error 403")]) as attempt:
            worker.run()
        self.assertEqual(attempt.call_count, 2)
        self.assertEqual(results[0]["error"], "HTTP Error 403")
        self.assertEqual(results[0]["cookie_error"], "login required")

    def test_local_errors_and_cancellation_do_not_retry_download(self):
        for error in (DownloadAttemptError("ERROR: Postprocessing: Conversion failed!"),
                      DownloadAttemptError("ERROR: No space left on device"), OSError("local failure")):
            worker = VideoWorker("https://example.com/video", cookies_path="chosen.txt")
            results = []
            worker.result.connect(results.append)
            with patch.object(worker, "_attempt", side_effect=error) as attempt:
                worker.run()
            self.assertEqual(attempt.call_count, 1)
            self.assertIn("error", results[0])
        worker = VideoWorker("https://example.com/video", cookies_path="chosen.txt")
        results = []
        worker.result.connect(results.append)
        def cancel_in_attempt(*_):
            worker.cancelled.set()
            raise DownloadAttemptError("cancelled")
        with patch.object(worker, "_attempt", side_effect=cancel_in_attempt) as attempt:
            worker.run()
        self.assertEqual(attempt.call_count, 1)
        self.assertEqual(results, [{"cancelled": True}])

    def test_all_real_video_variants_and_audio_are_preserved(self):
        videos, audio = available_formats({"formats": [
            {"format_id": "137", "height": 1080, "fps": 30, "vcodec": "avc1", "acodec": "none", "ext": "mp4"},
            {"format_id": "248", "height": 1080, "fps": 30, "vcodec": "vp9", "acodec": "none", "ext": "webm"},
            {"format_id": "299", "height": 1080, "fps": 60, "vcodec": "avc1", "acodec": "none", "ext": "mp4"},
            {"format_id": "18", "height": 360, "vcodec": "avc1", "acodec": "aac", "ext": "mp4"},
            {"format_id": "140", "vcodec": "none", "acodec": "aac", "abr": 128, "ext": "m4a"},
            {"format_id": "story", "vcodec": "images", "ext": "mhtml"},
            {"format_id": "drm", "vcodec": "avc1", "height": 2160, "has_drm": True},
        ]})
        self.assertEqual([v.id for v in videos], ["299", "137", "248", "18"])
        self.assertEqual([a.id for a in audio], ["140"])
        self.assertEqual(exact_selector(videos[1], audio[0]), 'best*[format_id="137"]+best*[format_id="140"]')
        self.assertEqual(exact_selector(videos[-1], audio[0]), 'best*[format_id="18"]')

    def test_protocol_and_url_validation(self):
        self.assertTrue(valid_url("https://vkvideo.ru/video-1_2"))
        for value in ("file:///C:/cookies.txt", "--exec calc", "https://", "https://x/\n--exec", "http://["):
            self.assertFalse(valid_url(value))
        self.assertEqual(parse_event('VD_PROGRESS:{"downloaded_bytes":10}'), ("progress", {"downloaded_bytes": 10}))
        self.assertEqual(parse_event('VD_FILE:"C:\\\\Видео\\\\ролик.mkv"')[0], "file")
        self.assertIsNone(parse_event("VD_PROGRESS:broken"))

    def test_generic_unknown_codecs_and_direct_audio_are_not_hidden(self):
        video, audio = available_formats({"formats": [
            {"format_id": "http-1", "ext": "mp4"},
            {"format_id": "audio-1", "ext": "m4a", "vcodec": "none"},
        ]})
        self.assertEqual([f.id for f in video], ["http-1"])
        self.assertTrue(video[0].has_audio)
        self.assertEqual([f.id for f in audio], ["audio-1"])


class FileAndUpdateTests(unittest.TestCase):
    def test_session_log_survives_close_and_is_cleared_only_on_next_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name in ("videodrop.log", "videodrop.log.1", "videodrop.log.2"):
                (folder / name).write_text("outdated error", "utf-8")
            other = folder / "videodrop.log.notes"
            other.write_text("keep", "utf-8")
            session = SessionLog(folder)
            try:
                self.assertEqual((folder / "videodrop.log").read_text("utf-8"), "")
                session.logger.error("current session error")
                session.handler.flush()
                self.assertIn("current session error", (folder / "videodrop.log").read_text("utf-8"))
                session.handler.maxBytes = 20
                session.logger.error("rotate this current session")
            finally:
                session.close()
            session.close()
            self.assertIn("rotate this current session", (folder / "videodrop.log").read_text("utf-8"))
            self.assertIn("current session error", (folder / "videodrop.log.1").read_text("utf-8"))
            next_session = SessionLog(folder)
            try:
                self.assertEqual((folder / "videodrop.log").read_text("utf-8"), "")
                self.assertFalse((folder / "videodrop.log.1").exists())
                self.assertFalse((folder / "videodrop.log.2").exists())
            finally:
                next_session.close()
            self.assertTrue((folder / "videodrop.log").exists())
            self.assertEqual(other.read_text("utf-8"), "keep")

    def test_duplicate_names_never_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = root / ".videodrop-test"
            stage.mkdir()
            (root / "Видео.mp4").write_bytes(b"existing")
            source = stage / "Видео.mp4"
            source.write_bytes(b"downloaded")
            target = publish_file(source, root)
            self.assertEqual(target.name, "Видео (2).mp4")
            self.assertEqual((root / "Видео.mp4").read_bytes(), b"existing")
            self.assertEqual(target.read_bytes(), b"downloaded")

    def test_bad_update_does_not_replace_working_engine(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"VIDEODROP_DATA_DIR": tmp}):
            path = runtime.engine_path()
            path.parent.mkdir()
            path.write_bytes(b"working engine")
            release = {"tag_name": "2099.01.01", "assets": [{"name": "yt-dlp.exe", "digest": "sha256:" + "0" * 64,
                "browser_download_url": "https://github.com/yt-dlp/yt-dlp/releases/download/2099.01.01/yt-dlp.exe"}]}
            with patch.object(runtime, "seed_engine"), patch.object(runtime, "engine_version", return_value="2025.01.01"), \
                    patch.object(runtime, "fetch", side_effect=[json.dumps(release).encode(), b"tampered"]):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    runtime.check_update(lambda _: None)
            self.assertEqual(path.read_bytes(), b"working engine")

    def test_checked_update_is_committed_with_backup(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"VIDEODROP_DATA_DIR": tmp}):
            path = runtime.engine_path()
            path.parent.mkdir()
            path.write_bytes(b"old")
            payload = b"new"
            release = {"tag_name": "2099.01.01", "assets": [{"name": "yt-dlp.exe", "digest": "sha256:" + hashlib.sha256(payload).hexdigest(),
                "browser_download_url": "https://github.com/yt-dlp/yt-dlp/releases/download/2099.01.01/yt-dlp.exe"}]}
            with patch.object(runtime, "seed_engine"), patch.object(runtime, "engine_version", side_effect=["2025.01.01", "2099.01.01"]), \
                    patch.object(runtime, "fetch", side_effect=[json.dumps(release).encode(), payload]):
                runtime.check_update(lambda _: None)
            self.assertEqual(path.read_bytes(), payload)
            self.assertEqual(path.with_suffix(".previous.exe").read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()
