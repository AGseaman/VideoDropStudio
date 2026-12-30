"""Code-drawn icon matching the window; no external artwork."""
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QFontDatabase
from videodrop.app import app_icon


def make_icon():
    app = QApplication.instance() or QApplication([])
    QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"))
    pixmap = app_icon().pixmap(64, 64)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    pixmap.save(buffer, "PNG")
    payload = bytes(buffer.data())
    header = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", 64, 64, 0, 0, 1, 32, len(payload), 22)
    target = ROOT / "build" / "videodrop.ico"
    target.parent.mkdir(exist_ok=True)
    target.write_bytes(header + entry + payload)
    return target


if __name__ == "__main__":
    print(make_icon())
