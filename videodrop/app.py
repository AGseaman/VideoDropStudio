import logging
import json
import os
from pathlib import Path
import sys
import re

from PySide6.QtCore import QLockFile, QSize, QStandardPaths, Qt, QTimer, QUrl
from PySide6.QtGui import QCursor, QDesktopServices, QFont, QFontDatabase, QIcon, QPainter, QPen, QPixmap, QColor
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFileDialog, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QProgressBar,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from .formats import (OUTPUT_CONTAINERS, available_formats, codec_name, container_support, display_text,
                      exact_selector, friendly_error, size_text, valid_url)
from .runtime import data_dir, load_settings, save_settings
from .style import STYLE
from .session_log import SessionLog
from .workers import UpdateWorker, VideoWorker
from .cookies_help import CookiesHelpDialog
from .app_help import AppHelpDialog
from .dropdown import Dropdown
from .visuals import ui_icon
from .studio_shell import build_shell


def label(text="", name="", wrap=False):
    widget = QLabel(text)
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setObjectName(name)
    widget.setWordWrap(wrap)
    return widget


def button(text, callback, primary=False):
    widget = QPushButton(text)
    if primary:
        widget.setObjectName("primary")
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.clicked.connect(callback)
    return widget


def app_icon():
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor("#ded6f4"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(1, 1, 62, 62, 16, 16)
    painter.setPen(QColor("#3e3552"))
    painter.setFont(QFont("Segoe UI", 32, QFont.Weight.Bold))
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "↓")
    painter.end()
    return QIcon(pixmap)


def disclosure_icon(expanded=False):
    pixmap = QPixmap(32, 32)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(QColor("#777080"), 1.4))
    edge, middle = (9, 5) if expanded else (6, 10)
    painter.drawLine(4, edge, 8, middle)
    painter.drawLine(8, middle, 12, edge)
    painter.end()
    return QIcon(pixmap)


class ElidedLabel(QLabel):
    """Keep the complete title accessible without letting it grow a queue row."""
    def __init__(self, text, name):
        super().__init__(text)
        self.setObjectName(name)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(24)
        self.setToolTip(text)

    def setText(self, text):
        super().setText(text)
        self.setToolTip(text)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setFont(self.font())
        painter.setPen(self.palette().color(self.foregroundRole()))
        painter.drawText(self.contentsRect(), Qt.AlignmentFlag.AlignVCenter,
                         self.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, self.width()))


class VideoCard(QFrame):
    def __init__(self, window, url):
        super().__init__()
        self.window, self.url = window, url
        self.phase = "pending_analysis"
        self.worker = None
        self.remove_requested = False
        self.error_detail = ""
        self.output = ""
        self.cookies_fallback = False
        self.videos, self.audios = [], []
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(6)
        top = QHBoxLayout()
        self.source = label("YT" if "youtu" in url.lower() else "VK" if "vk" in url.lower() else "↗", "sourceMark")
        self.source.setToolTip(url)
        self.source.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.source.setFixedSize(26, 26)
        top.addWidget(self.source)
        self.title = ElidedLabel("Получаем информацию о видео…", "videoTitle")
        top.addWidget(self.title, 1)
        self.state_badge = label("Подготовка", "stateBadge")
        top.addWidget(self.state_badge)
        self.remove_button = button("×", self.remove)
        self.remove_button.setToolTip("Убрать из списка")
        self.remove_button.setObjectName("iconButton")
        self.remove_button.setAccessibleName("Убрать видео")
        self.remove_button.setFixedSize(28, 28)
        top.addWidget(self.remove_button)
        layout.addLayout(top)
        form = QHBoxLayout()
        self.mode = Dropdown()
        self.mode.addItem("Видео", "video")
        self.mode.addItem("Только звук", "audio")
        self.mode.setFixedWidth(106)
        self.mode.setAccessibleName("Режим загрузки")
        self.mode.currentIndexChanged.connect(self.populate_formats)
        form.addWidget(self.mode)
        self.quality = Dropdown()
        self.quality.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.quality.setMinimumWidth(100)
        self.quality.setMinimumContentsLength(8)
        self.quality.setAccessibleName("Качество видео")
        self.quality.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.quality.currentIndexChanged.connect(self.format_changed)
        form.addWidget(self.quality, 1)
        self.settings_button = button("", self.toggle_settings)
        self.settings_button.setFixedWidth(34)
        self.settings_button.setAccessibleName("Настройки видео")
        self.settings_button.setIcon(ui_icon("settings"))
        self.settings_button.setCheckable(True)
        self.settings_button.setObjectName("settingsButton")
        self.settings_button.setToolTip("Звуковая дорожка, формат файла и папка сохранения")
        form.addWidget(self.settings_button)
        self.action = button("↓ Скачать", self.act, True)
        self.action.setMinimumWidth(84)
        self.action.setEnabled(False)
        form.addWidget(self.action)
        layout.addLayout(form)
        self.advanced = QFrame()
        self.advanced.setObjectName("advancedPanel")
        advanced_layout = QVBoxLayout(self.advanced)
        advanced_layout.setContentsMargins(12, 12, 12, 12)
        advanced_layout.setSpacing(8)
        audio_row = QHBoxLayout()
        self.audio_label = label("Добавить звук", "muted")
        self.audio_label.setToolTip("Выберите дорожку, которая добавится к видео без встроенного звука")
        self.audio = Dropdown()
        self.audio.setAccessibleName("Звуковая дорожка")
        self.audio.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.audio.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        audio_row.addWidget(self.audio_label)
        audio_row.addWidget(self.audio, 1)
        advanced_layout.addLayout(audio_row)
        self.track_hint = label("", "muted", True)
        advanced_layout.addWidget(self.track_hint)
        output_row = QHBoxLayout()
        self.container_label = label("Итоговый файл", "muted")
        self.container = Dropdown()
        self.container.setAccessibleName("Формат итогового видеофайла")
        self.container.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        for value, text in OUTPUT_CONTAINERS:
            self.container.addItem(text, value)
            self.container.setItemData(self.container.count() - 1, text, Qt.ItemDataRole.ToolTipRole)
        output_row.addWidget(self.container_label)
        output_row.addWidget(self.container, 1)
        advanced_layout.addLayout(output_row)
        self.format_hint = label("", "muted", True)
        advanced_layout.addWidget(self.format_hint)
        self.container.currentIndexChanged.connect(self.format_changed)
        self.audio.currentIndexChanged.connect(self.format_changed)
        directory = QHBoxLayout()
        directory.addWidget(label("Папка:", "muted"))
        self.folder = QLineEdit(window.folder.text())
        self.folder.setAccessibleName("Папка для этого видео")
        self.folder.textChanged.connect(self.update_settings_tooltip)
        self.folder_button = button("Выбрать…", self.choose_folder)
        directory.addWidget(self.folder, 1)
        directory.addWidget(self.folder_button)
        advanced_layout.addLayout(directory)
        layout.addWidget(self.advanced)
        self.advanced.hide()
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setAccessibleName("Прогресс загрузки")
        self.progress.setRange(0, 0)
        footer = QHBoxLayout()
        self.status = label("Ожидает получения информации", "status", True)
        footer.addWidget(self.status, 1)
        self.details = button("Подробности", self.show_error)
        self.details.setObjectName("quietButton")
        self.details.hide()
        footer.addWidget(self.details)
        self.cancel_button = button("Отменить", self.cancel)
        self.cancel_button.setObjectName("quietButton")
        footer.addWidget(self.cancel_button)
        self.open_button = button("Открыть папку", self.open_folder)
        self.open_button.setObjectName("quietButton")
        self.open_button.hide()
        footer.addWidget(self.open_button)
        layout.addLayout(footer)
        layout.addWidget(self.progress)
        self.set_editable(False)

    def toggle_settings(self):
        expanded = self.settings_button.isChecked()
        self.advanced.setVisible(expanded)
        self.settings_button.setIcon(ui_icon("settings", "#7359c6" if expanded else "#777b89"))

    def update_settings_tooltip(self):
        self.settings_button.setToolTip(self.track_hint.text() + "\n" + self.format_hint.text()
                                       + "\nПапка: " + self.folder.text())

    def set_editable(self, enabled):
        for widget in (self.mode, self.quality, self.container, self.folder, self.folder_button):
            widget.setEnabled(enabled)
        self.audio.setEnabled(enabled and self.needs_audio())

    def needs_audio(self):
        selected = self.quality.currentData()
        return bool(selected and not selected.has_audio and self.audios)

    def populate_formats(self):
        self.quality.blockSignals(True)
        self.quality.clear()
        choices = self.videos if self.mode.currentData() == "video" else self.audios
        for choice in choices:
            self.quality.addItem(choice.label, choice)
            self.quality.setItemData(self.quality.count() - 1, choice.details, Qt.ItemDataRole.ToolTipRole)
        self.quality.blockSignals(False)
        self.format_changed()

    def format_changed(self):
        needed = self.needs_audio()
        self.audio.setEnabled(self.phase == "ready" and needed)
        self.audio.setVisible(needed)
        self.audio_label.setVisible(needed)
        selected = self.quality.currentData()
        is_video = self.mode.currentData() == "video"
        self.container.setVisible(is_video)
        self.container_label.setVisible(is_video)
        if selected is None:
            self.track_hint.setText("")
        elif not is_video:
            self.track_hint.setText("Сохраним только выбранную звуковую дорожку, без видео.")
        elif needed:
            self.track_hint.setText("Видеодорожка без звука. Выбранная звуковая дорожка будет добавлена в один итоговый файл.")
        elif selected.has_audio:
            self.track_hint.setText("В этом варианте звук уже встроен. Отдельная звуковая дорожка не нужна.")
        else:
            self.track_hint.setText("Для этой видеодорожки нет доступного звука. Итоговый файл будет без звука.")
        chosen_audio = self.audio.currentData() if needed else None
        self.quality.setToolTip(selected.details if selected else "")
        self.audio.setToolTip(chosen_audio.details if chosen_audio else "")
        for index, (container, text) in enumerate(OUTPUT_CONTAINERS):
            supported = container_support(container, selected, chosen_audio)
            suffix = " — недоступен для выбранных дорожек" if supported is False else " — кодеки неизвестны" if supported is None else ""
            self.container.setItemText(index, text + suffix)
            self.container.setItemData(index, text + suffix, Qt.ItemDataRole.ToolTipRole)
            self.container.model().item(index).setEnabled(supported is not False)
        result_format = self.container.currentData()
        supported = container_support(result_format, selected, chosen_audio) if is_video else True
        if not selected:
            hint = "Выберите доступный вариант качества."
        elif not is_video:
            hint = f"Результат: {(selected.ext or 'исходный формат').upper()} · без перекодирования и потери качества."
        elif supported is False:
            hint = "WebM не поддерживает выбранные кодеки. Выберите другой формат файла или другие дорожки."
        else:
            target = ("mkv" if needed else selected.ext) if result_format == "auto" else result_format
            hint = f"Результат: {(target or 'исходный формат').upper()} · без перекодирования и потери качества."
            if result_format == "mp4":
                vc = codec_name(selected.vcodec)
                ac = codec_name(chosen_audio.acodec if chosen_audio else selected.acodec)
                if vc != "H.264" or (ac != "AAC" and (selected.has_audio or chosen_audio)):
                    if any(codec_name(v.vcodec) == "H.264" for v in self.videos) and any(
                            codec_name(a.acodec) == "AAC" for a in self.audios):
                        hint += " Для большей совместимости: H.264 в списке видео, AAC в «Добавить звук»."
                    else:
                        hint += " Для выбранных дорожек нужен проигрыватель с поддержкой этих кодеков."
            if supported is None:
                hint += " Кодеки неизвестны — совместимость проверится при сохранении."
        self.format_hint.setText(hint)
        self.update_settings_tooltip()
        self.action.setEnabled(self.phase == "ready" and selected is not None and supported is not False)

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Куда сохранить это видео", self.folder.text())
        if folder:
            self.folder.setText(folder)

    def act(self):
        if self.phase == "ready":
            if self.mode.currentData() == "video" and container_support(self.container.currentData(),
                    self.quality.currentData(), self.audio.currentData() if self.needs_audio() else None) is False:
                return
            if not self.folder.text().strip():
                QMessageBox.information(self, "Папка сохранения", "Выберите папку для этого видео.")
                return
            self.phase = "queued"
            self.set_editable(False)
            self.action.setEnabled(False)
            self.cancel_button.show()
            self.cancel_button.setEnabled(True)
            self.status.setText("В очереди · ждёт начала загрузки")
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
        elif self.phase in {"error", "cancelled", "done"}:
            self.phase = "pending_analysis"
            self.set_editable(False)
            self.error_detail = ""
            self.details.hide()
            self.open_button.hide()
            self.action.setEnabled(False)
            self.cancel_button.show()
            self.cancel_button.setEnabled(True)
            self.progress.setRange(0, 0)
            self.status.setText("Обновляем информацию о видео…")
        self.window.schedule()

    def start(self, analysis):
        self.cookies_fallback = False
        self.phase = "analyzing" if analysis else "downloading"
        self.progress.setRange(0, 0)
        self.status.setText("Получаем список качеств…" if analysis else "Подключаемся к сайту…")
        kwargs = {} if analysis else {"selector": exact_selector(self.quality.currentData(), self.audio.currentData()),
                                      "destination": self.folder.text().strip(),
                                      "output_container": self.container.currentData() if self.mode.currentData() == "video" else "auto"}
        kwargs["cookies_path"] = self.window.active_cookies()
        self.worker = VideoWorker(self.url, **kwargs)
        self.worker.progress_event.connect(self.on_event)
        self.worker.result.connect(self.on_result)
        self.worker.finished.connect(self.on_finished)
        self.worker.start()

    def on_event(self, kind, value):
        if self.phase == "cancelling":
            return
        if kind == "cookies_fallback":
            self.cookies_fallback = True
            self.progress.setRange(0, 0)
            self.status.setText(value)
        elif kind == "post":
            self.progress.setRange(0, 0)
            self.status.setText("Собираем итоговый файл · сохраняем выбранный формат…")
        elif kind == "progress":
            total = value.get("total_bytes") or value.get("total_bytes_estimate")
            downloaded = value.get("downloaded_bytes") or 0
            if total:
                percent = min(100, 100 * downloaded / total)
                self.progress.setRange(0, 1000)
                self.progress.setValue(int(percent * 10))
                approximate = "≈ " if not value.get("total_bytes") else ""
                text = f"{percent:.1f}% · {size_text(downloaded)} / {approximate}{size_text(total)}"
                if approximate:
                    text += " (оценка)"
            else:
                self.progress.setRange(0, 0)
                text = f"Получено {size_text(downloaded)}"
            if value.get("speed"):
                text += f" · {size_text(value['speed'])}/с"
            eta = value.get("eta")
            if isinstance(eta, (int, float)) and eta >= 0:
                minutes, seconds = divmod(int(eta), 60)
                text += f" · осталось {minutes}:{seconds:02d}"
            if value.get("status") == "finished":
                text = "Поток загружен · готовим следующий этап…"
            self.status.setText(("Без cookies · " if self.cookies_fallback else "") + "Текущий поток · " + text)

    def on_result(self, result):
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        if result.get("cancelled"):
            self.phase = "cancelled"
            self.status.setText("Отменено")
        elif "error" in result:
            self.phase = "error"
            self.error_detail = result["error"]
            self.status.setText(display_text(friendly_error(self.error_detail)))
            if result.get("cookie_error"):
                self.error_detail = "Попытка с cookies:\n" + result["cookie_error"] + "\n\nПопытка без cookies:\n" + result["error"]
            if "плейлист" in self.error_detail:
                self.status.setText(display_text(self.error_detail))
            self.details.show()
        elif "info" in result:
            info = result["info"]
            self.title.setText(str(info.get("title") or "Видео"))
            self.videos, self.audios = available_formats(info)
            self.audio.clear()
            for choice in self.audios:
                self.audio.addItem(choice.label, choice)
                self.audio.setItemData(self.audio.count() - 1, choice.details, Qt.ItemDataRole.ToolTipRole)
            self.phase = "ready"
            if not self.videos and self.audios:
                self.mode.setCurrentIndex(1)
            self.populate_formats()
            self.set_editable(True)
            self.status.setText(f"Готово к загрузке · вариантов видео: {len(self.videos)} · звука: {len(self.audios)}")
            if info.get("is_live"):
                self.status.setText("Прямой эфир · запись продолжается до окончания эфира или отмены")
            if not self.videos and not self.audios:
                self.status.setText("Нет доступных потоков без ограничений доступа.")
        elif "path" in result:
            self.phase = "done"
            self.output = result["path"]
            self.progress.setValue(100)
            self.status.setText("Скачано · " + Path(self.output).name)
            self.open_button.show()
        if result.get("cookies_fallback") and self.phase in {"ready", "done"}:
            self.status.setText(self.status.text() + " · без cookies")
        if self.phase in {"done", "error", "cancelled"}:
            self.action.setText("Заново" if self.phase == "done" else "Повторить")
            self.action.setEnabled(True)
            self.cancel_button.hide()
        elif self.phase == "ready":
            self.action.setText("↓ Скачать")
            self.cancel_button.hide()

    def on_finished(self):
        self.worker.deleteLater()
        self.worker = None
        if self.remove_requested:
            self.window.remove_card(self)
        self.window.schedule()

    def cancel(self):
        if self.worker:
            self.phase = "cancelling"
            self.status.setText("Отменяем · очищаем временные файлы…")
            self.cancel_button.setEnabled(False)
            self.worker.cancel()
        else:
            self.on_result({"cancelled": True})
            self.window.schedule()

    def remove(self):
        if self.worker:
            self.remove_requested = True
            self.cancel()
        else:
            self.window.remove_card(self)

    def show_error(self):
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Подробности ошибки")
        dialog.setText(self.status.text())
        dialog.setDetailedText(display_text(self.error_detail))
        dialog.exec()

    def open_folder(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self.output).parent)))


class MainWindow(QMainWindow):
    MAX_DOWNLOADS = 3

    def __init__(self):
        super().__init__()
        self.cards = []
        self.ready = False
        self.closing = False
        self.filter_key = "all"
        self.settings = load_settings()
        build_shell(self, label, button, app_icon)
        self.start_update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if not hasattr(self, "sidebar"):
            return
        compact = self.width() < 1100
        self.sidebar.setFixedWidth(66 if compact else 200)
        self.sidebar.layout().setContentsMargins(10 if compact else 16, 23, 10 if compact else 16, 16)
        for widget in (self.brand_text, self.studio_text, self.nav_heading, self.tools_heading):
            widget.setVisible(not compact)
        for control, title, icon in self.side_buttons:
            control.setText("" if compact else title)
        self.artwork.setVisible(self.width() >= 1050)
        self.hero_tag.setVisible(self.width() >= 900)
        self.metrics.setVisible(self.height() >= 720)
        self.content_layout.setContentsMargins(16 if compact else 28, 17, 12 if compact else 20, 6)
        self.summary.setVisible(self.width() >= 900)

    def set_filter(self, key):
        self.filter_key = key
        self.search.clear()
        names = {"all": "Все загрузки", "active": "В работе", "done": "Готовые"}
        self.queue_title.setText(names[key])
        self.page_title.setText({"all": "Обзор загрузок", "active": "Сейчас в работе", "done": "Сохранённые видео"}[key])
        for name, control in self.nav_buttons.items():
            control.setChecked(name == key)
            control.setIcon(ui_icon({"all": "grid", "active": "download", "done": "check"}[name],
                                    "#ffffff" if name == key else "#777b89"))
        self.apply_filter()

    def apply_filter(self, *_):
        query = self.search.text().strip().casefold()
        visible = 0
        for card in self.cards:
            matches_state = (self.filter_key == "all" or
                             self.filter_key == "done" and card.phase == "done" or
                             self.filter_key == "active" and card.phase in {
                                 "pending_analysis", "analyzing", "queued", "downloading", "cancelling"})
            matches_text = query in (card.title.text() + " " + card.url).casefold()
            show = matches_state and matches_text
            card.setVisible(show)
            visible += int(show)
        self.count_badge.setText(str(visible))
        self.download_all_button.setEnabled(any(not card.isHidden() and card.phase == "ready"
                                               and card.action.isEnabled() for card in self.cards))
        self.empty.setVisible(visible == 0)
        if not self.cards and self.filter_key == "all" and not query:
            self.empty_title.setText("Ваша коллекция начинается здесь")
            self.empty_hint.setText("Добавьте первую ссылку выше.\nYouTube, VK Видео и другие площадки.")
        else:
            self.empty_title.setText("Ничего не найдено" if query else "Здесь пока пусто")
            self.empty_hint.setText("Попробуйте другое название или ссылку." if query else
                                    "Готовые файлы появятся здесь после скачивания." if self.filter_key == "done" else
                                    "Активные загрузки появятся здесь после запуска." if self.filter_key == "active" else
                                    "Добавьте ссылку, чтобы начать загрузку.")

    def open_destination(self):
        folder = Path(self.folder.text().strip())
        if not folder.is_dir():
            QMessageBox.information(self, "Папка загрузок", "Папка ещё не существует. Она появится при первой загрузке, или выберите другую папку.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder.resolve())))

    def fit_to_screen(self):
        # Qt uses logical pixels: availableGeometry already accounts for Windows
        # scaling and excludes the taskbar. Include native window decorations.
        screen = QApplication.screenAt(QCursor.pos()) or self.screen()
        self.windowHandle().setScreen(screen)
        area = screen.availableGeometry().adjusted(16, 16, -16, -16)
        frame = self.frameGeometry()
        extra_width = frame.width() - self.width()
        extra_height = frame.height() - self.height()
        self.resize(min(1280, area.width() - extra_width),
                    min(860, area.height() - extra_height))
        frame = self.frameGeometry()
        frame.moveCenter(area.center())
        self.move(frame.topLeft())

    def choose_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Папка для новых загрузок", self.folder.text())
        if folder:
            self.folder.setText(folder)
            self.persist()

    def toggle_cookies_panel(self):
        self.refresh_cookies()
        if self.cookies_toggle.isChecked():
            self.cookies_dialog.show()
            self.cookies_dialog.raise_()
            self.cookies_dialog.activateWindow()
        else:
            self.cookies_dialog.close()

    def show_instructions(self):
        if not hasattr(self, "app_help"):
            self.app_help = AppHelpDialog(self)
            self.app_help.cookies_help_requested.connect(self.show_cookies_instructions)
        self.app_help.show()
        self.app_help.raise_()
        self.app_help.activateWindow()

    def show_cookies_instructions(self):
        if not hasattr(self, "cookies_help"):
            self.cookies_help = CookiesHelpDialog(self)
            self.cookies_help.choose_file_requested.connect(self.choose_cookies_from_help)
        self.cookies_help.show()
        self.cookies_help.raise_()
        self.cookies_help.activateWindow()

    def choose_cookies_from_help(self):
        self.cookies_toggle.setChecked(True)
        self.toggle_cookies_panel()
        self.choose_cookies()

    def active_cookies(self):
        return self.cookies_file.text() if self.cookies_enabled else ""

    def refresh_cookies(self):
        self.cookies_toggle.setToolTip("Cookies подключены" if self.cookies_enabled else "Cookies выключены")
        self.cookies_toggle.setIcon(ui_icon("key", "#ffffff" if self.cookies_toggle.isChecked() else
                                           "#7359c6" if self.cookies_enabled else "#777b89"))
        self.cookies_disable.setEnabled(self.cookies_enabled)

    def choose_cookies(self):
        path, _ = QFileDialog.getOpenFileName(self, "Выберите свой файл cookies.txt",
                    self.cookies_file.text(), "Текстовый файл (*.txt);;Все файлы (*)")
        if path:
            self.cookies_file.setText(path)
            self.cookies_enabled = True
            self.refresh_cookies()
            self.persist()

    def disable_cookies(self):
        self.cookies_enabled = False
        self.cookies_file.clear()
        self.refresh_cookies()
        self.persist()

    def persist(self):
        try:
            save_settings({"folder": self.folder.text().strip(), "cookies_enabled": self.cookies_enabled,
                           "cookies_path": self.cookies_file.text()})
        except OSError:
            logging.getLogger("videodrop").exception("Cannot save settings")

    def start_update(self):
        if any(card.worker for card in self.cards):
            QMessageBox.information(self, "Обновление", "Дождитесь завершения текущих операций перед обновлением.")
            return
        self.ready = False
        self.update_button.setEnabled(False)
        self.updater = UpdateWorker()
        self.updater.status.connect(self.set_engine_status)
        self.updater.result.connect(self.update_result)
        self.updater.finished.connect(self.update_finished)
        self.updater.start()

    def update_result(self, ready, text):
        self.ready = ready
        self.set_engine_status(text)

    def set_engine_status(self, text):
        version = re.search(r"\b\d{4}\.\d{2}\.\d{2}\b", text)
        if version:
            self.version.setText(version.group())
            text = text.replace(version.group(), "").strip(" ·")
        self.engine_status.setText(display_text(text))

    def update_finished(self):
        self.updater.deleteLater()
        self.updater = None
        self.update_button.setEnabled(True)
        self.schedule()

    def add_url(self):
        value = self.url.text().strip()
        if not valid_url(value):
            QMessageBox.information(self, "Ссылка на видео", "Вставьте полную ссылку, начинающуюся с https:// или http://.")
            return
        self.persist()
        self.set_filter("all")
        card = VideoCard(self, value)
        self.cards.append(card)
        self.card_layout.insertWidget(self.card_layout.count() - 1, card)
        self.empty.hide()
        self.url.clear()
        self.url.setFocus()
        self.schedule()
        QTimer.singleShot(0, lambda: self.scroll.ensureWidgetVisible(card))

    def remove_card(self, card):
        if card in self.cards:
            self.cards.remove(card)
            self.card_layout.removeWidget(card)
            card.deleteLater()
        self.empty.setVisible(not self.cards)
        self.schedule()

    def schedule(self, *_):
        if self.closing:
            return
        if self.ready and not self.updater:
            probes = sum(card.worker is not None and card.worker.selector is None for card in self.cards)
            downloads = sum(card.worker is not None and card.worker.selector is not None for card in self.cards)
            for card in self.cards:
                if card.worker:
                    continue
                if card.phase == "pending_analysis" and probes < 2:
                    card.start(True)
                    probes += 1
                elif card.phase == "queued" and downloads < self.MAX_DOWNLOADS:
                    card.cancel_button.show()
                    card.cancel_button.setEnabled(True)
                    card.start(False)
                    downloads += 1
        active = sum(card.worker is not None and card.worker.selector is not None for card in self.cards)
        waiting = sum(card.phase == "queued" for card in self.cards)
        done = sum(card.phase == "done" for card in self.cards)
        self.summary.setText(f"{active} активных  /  {waiting} в очереди  /  {done} готово")
        states = {"pending_analysis": "Подготовка", "analyzing": "Получаем данные", "ready": "К загрузке",
                  "queued": "В очереди", "downloading": "Скачивается", "cancelling": "Отмена",
                  "done": "Готово", "error": "Ошибка", "cancelled": "Отменено"}
        for card in self.cards:
            card.state_badge.setText(states[card.phase])
            card.setProperty("phase", card.phase)
            card.state_badge.setProperty("phase", card.phase)
            card.state_badge.style().unpolish(card.state_badge)
            card.state_badge.style().polish(card.state_badge)
        self.metric_values["total"].setText(f"{len(self.cards):02d}")
        busy = sum(card.phase in {"analyzing", "downloading", "cancelling"} for card in self.cards)
        self.metric_values["active"].setText(f"{busy:02d}")
        self.metric_values["done"].setText(f"{done:02d}")
        self.apply_filter()

    def download_all(self):
        for card in list(self.cards):
            if not card.isHidden() and card.phase == "ready" and card.quality.currentData() and card.action.isEnabled():
                card.act()

    def open_log(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir() / "videodrop.log")))

    def closeEvent(self, event):
        if self.closing:
            if self.updater or any(card.worker for card in self.cards):
                event.ignore()
            else:
                self.persist()
                event.accept()
            return
        active = any(card.worker or card.phase == "queued" for card in self.cards)
        if active:
            answer = QMessageBox.question(self, "Закрыть Video Drop Studio?", "Текущие операции будут отменены. Закрыть приложение?",
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                          QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self.closing = True
        self.cookies_dialog.close()
        if hasattr(self, "cookies_help"):
            self.cookies_help.close()
        if hasattr(self, "app_help"):
            self.app_help.close()
        self.setEnabled(False)
        for card in self.cards:
            if card.worker:
                card.worker.cancel()
        self.persist()
        if self.updater or any(card.worker for card in self.cards):
            event.ignore()
            self.close_timer = QTimer(self)
            self.close_timer.timeout.connect(self.close_when_idle)
            self.close_timer.start(100)
        else:
            event.accept()

    def close_when_idle(self):
        if not self.updater and not any(card.worker for card in self.cards):
            self.close_timer.stop()
            self.close()


def main():
    app = QApplication(sys.argv)
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        QFontDatabase.addApplicationFont(str(Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "segoeui.ttf"))
    app.setApplicationName("Video Drop Studio")
    app.setOrganizationName("VideoDropStudio")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setFont(QFont("Segoe UI", 10))
    lock = QLockFile(str(data_dir() / "application.lock"))
    if not lock.tryLock(0):
        QMessageBox.information(None, "Video Drop Studio", "Приложение уже открыто. Найдите окно Video Drop Studio на панели задач.")
        return
    session_log = SessionLog(data_dir())
    app.aboutToQuit.connect(session_log.close)
    window = MainWindow()
    window.show()
    window.fit_to_screen()
    if "--smoke-output" in sys.argv:
        # Explicit build check; normal users never enter this branch.
        target = Path(sys.argv[sys.argv.index("--smoke-output") + 1])
        target.mkdir(parents=True, exist_ok=True)
        smoke_timer = QTimer(window)

        def finish_smoke():
            if window.updater:
                return
            smoke_timer.stop()
            window.grab().save(str(target / "window.png"))
            window.show_instructions()
            app.processEvents()
            window.app_help.grab().save(str(target / "app-help.png"))
            app_help_ready = len(window.app_help.findChildren(QFrame, "helpStep")) == 3
            window.app_help.reject()
            window.show_cookies_instructions()
            app.processEvents()
            guide = window.cookies_help
            guide.scroll.ensureWidgetVisible(guide.export_image, 0, 30)
            app.processEvents()
            guide.grab().save(str(target / "cookies-help.png"))
            help_ready = not guide.illustration.isNull()
            guide.reject()
            (target / "result.json").write_text(json.dumps({"ready": window.ready,
                "status": window.engine_status.text(), "frozen": bool(getattr(sys, "frozen", False)),
                "cookies_help_ready": help_ready,
                "app_help_ready": app_help_ready,
                "studio_ui_ready": len(window.nav_buttons) == 3 and all(not b.icon().isNull() for b, _, _ in window.side_buttons),
                "application_name": app.applicationName()}, ensure_ascii=False), "utf-8")
            window.close()

        smoke_timer.timeout.connect(finish_smoke)
        smoke_timer.start(100)
    try:
        code = app.exec()
    finally:
        session_log.close()
        lock.unlock()
    sys.exit(code)
