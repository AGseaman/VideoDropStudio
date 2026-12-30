"""Real Qt wheel, popup size, scrolling and selection checks, without network."""
import os
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["VIDEODROP_DATA_DIR"] = str(ROOT / ".smoke" / "dropdown-state")

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QFontDatabase, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from videodrop.app import MainWindow, VideoCard
from videodrop.dropdown import Dropdown
from videodrop.style import STYLE


def wheel(app, widget, delta=-120):
    point = widget.rect().center()
    event = QWheelEvent(QPointF(point), QPointF(widget.mapToGlobal(point)), QPoint(), QPoint(0, delta),
        Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    app.sendEvent(widget, event)
    app.processEvents()


def main():
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"))
    with patch.object(MainWindow, "start_update", lambda self: setattr(self, "updater", None)):
        window = MainWindow()
    window.show()
    window.fit_to_screen()
    card = VideoCard(window, "https://youtube.com/watch?v=example")
    window.cards.append(card)
    window.card_layout.insertWidget(window.card_layout.count() - 1, card)
    window.empty.hide()
    card.on_result({"info": {"title": "Тест длинных списков", "formats": [
        {"format_id": f"v{i}", "height": 2160 - i * 20, "fps": 60, "vcodec": "vp09.02.51",
         "acodec": "none", "ext": "webm"} for i in range(60)] + [
        {"format_id": f"a{i}", "vcodec": "none", "acodec": "opus", "abr": 160 - i,
         "ext": "webm"} for i in range(30)]}})
    card.settings_button.click()
    app.processEvents()
    for combo in (card.mode, card.quality, card.audio, card.container):
        assert isinstance(combo, Dropdown)
        combo.setFocus()
        selected = combo.currentIndex()
        wheel(app, combo)
        assert combo.currentIndex() == selected, "Closed dropdown changed from wheel"
        window.scroll.ensureWidgetVisible(combo)
        app.processEvents()
        combo.showPopup()
        app.processEvents()
        popup = combo.view().window()
        assert popup.height() <= 320, (combo.accessibleName(), popup.height())
        assert popup.width() <= combo.width() + 30, (popup.width(), combo.width())
        assert combo.screen().availableGeometry().contains(popup.frameGeometry())
        if combo is card.quality or combo is card.audio:
            bar = combo.view().verticalScrollBar()
            assert bar.isVisible() and bar.maximum() > 0
            before = bar.value()
            wheel(app, combo.view().viewport(), -480)
            assert bar.value() > before, "Open dropdown does not scroll"
            assert combo.currentIndex() == selected, "Scrolling popup should not commit a choice"
            if combo is card.quality:
                popup.grab().save(str(ROOT / ".smoke" / "compact-dropdown.png"))
            last = combo.model().index(combo.count() - 1, 0)
            combo.view().scrollTo(last)
            app.processEvents()
            QTest.mouseClick(combo.view().viewport(), Qt.MouseButton.LeftButton,
                             Qt.KeyboardModifier.NoModifier, combo.view().visualRect(last).center())
            app.processEvents()
            assert combo.currentIndex() == combo.count() - 1, "Last option is unreachable"
            assert not combo.view().isVisible()
        else:
            combo.hidePopup()
    window.close()
    app.processEvents()
    print("PASS: all four dropdowns stay compact; closed wheel is ignored; open wheel and last-item selection work")


if __name__ == "__main__":
    main()
