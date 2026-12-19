"""A painted, clickable picture of the Fire TV remote."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from ..buttons import BUTTON_BY_ID

WIDTH = 300
HEIGHT = 660

ACCENT = QColor("#38e1ff")
AMBER = QColor("#ffb648")

CIRCLES = {
    "power": (QPointF(46, 42), 19),
    "voice": (QPointF(150, 98), 26),
    "up": (QPointF(150, 152), 26),
    "right": (QPointF(228, 230), 26),
    "down": (QPointF(150, 308), 26),
    "left": (QPointF(72, 230), 26),
    "select": (QPointF(150, 230), 40),
    "back": (QPointF(76, 374), 23),
    "home": (QPointF(150, 374), 23),
    "menu": (QPointF(224, 374), 23),
    "rewind": (QPointF(76, 438), 23),
    "playpause": (QPointF(150, 438), 23),
    "fastforward": (QPointF(224, 438), 23),
    "mute": (QPointF(76, 502), 23),
    "guide": (QPointF(224, 502), 23),
}

ROCKER = QRectF(124, 456, 52, 92)
APPS = {
    "prime": QRectF(23, 552, 122, 34),
    "netflix": QRectF(155, 552, 122, 34),
    "disney": QRectF(23, 594, 122, 34),
    "amazonmusic": QRectF(155, 594, 122, 34),
}
APP_STYLE = {
    "prime": (("#1ea7dd", "#0d6f9e"), QColor("#ffffff"), "prime video"),
    "netflix": (("#141416", "#0a0a0c"), QColor("#ff2a2a"), "NETFLIX"),
    "disney": (("#23408f", "#142a63"), QColor("#ffffff"), "Disney+"),
    "amazonmusic": (("#25a7f0", "#0b6fae"), QColor("#ffffff"), "amazon music"),
}


class RemoteWidget(QWidget):
    clicked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(WIDTH, HEIGHT)
        self.setMouseTracking(True)
        self._selected = None
        self._pressed: set[str] = set()

    def set_selected(self, button: str | None) -> None:
        self._selected = button
        self.update()

    def set_pressed(self, button: str, pressed: bool) -> None:
        if pressed:
            self._pressed.add(button)
        else:
            self._pressed.discard(button)
        self.update()

    # ------------------------------------------------------------ hit testing
    def _button_at(self, pos: QPointF) -> str | None:
        for button, (center, radius) in CIRCLES.items():
            dx = pos.x() - center.x()
            dy = pos.y() - center.y()
            if dx * dx + dy * dy <= (radius + 3) ** 2:
                return button
        if ROCKER.adjusted(-2, -2, 2, 2).contains(pos):
            return "volup" if pos.y() < ROCKER.center().y() else "voldown"
        for button, rect in APPS.items():
            if rect.adjusted(-2, -2, 2, 2).contains(pos):
                return button
        return None

    def mousePressEvent(self, event):
        button = self._button_at(event.position())
        if button:
            self._pressed.add(button)
            self.update()
            self.clicked.emit(button)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        button = self._button_at(event.position())
        if button and button in self._pressed:
            self._pressed.discard(button)
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event):
        button = self._button_at(event.position())
        if button:
            self.setCursor(Qt.PointingHandCursor)
            meta = BUTTON_BY_ID.get(button)
            self.setToolTip(meta["label"] if meta else button)
        else:
            self.setCursor(Qt.ArrowCursor)
            self.setToolTip("")
        super().mouseMoveEvent(event)

    # --------------------------------------------------------------- painting
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        self._paint_body(p)
        self._paint_circle(p, "power", self._icon_power)
        p.setBrush(QColor("#12222c"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(272, 38), 2.5, 2.5)
        self._paint_voice(p)
        self._paint_dpad(p)
        self._paint_circle(p, "back", self._icon_back)
        self._paint_circle(p, "home", self._icon_home)
        self._paint_circle(p, "menu", self._icon_menu)
        self._paint_circle(p, "rewind", self._icon_rewind)
        self._paint_circle(p, "playpause", self._icon_playpause)
        self._paint_circle(p, "fastforward", self._icon_fastforward)
        self._paint_circle(p, "mute", self._icon_mute)
        self._paint_rocker(p)
        self._paint_circle(p, "guide", self._icon_guide)
        for button in APPS:
            self._paint_app(p, button)
        self._paint_brand(p)

    def _paint_body(self, p: QPainter):
        rect = QRectF(0, 0, WIDTH, HEIGHT)
        gradient = QLinearGradient(0, 0, WIDTH * 0.4, HEIGHT)
        gradient.setColorAt(0.0, QColor("#272a31"))
        gradient.setColorAt(0.45, QColor("#16181d"))
        gradient.setColorAt(1.0, QColor("#0c0e11"))
        p.setBrush(gradient)
        p.setPen(QPen(QColor("#2e323b"), 1))
        p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 50, 50)

    def _circle_style(self, p: QPainter, center: QPointF, radius: float, pressed: bool, selected: bool):
        if pressed:
            p.setPen(QPen(QColor(56, 225, 255, 55), 9))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(center, radius + 2, radius + 2)
            p.setBrush(QColor("#10202a"))
            p.setPen(QPen(ACCENT, 1.8))
        else:
            gradient = QRadialGradient(QPointF(center.x(), center.y() - radius * 0.35), radius * 1.6)
            gradient.setColorAt(0.0, QColor("#20232a"))
            gradient.setColorAt(1.0, QColor("#0a0b0e"))
            p.setBrush(gradient)
            if selected:
                p.setPen(QPen(QColor(255, 182, 72, 70), 7))
                p.drawEllipse(center, radius + 2, radius + 2)
                p.setPen(QPen(AMBER, 1.8))
            else:
                p.setPen(QPen(QColor("#2b2f37"), 1))
        p.drawEllipse(center, radius, radius)

    def _icon_pen(self, p: QPainter):
        p.setPen(QPen(QColor("#cfd6e2"), 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)

    def _paint_circle(self, p: QPainter, button: str, icon):
        center, radius = CIRCLES[button]
        pressed = button in self._pressed
        self._circle_style(p, center, radius, pressed, self._selected == button)
        self._icon_pen(p)
        if pressed:
            p.setPen(QPen(QColor("#ffffff"), 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        icon(p, center, radius)

    def _paint_voice(self, p: QPainter):
        center, radius = CIRCLES["voice"]
        gradient = QRadialGradient(QPointF(center.x() - 6, center.y() - 8), radius * 2)
        gradient.setColorAt(0.0, QColor("#43b1e8"))
        gradient.setColorAt(1.0, QColor("#1667a8"))
        p.setBrush(gradient)
        if self._selected == "voice":
            p.setPen(QPen(AMBER, 1.8))
        elif "voice" in self._pressed:
            p.setPen(QPen(ACCENT, 2))
        else:
            p.setPen(QPen(QColor("#2f7fb8"), 1))
        p.drawEllipse(center, radius, radius)
        p.setPen(QPen(QColor("#eaf7ff"), 1.7, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(center.x() - 3.5, center.y() - 9, 7, 13), 3.5, 3.5)
        p.drawArc(QRectF(center.x() - 7, center.y() - 3, 14, 12), 180 * 16, 180 * 16)
        p.drawLine(QPointF(center.x(), center.y() + 9), QPointF(center.x(), center.y() + 13))

    def _paint_dpad(self, p: QPainter):
        center = QPointF(150, 230)
        # ring
        gradient = QRadialGradient(QPointF(150, 195), 150)
        gradient.setColorAt(0.0, QColor("#34373f"))
        gradient.setColorAt(0.5, QColor("#17191e"))
        gradient.setColorAt(1.0, QColor("#090a0d"))
        p.setBrush(gradient)
        p.setPen(QPen(QColor("#343841"), 1))
        p.drawEllipse(center, 92, 92)

        # select
        select_pressed = "select" in self._pressed
        if select_pressed:
            p.setBrush(QColor("#10202a"))
            p.setPen(QPen(ACCENT, 1.8))
        else:
            sel_gradient = QRadialGradient(QPointF(150, 215), 60)
            sel_gradient.setColorAt(0.0, QColor("#20232a"))
            sel_gradient.setColorAt(1.0, QColor("#0b0c10"))
            p.setBrush(sel_gradient)
            if self._selected == "select":
                p.setPen(QPen(QColor(255, 182, 72, 70), 7))
                p.drawEllipse(center, 42, 42)
                p.setPen(QPen(AMBER, 1.8))
            else:
                p.setPen(QPen(QColor("#33373f"), 1))
        p.drawEllipse(center, 40, 40)

        # arrows
        for button, points, pos in (
            ("up", [(-8, 6), (8, 6), (0, -6)], QPointF(150, 152)),
            ("down", [(-8, -6), (8, -6), (0, 6)], QPointF(150, 308)),
            ("left", [(6, -8), (6, 8), (-6, 0)], QPointF(72, 230)),
            ("right", [(-6, -8), (-6, 8), (6, 0)], QPointF(228, 230)),
        ):
            pressed = button in self._pressed
            if pressed:
                p.setBrush(QColor("#0e232c"))
                p.setPen(QPen(ACCENT, 1.5))
            elif self._selected == button:
                p.setBrush(QColor(255, 182, 72, 40))
                p.setPen(QPen(AMBER, 1.5))
            else:
                p.setBrush(Qt.NoBrush)
                p.setPen(Qt.NoPen)
            if p.pen().style() != Qt.NoPen:
                p.drawEllipse(pos, 22, 22)
            p.setBrush(QColor("#c3ccda") if not pressed else QColor("#ffffff"))
            p.setPen(Qt.NoPen)
            poly = QPolygonF([QPointF(pos.x() + dx, pos.y() + dy) for dx, dy in points])
            p.drawPolygon(poly)

    def _paint_rocker(self, p: QPainter):
        gradient = QLinearGradient(ROCKER.topLeft(), ROCKER.bottomRight())
        gradient.setColorAt(0.0, QColor("#131519"))
        gradient.setColorAt(1.0, QColor("#0a0b0e"))
        p.setBrush(gradient)
        selected = self._selected in ("volup", "voldown")
        p.setPen(QPen(AMBER if selected else QColor("#2b2f37"), 1.4))
        p.drawRoundedRect(ROCKER, 26, 26)

        middle = ROCKER.center().y()
        p.setPen(QPen(QColor("#22262d"), 1))
        p.drawLine(QPointF(ROCKER.left() + 4, middle), QPointF(ROCKER.right() - 4, middle))

        for button, y in (("volup", ROCKER.top() + 23), ("voldown", ROCKER.bottom() - 23)):
            pressed = button in self._pressed
            if pressed:
                p.setBrush(QColor(56, 225, 255, 32))
                p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(150, y), 18, 18)
            p.setPen(QPen(QColor("#ffffff") if pressed else QColor("#cfd6e2"), 1.8, Qt.SolidLine, Qt.RoundCap))
            if button == "volup":
                p.drawLine(QPointF(150, y - 6), QPointF(150, y + 6))
                p.drawLine(QPointF(144, y), QPointF(156, y))
            else:
                p.drawLine(QPointF(144, y), QPointF(156, y))
            if self._selected == button:
                p.setPen(QPen(AMBER, 1.4))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(150, y), 20, 20)

    def _paint_app(self, p: QPainter, button: str):
        rect = APPS[button]
        (top, bottom), text_color, label = APP_STYLE[button]
        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        gradient.setColorAt(0.0, QColor(top))
        gradient.setColorAt(1.0, QColor(bottom))
        p.setBrush(gradient)
        pressed = button in self._pressed
        if pressed:
            p.setPen(QPen(ACCENT, 2))
            p.drawRoundedRect(rect.adjusted(-3, -3, 3, 3), 20, 20)
            p.setPen(QPen(ACCENT, 2))
        elif self._selected == button:
            p.setPen(QPen(QColor(255, 182, 72, 80), 5))
            p.drawRoundedRect(rect.adjusted(-2, -2, 2, 2), 19, 19)
            p.setPen(QPen(AMBER, 1.6))
        else:
            p.setPen(QPen(QColor("#2b2f37"), 1))
        p.drawRoundedRect(rect, 17, 17)
        font = QFont(p.font())
        font.setPointSizeF(8.4)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QPen(text_color))
        p.drawText(rect, Qt.AlignCenter, label)

    def _paint_brand(self, p: QPainter):
        font = QFont(p.font())
        font.setPointSizeF(8.5)
        font.setLetterSpacing(QFont.AbsoluteSpacing, 1.6)
        p.setFont(font)
        p.setPen(QPen(QColor("#6b7382")))
        p.drawText(QRectF(0, 630, WIDTH, 20), Qt.AlignCenter, "fire tv")

    # ------------------------------------------------------------------ icons
    def _icon_power(self, p: QPainter, c: QPointF, r: float):
        p.drawArc(QRectF(c.x() - 8, c.y() - 8, 16, 16), 45 * 16, 270 * 16)
        p.drawLine(QPointF(c.x(), c.y() - 10), QPointF(c.x(), c.y()))

    def _icon_back(self, p: QPainter, c: QPointF, r: float):
        path = QPainterPath()
        path.moveTo(c.x() + 7, c.y() + 5)
        path.lineTo(c.x() - 6, c.y() + 5)
        p.drawPath(path)
        p.drawLine(QPointF(c.x() - 6, c.y() + 5), QPointF(c.x() - 2, c.y() + 1))
        p.drawLine(QPointF(c.x() - 6, c.y() + 5), QPointF(c.x() - 2, c.y() + 9))
        arc = QPainterPath()
        arc.moveTo(c.x() + 7, c.y() + 5)
        arc.cubicTo(c.x() + 8, c.y() - 7, c.x() - 2, c.y() - 7, c.x() - 4, c.y() - 7)
        p.drawPath(arc)

    def _icon_home(self, p: QPainter, c: QPointF, r: float):
        p.drawPolyline(QPolygonF([QPointF(c.x() - 9, c.y() - 1), QPointF(c.x(), c.y() - 9), QPointF(c.x() + 9, c.y() - 1)]))
        p.drawPolyline(QPolygonF([QPointF(c.x() - 7, c.y() - 2), QPointF(c.x() - 7, c.y() + 8), QPointF(c.x() + 7, c.y() + 8), QPointF(c.x() + 7, c.y() - 2)]))

    def _icon_menu(self, p: QPainter, c: QPointF, r: float):
        for dy in (-6, 0, 6):
            p.drawLine(QPointF(c.x() - 8, c.y() + dy), QPointF(c.x() + 8, c.y() + dy))

    def _icon_rewind(self, p: QPainter, c: QPointF, r: float):
        p.setBrush(QColor("#cfd6e2"))
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(c.x() + 6, c.y() - 7), QPointF(c.x() + 6, c.y() + 7), QPointF(c.x() - 2, c.y())]))
        p.drawPolygon(QPolygonF([QPointF(c.x() - 2, c.y() - 7), QPointF(c.x() - 2, c.y() + 7), QPointF(c.x() - 10, c.y())]))

    def _icon_fastforward(self, p: QPainter, c: QPointF, r: float):
        p.setBrush(QColor("#cfd6e2"))
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(c.x() - 6, c.y() - 7), QPointF(c.x() - 6, c.y() + 7), QPointF(c.x() + 2, c.y())]))
        p.drawPolygon(QPolygonF([QPointF(c.x() + 2, c.y() - 7), QPointF(c.x() + 2, c.y() + 7), QPointF(c.x() + 10, c.y())]))

    def _icon_playpause(self, p: QPainter, c: QPointF, r: float):
        p.setBrush(QColor("#cfd6e2"))
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(c.x() - 5, c.y() - 7), QPointF(c.x() - 5, c.y() + 7), QPointF(c.x() + 3, c.y())]))
        p.drawRoundedRect(QRectF(c.x() + 5, c.y() - 7, 2.6, 14), 1.2, 1.2)

    def _icon_mute(self, p: QPainter, c: QPointF, r: float):
        p.setBrush(QColor("#cfd6e2"))
        p.setPen(QPen(QColor("#cfd6e2"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolygon(QPolygonF([
            QPointF(c.x() - 10, c.y() - 3), QPointF(c.x() - 5, c.y() - 3),
            QPointF(c.x(), c.y() - 8), QPointF(c.x(), c.y() + 8),
            QPointF(c.x() - 5, c.y() + 3), QPointF(c.x() - 10, c.y() + 3),
        ]))
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(c.x() + 4, c.y() - 4), QPointF(c.x() + 10, c.y() + 4))
        p.drawLine(QPointF(c.x() + 10, c.y() - 4), QPointF(c.x() + 4, c.y() + 4))

    def _icon_guide(self, p: QPainter, c: QPointF, r: float):
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(c.x() - 10, c.y() - 7, 20, 13), 2.5, 2.5)
        p.drawLine(QPointF(c.x() - 4, c.y() + 9), QPointF(c.x() + 4, c.y() + 9))