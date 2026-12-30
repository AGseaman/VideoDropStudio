"""Check the app guide, separate cookie-help routes and usable narrow layout."""
import os
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["VIDEODROP_DATA_DIR"] = str(ROOT / ".smoke" / "app-guide-state")

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QFrame, QLabel
from videodrop.app import MainWindow
from videodrop.app_help import AppHelpDialog
from videodrop.style import STYLE
from videodrop.visuals import StudioArtwork


def main():
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"))
    (ROOT / ".smoke").mkdir(exist_ok=True)
    with patch.object(MainWindow, "start_update", lambda self: setattr(self, "updater", None)):
        window = MainWindow()
    window.show()
    window.instructions_button.click()
    app.processEvents()
    guide = window.app_help
    assert guide.isVisible() and not guide.isModal()
    assert not hasattr(window, "cookies_help"), "Sidebar should open the general guide"
    assert len(guide.findChildren(QFrame, "helpStep")) == 3
    all_text = "\n".join(item.text() for item in guide.findChildren(QLabel))
    assert all(word in all_text for word in ("Добавьте ссылку", "Выберите качество", "Скачайте и откройте",
                                             "Только звук", "Скачать все", "Отменить", "Очередь"))
    assert "Установите расширение" not in all_text
    assert guide.screen().availableGeometry().contains(guide.frameGeometry())
    assert guide.scroll.horizontalScrollBar().maximum() == 0
    guide.grab().save(str(ROOT / ".smoke" / "app-help.png"))
    guide.close_button.click()
    assert not guide.isVisible()
    window.instructions_button.click()
    app.processEvents()
    assert window.app_help is guide and len(window.findChildren(AppHelpDialog)) == 1
    guide.resize(480, 400)
    app.processEvents()
    assert guide.scroll.horizontalScrollBar().maximum() == 0
    assert guide.rect().contains(guide.close_button.geometry())
    assert guide.rect().contains(guide.cookies_button.geometry())
    guide.scroll.verticalScrollBar().setValue(guide.scroll.verticalScrollBar().maximum())
    app.processEvents()
    guide.grab().save(str(ROOT / ".smoke" / "app-help-narrow.png"))
    guide.cookies_button.click()
    app.processEvents()
    assert not guide.isVisible() and window.cookies_help.isVisible()
    cookie_guide = window.cookies_help
    cookie_guide.reject()
    window.cookies_toggle.click()
    window.cookies_instructions_button.click()
    app.processEvents()
    assert window.cookies_help is cookie_guide and cookie_guide.isVisible()
    window.instructions_button.click()
    app.processEvents()
    window.close()
    app.processEvents()
    assert not guide.isVisible() and not cookie_guide.isVisible() and not window.cookies_dialog.isVisible()

    artwork = StudioArtwork()
    artwork.resize(200, 196)
    artwork.show()
    app.processEvents()
    artwork.grab().save(str(ROOT / ".smoke" / "artwork-spacing.png"))
    artwork.close()
    print("PASS: three-step app guide, reopen, cookie-guide links, narrow scrolling/footer and window cleanup")


if __name__ == "__main__":
    main()
