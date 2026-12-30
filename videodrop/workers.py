from collections import deque
import json
import logging
import os
from pathlib import Path
import re
import shutil
import tempfile
import threading
import uuid

from PySide6.QtCore import QThread, Signal

from .formats import FILE_TEMPLATE, POST_TEMPLATE, PROGRESS_TEMPLATE, container_args, parse_event
from .process import ProcessTree
from .runtime import check_update, common_args, engine_path, engine_version, seed_engine

log = logging.getLogger("videodrop")


class CookieFileError(ValueError):
    pass


class DownloadAttemptError(RuntimeError):
    pass


def retry_without_cookies(error: Exception) -> bool:
    if isinstance(error, (CookieFileError, TimeoutError)):
        return True
    if not isinstance(error, DownloadAttemptError):
        return False
    detail = "\n".join(line for line in str(error).lower().splitlines() if not line.startswith("[debug]"))
    # Changing authentication cannot repair a local file or FFmpeg failure.
    return not any(text in detail for text in ("postprocessing:", "conversion failed", "no space",
        "disk full", "errno 28", "winerror 112", "permission denied", "winerror 5"))


class UpdateWorker(QThread):
    status = Signal(str)
    result = Signal(bool, str)

    def run(self):
        try:
            self.result.emit(True, check_update(self.status.emit))
        except Exception as exc:
            log.warning("Update failed: %s", exc)
            try:
                seed_engine()
                version = engine_version()
                self.result.emit(True, f"{version} · обновление недоступно, используем рабочую версию")
            except Exception as seed_error:
                self.result.emit(False, str(seed_error))


def publish_file(source: Path, destination: Path) -> Path:
    """Same-volume no-overwrite publication. Never touch unrelated files."""
    for index in range(1, 10000):
        name = source.name if index == 1 else f"{source.stem} ({index}){source.suffix}"
        target = destination / name
        try:
            if os.name == "nt":
                # Windows rename fails if target exists; same filesystem as staging.
                source.rename(target)
            else:
                os.link(source, target)
                source.unlink()
            return target
        except FileExistsError:
            continue
    raise FileExistsError("Слишком много файлов с одинаковым названием")


class VideoWorker(QThread):
    progress_event = Signal(str, object)
    result = Signal(object)

    def __init__(self, url: str, *, selector: str | None = None, destination: str = "", cookies_path: str = "",
                 output_container: str = "auto"):
        super().__init__()
        self.url, self.selector, self.destination = url, selector, destination
        self.cookies_path = cookies_path
        self.output_container = output_container
        self.cancelled = threading.Event()
        self.timed_out = False
        self.tree = ProcessTree()
        self.stage = None
        self.timer = None
        self.cookie_copy = None

    def cancel(self):
        self.cancelled.set()
        self.tree.kill()

    def timeout(self):
        self.timed_out = True
        self.tree.kill()

    def run(self):
        cookie_error = None
        attempts = [True, False] if self.cookies_path else [False]
        for use_cookies in attempts:
            try:
                result = self._attempt(use_cookies)
            except Exception as exc:
                if self.cancelled.is_set():
                    self.result.emit({"cancelled": True})
                    return
                detail = re.sub(r"(https?://[^\s?]+)\?[^\s]+", r"\1?[скрыто]", str(exc))
                if use_cookies and retry_without_cookies(exc):
                    cookie_error = detail
                    log.warning("Попытка с cookies не удалась; повторяем без cookies: %s", detail)
                    self.progress_event.emit("cookies_fallback", "С cookies не получилось · пробуем без них…")
                    continue
                log.error("Video operation failed (%s): %s", "с cookies" if use_cookies else "без cookies", detail)
                result = {"error": detail}
                if cookie_error:
                    result["cookie_error"] = cookie_error
            else:
                result["cookies_fallback"] = cookie_error is not None
                if cookie_error and not result.get("cancelled"):
                    log.info("Операция успешно выполнена без cookies после неудачной попытки с файлом")
            self.result.emit(result)
            return

    def _attempt(self, use_cookies: bool):
        # Each attempt owns a process tree, cookie copy and staging directory.
        # A failed authenticated attempt must not leak partial files into retry.
        self.tree = ProcessTree()
        self.stage = self.timer = self.cookie_copy = None
        self.timed_out = False
        lines = deque(maxlen=200)
        final = None
        try:
            if self.cancelled.is_set():
                return {"cancelled": True}
            command = common_args()
            if use_cookies:
                source = Path(self.cookies_path)
                if not source.is_file():
                    raise CookieFileError("Файл cookies не найден. Выберите его заново или отключите cookies.")
                # The downloader writes its cookie jar on exit. Each operation
                # gets its own private copy; the user's export stays untouched.
                self.cookie_copy = tempfile.TemporaryDirectory(prefix="videodrop-cookies-")
                copied = Path(self.cookie_copy.name) / "cookies.txt"
                try:
                    shutil.copyfile(source, copied)
                    with copied.open("r", encoding="utf-8-sig") as file:
                        header = file.readline(256).strip()
                except (OSError, UnicodeError) as exc:
                    raise CookieFileError("Не удалось прочитать файл cookies. Выберите его заново или отключите cookies.") from exc
                if header not in {"# Netscape HTTP Cookie File", "# HTTP Cookie File"}:
                    raise CookieFileError("Неверный формат cookies. Нужен файл cookies.txt в формате Netscape.")
                command += ["--cookies", str(copied)]
            if self.selector is None:
                command += ["--dump-single-json", "--skip-download"]
            else:
                destination = Path(self.destination)
                destination.mkdir(parents=True, exist_ok=True)
                self.stage = destination / (".videodrop-" + uuid.uuid4().hex)
                self.stage.mkdir()
                command += ["--verbose", "--no-simulate", "--newline", "--progress", "--progress-delta", "0.25",
                            "--abort-on-unavailable-fragments",
                            "--progress-template", PROGRESS_TEMPLATE, "--progress-template", POST_TEMPLATE,
                            "--print", FILE_TEMPLATE, "--format", self.selector,
                            *container_args(self.output_container), "--no-overwrites", "--windows-filenames",
                            "--trim-filenames", "170", "--paths", str(self.stage),
                            "--output", "%(title).120B [%(id)s].%(ext)s"]
            command += ["--", self.url]
            proc = self.tree.start(command)
            if self.cancelled.is_set():
                self.tree.kill()
            if self.selector is None:
                self.timer = threading.Timer(120, self.timeout)
                self.timer.daemon = True
                self.timer.start()
            info = None
            for raw in proc.stdout:
                line = raw.strip()
                if not line:
                    continue
                if self.selector is None and line.startswith("{"):
                    info = json.loads(line)
                    continue
                event = parse_event(line)
                if event:
                    kind, value = event
                    if kind == "file":
                        final = Path(value)
                    else:
                        self.progress_event.emit(kind, value)
                else:
                    # Verbose mode includes FFmpeg stderr on failure. Keep a
                    # bounded diagnostic tail, without signed URL query strings.
                    lines.append(re.sub(r"(https?://[^\s?]+)\?[^\s]+", r"\1?[скрыто]", line)[:4000])
            code = proc.wait()
            if self.timed_out:
                raise TimeoutError("Timeout: сайт не ответил за две минуты")
            if self.cancelled.is_set():
                return {"cancelled": True}
            elif code:
                raise DownloadAttemptError("\n".join(lines) or f"Компонент загрузки завершился с кодом {code}")
            elif self.selector is None:
                if not info or info.get("_type") in {"playlist", "multi_video"}:
                    raise RuntimeError("Нужна ссылка на отдельное видео, а не на плейлист или канал.")
                return {"info": info}
            else:
                if final is None or not final.is_file() or not final.resolve().is_relative_to(self.stage.resolve()):
                    raise RuntimeError("Компонент загрузки не сообщил путь к готовому файлу")
                if self.output_container != "auto" and final.suffix.lower() != "." + self.output_container:
                    raise RuntimeError("Итоговый файл не соответствует выбранному формату")
                # Serialize cancellation against commit. A finished file is never removed by cancel.
                with self.tree.lock:
                    if self.cancelled.is_set():
                        return {"cancelled": True}
                    else:
                        result = publish_file(final, Path(self.destination))
                        return {"path": str(result)}
        finally:
            if self.timer:
                self.timer.cancel()
                self.timer.join()
            self.tree.kill()
            self.tree.close()
            if self.tree.proc and self.tree.proc.stdout:
                self.tree.proc.stdout.close()
            if self.stage:
                # Only the random directory created by this worker is owned by us.
                try:
                    shutil.rmtree(self.stage)
                except OSError as exc:
                    log.warning("Could not clean staging directory %s: %s", self.stage, exc)
            if self.cookie_copy:
                try:
                    self.cookie_copy.cleanup()
                except OSError as exc:
                    log.warning("Could not clean temporary cookie copy: %s", exc)
