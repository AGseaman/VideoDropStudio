"""Only the current app session owns the log; call after the instance lock."""
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


class SessionLog:
    def __init__(self, folder: Path):
        self.folder = folder
        self.closed = False
        self._clear()
        self.handler = RotatingFileHandler(folder / "videodrop.log", maxBytes=2_000_000,
                                          backupCount=2, encoding="utf-8")
        self.handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
        self.logger = logging.getLogger("videodrop")
        self.logger.addHandler(self.handler)
        self.logger.setLevel(logging.INFO)

    def _clear(self):
        # Exact names only: other user files in this directory are not log files.
        for name in ("videodrop.log", "videodrop.log.1", "videodrop.log.2"):
            path = self.folder / name
            try:
                path.unlink(missing_ok=True)
            except OSError:
                # A reader can forbid deletion while still allowing truncation.
                path.write_text("", encoding="utf-8")

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.logger.removeHandler(self.handler)
        self.handler.close()
