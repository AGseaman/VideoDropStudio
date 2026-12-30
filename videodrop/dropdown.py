"""Bounded dropdowns; a closed field never changes from a wheel gesture."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPen, QColor
from PySide6.QtWidgets import QAbstractItemView, QComboBox, QListView


class Dropdown(QComboBox):
    VISIBLE_ROWS = 8

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMaxVisibleItems(self.VISIBLE_ROWS)
        view = QListView(self)
        view.setUniformItemSizes(True)
        view.setSpacing(1)
        view.setTextElideMode(Qt.TextElideMode.ElideRight)
        view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setView(view)

    def showPopup(self):
        # Explicit bounds also protect against styles that ignore maxVisibleItems.
        self.view().setMaximumHeight(300)
        self.view().setMaximumWidth(self.width())
        super().showPopup()

    def paintEvent(self, event):
        super().paintEvent(event)
        # Draw a reliable chevron: Windows font fallback and Qt stylesheet
        # combinations can otherwise leave a blank dropdown indicator.
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor("#777080" if self.isEnabled() else "#b5b1bf"), 1.3))
        x, y = self.width() - 14, self.height() // 2
        painter.drawLine(x - 3, y - 1, x, y + 2)
        painter.drawLine(x, y + 2, x + 3, y - 1)

    def wheelEvent(self, event):
        # Let the surrounding page scroll. The open QListView receives and
        # handles its own wheel events independently.
        event.ignore()
