"""Offline, illustrated Chrome cookie-export guide."""
from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QLabel,
    QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from .runtime import root_dir


EXTENSION_URL = "https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc?hl=ru"
CHROME_HELP_URL = "https://support.google.com/chrome_webstore/answer/2664769?hl=ru"
EXTENSION_SOURCE_URL = "https://github.com/kairi003/Get-cookies.txt-LOCALLY"


def text(value, name="muted"):
    item = QLabel(value)
    item.setObjectName(name)
    item.setTextFormat(Qt.TextFormat.PlainText)
    item.setWordWrap(True)
    item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return item


def action(title, callback, name="quietButton"):
    item = QPushButton(title)
    item.setObjectName(name)
    item.setCursor(Qt.CursorShape.PointingHandCursor)
    item.clicked.connect(callback)
    item.setAutoDefault(False)
    return item


class CookiesHelpDialog(QDialog):
    choose_file_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Инструкция · cookies.txt")
        self.setObjectName("cookiesGuide")
        self.setMinimumSize(520, 400)
        self.resize(760, 780)
        self.setSizeGripEnabled(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 18)
        layout.setSpacing(14)
        layout.addWidget(text("Как получить cookies.txt", "guideTitle"))
        layout.addWidget(text("Google Chrome  /  Get cookies.txt LOCALLY"))

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("guideContent")
        self.steps = QVBoxLayout(content)
        self.steps.setContentsMargins(0, 0, 8, 0)
        self.steps.setSpacing(12)

        install = self.add_step(1, "Установите расширение в Chrome",
            "Запустите Google Chrome и откройте страницу Get cookies.txt LOCALLY в интернет-магазине Chrome. "
            "Нажмите «Установить», затем подтвердите «Установить расширение».")
        links = QHBoxLayout()
        self.store_button = action("Страница расширения ↗", self.open_store)
        links.addWidget(self.store_button)
        self.copy_button = action("Скопировать ссылку", self.copy_store_link)
        links.addWidget(self.copy_button)
        links.addStretch()
        install.addLayout(links)
        install.addWidget(text("Ссылка открывается в браузере по умолчанию. Если это не Chrome, "
                               "скопируйте её и вставьте в адресную строку Chrome.", "guideSmall"))

        self.add_step(2, "Закрепите значок расширения",
            "Справа от адресной строки Chrome нажмите значок пазла «Расширения». "
            "Найдите Get cookies.txt LOCALLY и нажмите «Закрепить» — значок булавки рядом с названием.")
        self.add_step(3, "Войдите на нужный сайт",
            "В этом же профиле Chrome откройте YouTube или VK Видео и войдите в свой аккаунт. "
            "Откройте нужное видео и убедитесь, что оно воспроизводится. "
            "Если нужны оба сайта, войдите на оба до экспорта.")
        self.add_step(4, "Выберите формат Netscape",
            "На вкладке с видео нажмите значок Get cookies.txt LOCALLY. "
            "В нижней части окна найдите «Export Format» и выберите «Netscape». "
            "JSON и Header String для Video Drop Studio не подходят.")

        export = self.add_step(5, "Нажмите Export All Cookies",
            "В окне расширения нажмите широкую кнопку «Export All Cookies». "
            "Файл cookies.txt появится в загрузках Chrome; если браузер предложит выбрать папку, "
            "сохраните его туда, где сможете найти.")
        self.export_image = QLabel()
        self.export_image.setObjectName("guideImage")
        self.export_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.export_image.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.export_image.setAccessibleName("Окно расширения: кнопка Export All Cookies и формат Netscape")
        self.illustration = QPixmap(str(root_dir() / "assets" / "cookies-export.png"))
        export.addWidget(self.export_image)
        export.addWidget(text("Пример окна расширения. Нужны кнопка Export All Cookies и формат Netscape.", "guideSmall"))
        privacy = text("Export All Cookies выгружает cookies всех сайтов профиля, а не только открытой вкладки. "
                       "Файл может содержать данные входа: храните его у себя и не отправляйте другим людям.", "guideNotice")
        export.addWidget(privacy)

        self.add_step(6, "Подключите файл в Video Drop Studio",
            "Нажмите «Выбрать cookies.txt» внизу этой инструкции или откройте блок «Cookies» → «Выбрать файл» "
            "в главном окне. Укажите скачанный файл и закройте окно Cookies. "
            "Фиолетовый значок ключа в боковой панели означает, что файл подключён. "
            "После этого добавьте видео или нажмите «Повторить».")
        self.steps.addWidget(text("Если сайт снова просит войти, обновите экспорт после входа в Chrome. "
                                 "Наличие файла не гарантирует доступ к закрытому видео.", "guideSmall"))
        sources = QHBoxLayout()
        sources.addWidget(action("Справка Chrome ↗", lambda: QDesktopServices.openUrl(QUrl(CHROME_HELP_URL))))
        sources.addWidget(action("Об расширении ↗", lambda: QDesktopServices.openUrl(QUrl(EXTENSION_SOURCE_URL))))
        sources.addStretch()
        self.steps.addLayout(sources)
        self.steps.addStretch()
        self.scroll.setWidget(content)
        layout.addWidget(self.scroll, 1)

        footer = QHBoxLayout()
        footer.addStretch()
        footer.addWidget(action("Закрыть", self.reject))
        self.choose_button = action("Выбрать cookies.txt", self.choose_file, "primary")
        footer.addWidget(self.choose_button)
        layout.addLayout(footer)

    def add_step(self, number, title, body):
        card = QFrame()
        card.setObjectName("guideStep")
        row = QHBoxLayout(card)
        row.setContentsMargins(16, 16, 16, 16)
        row.setSpacing(12)
        badge = text(str(number), "guideNumber")
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setFixedSize(28, 28)
        row.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        column = QVBoxLayout()
        column.setSpacing(8)
        column.addWidget(text(title, "guideStepTitle"))
        column.addWidget(text(body))
        row.addLayout(column, 1)
        self.steps.addWidget(card)
        return column

    def open_store(self):
        QDesktopServices.openUrl(QUrl(EXTENSION_URL))

    def copy_store_link(self):
        QApplication.clipboard().setText(EXTENSION_URL)
        self.copy_button.setText("Ссылка скопирована")

    def choose_file(self):
        self.accept()
        self.choose_file_requested.emit()

    def showEvent(self, event):
        super().showEvent(event)
        if self.parentWidget():
            area = self.parentWidget().screen().availableGeometry().adjusted(16, 16, -16, -16)
            extra = self.frameGeometry().height() - self.height()
            self.resize(min(760, area.width() - 8), min(780, area.height() - extra))
            frame = self.frameGeometry()
            frame.moveCenter(area.center())
            self.move(frame.topLeft())
        self.update_illustration()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "illustration"):
            self.update_illustration()

    def update_illustration(self):
        if self.illustration.isNull():
            self.export_image.hide()
            return
        width = max(180, min(self.width() - 156, self.illustration.width()))
        scaled = self.illustration.scaledToWidth(width, Qt.TransformationMode.SmoothTransformation)
        self.export_image.setPixmap(scaled)
        self.export_image.setFixedHeight(scaled.height())
