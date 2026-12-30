"""Check the guide UI and file-picker handoff without browser/network actions."""
import os
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["VIDEODROP_DATA_DIR"] = str(ROOT / ".smoke" / "help-state")

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QLabel
from videodrop.app import MainWindow
from videodrop.cookies_help import CookiesHelpDialog, EXTENSION_URL
from videodrop.style import STYLE


def main():
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"))
    with patch.object(MainWindow, "start_update", lambda self: setattr(self, "updater", None)):
        window = MainWindow()
    window.show()
    window.fit_to_screen()
    assert window.instructions_button.isVisible()
    assert not window.cookies_panel.isVisible()
    window.cookies_toggle.click()
    app.processEvents()
    assert window.cookies_instructions_button.isVisible()
    window.cookies_instructions_button.click()
    app.processEvents()
    guide = window.cookies_help
    assert guide.isVisible() and not guide.isModal()
    assert not guide.illustration.isNull()
    assert len([x for x in guide.findChildren(QLabel) if x.objectName() == "guideNumber"]) == 6
    assert guide.screen().availableGeometry().contains(guide.frameGeometry())
    all_text = "\n".join(x.text() for x in guide.findChildren(QLabel))
    assert "можно вернуться в любой момент" not in all_text
    assert all(term in all_text for term in ("Netscape", "Export All Cookies", "Установить расширение"))
    with patch("videodrop.cookies_help.QDesktopServices.openUrl", return_value=True) as open_url:
        guide.store_button.click()
        assert open_url.call_args.args[0].toString() == EXTENSION_URL
    clipboard_before = app.clipboard().text()
    guide.copy_button.click()
    assert app.clipboard().text() == EXTENSION_URL
    app.clipboard().setText(clipboard_before)
    guide.grab().save(str(ROOT / ".smoke" / "cookies-help-top.png"))
    guide.scroll.ensureWidgetVisible(guide.export_image, 0, 30)
    app.processEvents()
    guide.grab().save(str(ROOT / ".smoke" / "cookies-help-export.png"))
    guide.resize(520, 500)
    app.processEvents()
    assert guide.scroll.horizontalScrollBar().maximum() == 0
    assert guide.rect().contains(guide.choose_button.geometry())
    guide.scroll.ensureWidgetVisible(guide.export_image, 0, 30)
    app.processEvents()
    guide.grab().save(str(ROOT / ".smoke" / "cookies-help-narrow.png"))
    cookie = ROOT / ".smoke" / "help-state" / "example-cookies.txt"
    cookie.parent.mkdir(parents=True, exist_ok=True)
    cookie.write_text("# Netscape HTTP Cookie File\n", "utf-8")
    with patch("videodrop.app.QFileDialog.getOpenFileName", return_value=(str(cookie), "")):
        guide.choose_button.click()
    app.processEvents()
    assert not guide.isVisible()
    assert window.cookies_panel.isVisible() and window.active_cookies() == str(cookie)
    window.cookies_instructions_button.click()
    app.processEvents()
    assert window.cookies_help is guide and len(window.findChildren(CookiesHelpDialog)) == 1
    guide.reject()
    window.close()
    app.processEvents()
    print("PASS: guide opens/reopens, links and copy work, no horizontal clipping, picker connects selected file")


if __name__ == "__main__":
    main()
