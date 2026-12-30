"""Offline UI regression: compact rows, narrow windows and preserved task settings."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["VIDEODROP_DATA_DIR"] = str(ROOT / ".smoke" / "layout-state")

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from videodrop.app import MainWindow, VideoCard
from videodrop.style import STYLE
from videodrop import runtime


def main():
    app = QApplication([])
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"))
    out = ROOT / ".smoke"
    out.mkdir(exist_ok=True)
    with patch.dict(os.environ, {"LOCALAPPDATA": str(out / "isolated-appdata")}):
        os.environ.pop("VIDEODROP_DATA_DIR", None)
        assert runtime.data_dir() == out / "isolated-appdata" / "VideoDropStudio"
    with patch.object(MainWindow, "start_update", lambda self: setattr(self, "updater", None)):
        window = MainWindow()
    window.folder.setText("C:/Users/User/Downloads")
    window.set_engine_status("Компонент загрузки готов · 2026.10.14")
    window.show()
    window.resize(1280, 860)
    app.processEvents()
    window.grab().save(str(out / "redesign-empty.png"))
    titles = ["Исландия — путешествие к краю земли", "Архитектура тишины / документальный фильм",
              "Музыка для работы · live session", "Очень длинное название видео " * 10]
    for i, title in enumerate(titles):
        card = VideoCard(window, "https://youtube.com/watch?v=layout" if i % 2 == 0 else "https://vkvideo.ru/video-layout")
        window.cards.append(card)
        window.card_layout.insertWidget(window.card_layout.count() - 1, card)
        card.on_result({"info": {"title": title, "formats": [
            {"format_id": "v1", "height": 2160, "fps": 60, "vcodec": "vp9", "acodec": "none", "ext": "webm", "filesize": 480000000},
            {"format_id": "v2", "height": 1080, "fps": 30, "vcodec": "avc1", "acodec": "mp4a", "ext": "mp4"},
            {"format_id": "a1", "vcodec": "none", "acodec": "opus", "ext": "webm", "abr": 160}]}})
    window.empty.hide()
    window.schedule()
    app.processEvents()
    for card in window.cards:
        assert card.height() <= 150, card.height()
        assert card.title.toolTip() == card.title.text()
        assert not card.advanced.isVisible()
    card = window.cards[0]
    QTest.mouseClick(card.settings_button, Qt.MouseButton.LeftButton)
    app.processEvents()
    assert card.audio.isVisible() and card.container.isVisible() and card.folder.isVisible()
    card.container.setCurrentIndex(card.container.findData("mkv"))
    card.folder.setText("C:/VideoDrop/custom")
    selection = (card.quality.currentData(), card.audio.currentData())
    QTest.mouseClick(card.settings_button, Qt.MouseButton.LeftButton)
    QTest.mouseClick(card.settings_button, Qt.MouseButton.LeftButton)
    assert card.container.currentData() == "mkv" and card.folder.text() == "C:/VideoDrop/custom"
    assert selection == (card.quality.currentData(), card.audio.currentData())
    card.mode.setCurrentIndex(1)
    app.processEvents()
    assert not card.audio.isVisible() and not card.container.isVisible()
    assert card.action.isEnabled()
    card.mode.setCurrentIndex(0)
    app.processEvents()
    window.scroll.verticalScrollBar().setValue(0)
    window.grab().save(str(out / "redesign-settings.png"))
    QTest.mouseClick(card.settings_button, Qt.MouseButton.LeftButton)
    window.cards[1].on_result({"path": "C:/VideoDrop/Архитектура тишины.mp4"})
    window.cards[2].phase = "downloading"
    window.cards[2].set_editable(False)
    window.cards[2].action.setEnabled(False)
    window.cards[2].cancel_button.show()
    window.cards[2].on_event("progress", {"downloaded_bytes": 84000000, "total_bytes": 200000000, "speed": 4000000, "eta": 29})
    window.cards[2].worker = SimpleNamespace(selector="preview")
    window.schedule()
    app.processEvents()
    window.grab().save(str(out / "redesign-queue.png"))
    QTest.mouseClick(window.nav_buttons["done"], Qt.MouseButton.LeftButton)
    app.processEvents()
    assert [c for c in window.cards if c.isVisible()] == [window.cards[1]]
    assert not window.download_all_button.isEnabled()
    window.grab().save(str(out / "studio-completed.png"))
    QTest.mouseClick(window.nav_buttons["active"], Qt.MouseButton.LeftButton)
    app.processEvents()
    assert [c for c in window.cards if c.isVisible()] == [window.cards[2]]
    assert window.cards[2].worker is not None
    QTest.mouseClick(window.nav_buttons["all"], Qt.MouseButton.LeftButton)
    window.search.setText("ИСЛАНДИЯ")
    app.processEvents()
    assert [c for c in window.cards if c.isVisible()] == [window.cards[0]]
    with patch.object(window.cards[0], "act") as visible_act, patch.object(window.cards[3], "act") as hidden_act:
        window.download_all_button.click()
        visible_act.assert_called_once()
        hidden_act.assert_not_called()
    window.search.setText("неизвестное название")
    app.processEvents()
    assert window.empty.isVisible() and all(c.isHidden() for c in window.cards)
    assert window.cards[2].worker is not None
    window.search.clear()
    window.set_filter("all")
    window.resize(680, 560)
    app.processEvents()
    assert window.width() == 680, window.width()
    assert window.sidebar.width() == 66 and window.brand_text.isHidden()
    assert window.scroll.horizontalScrollBar().maximum() == 0
    window.grab().save(str(out / "redesign-narrow.png"))
    QTest.mouseClick(card.settings_button, Qt.MouseButton.LeftButton)
    app.processEvents()
    assert window.scroll.horizontalScrollBar().maximum() == 0
    for control in (card.mode, card.quality, card.settings_button, card.action, card.folder_button):
        assert card.rect().contains(control.mapTo(card, control.rect().bottomRight())), control.text()
    window.cookies_toggle.click()
    app.processEvents()
    assert window.cookies_panel.isVisible()
    assert window.width() == 680 and window.height() == 560
    window.grab().save(str(out / "redesign-narrow-settings.png"))
    window.cookies_dialog.close()
    assert not window.cookies_toggle.isChecked()
    window.cards[2].phase = "cancelled"
    window.cards[2].worker = None
    window.cookies_toggle.click()
    app.processEvents()
    window.close()
    app.processEvents()
    assert not window.cookies_dialog.isVisible()
    print("PASS: compact rows, responsive sidebar, isolated state, filters/search, visible batch download, audio/settings and cookie dialog")


if __name__ == "__main__":
    main()
