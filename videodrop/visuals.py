"""Small vector UI assets drawn with Qt; no external fonts or image services."""
from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QFrame


def ui_icon(name, color='#777b89'):
    pix = QPixmap(48, 48)
    pix.setDevicePixelRatio(2)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(color), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    if name == 'grid':
        for x in (4, 14):
            for y in (4, 14):
                p.drawRoundedRect(QRectF(x, y, 6, 6), 1.5, 1.5)
    elif name == 'download':
        p.drawLine(12, 3, 12, 15)
        p.drawLine(7, 10, 12, 15)
        p.drawLine(17, 10, 12, 15)
        p.drawPolyline([QPointF(4, 16), QPointF(4, 21), QPointF(20, 21), QPointF(20, 16)])
    elif name == 'check':
        p.drawEllipse(QRectF(3, 3, 18, 18))
        p.drawPolyline([QPointF(7, 12), QPointF(10, 15), QPointF(17, 8)])
    elif name == 'folder':
        path = QPainterPath(QPointF(3, 7))
        for x, y in ((3, 5), (9, 5), (12, 8), (21, 8), (21, 20), (3, 20), (3, 7)):
            path.lineTo(x, y)
        p.drawPath(path)
    elif name == 'key':
        p.drawEllipse(QRectF(3, 3, 9, 9))
        p.drawLine(11, 11, 21, 21)
        p.drawLine(16, 16, 19, 13)
        p.drawLine(19, 19, 22, 16)
    elif name == 'refresh':
        p.drawArc(QRectF(4, 4, 16, 16), 40 * 16, 290 * 16)
        p.drawPolyline([QPointF(15, 3), QPointF(20, 4), QPointF(20, 9)])
    elif name == 'help':
        p.drawEllipse(QRectF(3, 3, 18, 18))
        path = QPainterPath(QPointF(9, 9))
        path.cubicTo(9, 5, 17, 7, 14, 11)
        path.lineTo(12, 13)
        path.lineTo(12, 14)
        p.drawPath(path)
        p.drawPoint(12, 17)
    elif name == 'log':
        p.drawRoundedRect(QRectF(5, 3, 14, 18), 2, 2)
        for y in (8, 12, 16):
            p.drawLine(9, y, 15, y)
    elif name == 'settings':
        for y, x in ((6, 9), (12, 15), (18, 7)):
            p.drawLine(3, y, 21, y)
            p.setBrush(QColor('#ffffff'))
            p.drawEllipse(QRectF(x - 2, y - 2, 4, 4))
            p.setBrush(Qt.BrushStyle.NoBrush)
    elif name == 'search':
        p.drawEllipse(QRectF(4, 3, 12, 12))
        p.drawLine(15, 14, 21, 20)
    elif name == 'plus':
        p.drawLine(5, 12, 19, 12)
        p.drawLine(12, 5, 12, 19)
    elif name == 'play':
        p.drawRoundedRect(QRectF(2, 4, 20, 16), 5, 5)
        p.drawPolygon([QPointF(10, 8), QPointF(10, 16), QPointF(16, 12)])
    p.end()
    return QIcon(pix)


class StudioArtwork(QFrame):
    """Scalable orbital illustration, used as a quiet visual identity."""
    def __init__(self):
        super().__init__()
        self.setMinimumWidth(200)
        self.setMaximumWidth(280)
        self.setFixedHeight(196)
        self.setAccessibleName('Video Drop Studio · видео и звук без потери качества')

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        rect = QRectF(self.rect())
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0, QColor('#d8d3ff'))
        grad.setColorAt(.48, QColor('#e0e3ff'))
        grad.setColorAt(1, QColor('#d5eff6'))
        p.setBrush(grad)
        p.drawRoundedRect(rect, 24, 24)
        p.save()
        p.translate(self.width() * .53, 80)
        p.rotate(-24)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 150), 1))
        for w, h in ((168, 82), (210, 116), (250, 150)):
            p.drawEllipse(QRectF(-w / 2, -h / 2, w, h))
        p.restore()
        cx, cy = self.width() * .53, 74
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(121, 105, 183, 25))
        p.drawRoundedRect(QRectF(cx - 34, cy - 27, 76, 76), 24, 24)
        p.setBrush(QColor('#282a35'))
        p.drawRoundedRect(QRectF(cx - 38, cy - 38, 76, 76), 24, 24)
        p.setPen(QPen(QColor('#efebff'), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawLine(QPointF(cx, cy - 16), QPointF(cx, cy + 14))
        p.drawLine(QPointF(cx - 10, cy + 3), QPointF(cx, cy + 14))
        p.drawLine(QPointF(cx + 10, cy + 3), QPointF(cx, cy + 14))
        p.setPen(Qt.PenStyle.NoPen)
        for x, y, r, color in ((cx + 70, 35, 5, '#ffffff'), (cx - 72, 108, 4, '#9890d3'), (cx + 59, 117, 3, '#959fc9')):
            p.setBrush(QColor(color))
            p.drawEllipse(QPointF(x, y), r, r)
        p.setPen(QColor('#555971'))
        heading_font = QFont('Segoe UI', -1, QFont.Weight.DemiBold)
        heading_font.setPixelSize(10)
        p.setFont(heading_font)
        caption_y = self.height() - 20 - 28
        p.drawText(QRectF(14, caption_y - 18, self.width() - 28, 18), Qt.AlignmentFlag.AlignCenter, 'ВЫБИРАЙТЕ КАЧЕСТВО')
        caption_font = QFont('Segoe UI')
        caption_font.setPixelSize(11)
        p.setFont(caption_font)
        p.setPen(QColor('#73768e'))
        p.drawText(QRectF(14, caption_y, self.width() - 28, 28),
                   Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                   'Остальное берёт на себя\nVideo Drop Studio')
        p.end()
