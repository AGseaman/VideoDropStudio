"""A compact, offline introduction to the complete application."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QFrame, QHBoxLayout, QLabel, QPushButton,
                              QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from .visuals import ui_icon


def text(value, name="muted"):
    item = QLabel(value)
    item.setObjectName(name)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setWordWrap(True)
    item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return item


class AppHelpDialog(QDialog):
    cookies_help_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Как это работает · Video Drop Studio")
        self.setObjectName("appGuide")
        self.setMinimumSize(480, 400)
        self.resize(720, 675)
        self.setSizeGripEnabled(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(18)

        header = QHBoxLayout()
        header.setSpacing(14)
        mark = QLabel()
        mark.setObjectName("helpMark")
        mark.setFixedSize(48, 48)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setPixmap(ui_icon("play", "#8673ac").pixmap(28, 28))
        header.addWidget(mark)
        intro = QVBoxLayout()
        intro.setSpacing(4)
        intro.addWidget(text("Video Drop Studio", "helpTitle"))
        intro.addWidget(text("Сохраните видео или звук за три простых шага.", "helpSubtitle"))
        header.addLayout(intro, 1)
        layout.addLayout(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("appGuideContent")
        self.steps = QVBoxLayout(content)
        self.steps.setContentsMargins(0, 0, 6, 0)
        self.steps.setSpacing(10)
        self.add_step("01", "Добавьте ссылку",
                      "Скопируйте ссылку на отдельное видео и нажмите «Добавить». "
                      "Папку сохранения можно изменить под строкой ссылки.")
        self.add_step("02", "Выберите качество",
                      "Выберите качество или режим «Только звук». Кнопка с ползунками "
                      "открывает звуковую дорожку, формат файла и папку для этого видео.")
        self.add_step("03", "Скачайте и откройте",
                      "Нажмите «Скачать» или «Скачать все» для готовых видео в текущем списке. "
                      "После загрузки нажмите «Открыть папку».")

        tip = QFrame()
        tip.setObjectName("helpTip")
        tip_layout = QVBoxLayout(tip)
        tip_layout.setContentsMargins(16, 14, 16, 14)
        tip_layout.setSpacing(5)
        tip_layout.addWidget(text("Всё под контролем", "helpTipTitle"))
        tip_layout.addWidget(text("«В работе» и «Готовые» помогают следить за задачами, а поиск — найти видео. "
                                  "«Отменить» останавливает загрузку, «Повторить» заново получает данные о видео.", "helpBody"))
        self.steps.addWidget(tip)
        cookies_tip = QFrame()
        cookies_tip.setObjectName("helpCookies")
        cookies_layout = QVBoxLayout(cookies_tip)
        cookies_layout.setContentsMargins(16, 14, 16, 14)
        cookies_layout.setSpacing(5)
        cookies_layout.addWidget(text("Если сайт просит войти", "helpCookiesTitle"))
        cookies_layout.addWidget(text(
            "Некоторые видео требуют входа в аккаунт. Подключите свой файл cookies "
            "в разделе «Cookies», чтобы Studio могла использовать вашу сессию сайта. "
            "Как получить файл — в инструкции ниже.", "helpBody"))
        self.steps.addWidget(cookies_tip)
        self.steps.addWidget(text("Видео и звук сохраняются без потери качества. "
                                  "Очередь действует до закрытия приложения.", "guideSmall"))
        self.steps.addStretch()
        self.scroll.setWidget(content)
        layout.addWidget(self.scroll, 1)

        footer = QHBoxLayout()
        self.cookies_button = QPushButton("Инструкция по cookies")
        self.cookies_button.setObjectName("quietButton")
        self.cookies_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.cookies_button.setAutoDefault(False)
        self.cookies_button.setToolTip("Если сайту нужна ваша сессия входа")
        self.cookies_button.clicked.connect(self.open_cookies_help)
        footer.addWidget(self.cookies_button)
        footer.addStretch()
        self.close_button = QPushButton("Понятно")
        self.close_button.setObjectName("primary")
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self.accept)
        footer.addWidget(self.close_button)
        layout.addLayout(footer)

    def add_step(self, number, title, body):
        card = QFrame()
        card.setObjectName("helpStep")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 15, 16, 15)
        row.setSpacing(14)
        badge = text(number, "helpNumber")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setFixedSize(32, 32)
        row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        copy = QVBoxLayout()
        copy.setSpacing(5)
        copy.addWidget(text(title, "helpStepTitle"))
        copy.addWidget(text(body, "helpBody"))
        row.addLayout(copy, 1)
        self.steps.addWidget(card)

    def open_cookies_help(self):
        self.accept()
        self.cookies_help_requested.emit()

    def showEvent(self, event):
        super().showEvent(event)
        if self.parentWidget():
            area = self.parentWidget().screen().availableGeometry().adjusted(16, 16, -16, -16)
            extra_width = self.frameGeometry().width() - self.width()
            extra_height = self.frameGeometry().height() - self.height()
            self.resize(min(720, area.width() - extra_width), min(675, area.height() - extra_height))
            frame = self.frameGeometry()
            frame.moveCenter(area.center())
            self.move(frame.topLeft())
