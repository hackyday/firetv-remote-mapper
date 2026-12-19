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
)
from PySide6.QtWidgets import QWidget

from ..buttons import BUTTON_BY_ID

WIDTH = 300
HEIGHT = 660

SELECT_COLOR = QColor("#3daee9")
PRESS_COLOR = QColor("#8fd0f0")
ICON_COLOR = QColor("#d3d7dc")
ICON_MUTED = QColor("#9aa0a8")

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
    "prime": (("#2388b8", "#17638f"), QColor("#ffffff"), "prime video"),
    "netflix": (("#1c1c1e", "#0e0e10"), QColor("#e50914"), "NETFLIX"),
    "disney": (("#27428a", "#193060"), QColor("#ffffff"), "Disney+"),
    "amazonmusic": (("#238fc9", "#156b9e"), QColor("#ffffff"), "amazon music"),
}


class RemoteWidget(QWidget):
    clicked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(WIDTH, HEIGHT)
        self.setMouseTracking(True)
        self._selected: str | None = None
        self._pressed: set[str] = set()
        self._hovered: str | None = None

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
        if button and event.button() == Qt.LeftButton:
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
        self._pressed.clear()
        self.update()
        super().mouseReleaseEvent(event)

    def mouseMoveEvent(self, event):
        button = self._button_at(event.position())
        if button != self._hovered:
            self._hovered = button
            self.update()
        if button:
            self.setCursor(Qt.PointingHandCursor)
            meta = BUTTON_BY_ID.get(button)
            self.setToolTip(meta["label"] if meta else button)
        else:
            self.setCursor(Qt.ArrowCursor)
            self.setToolTip("")
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        if self._hovered is not None:
            self._hovered = None
            self.update()
        super().leaveEvent(event)

    # --------------------------------------------------------------- painting
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.TextAntialiasing, True)
        self._paint_body(p)
        self._paint_circle(p, "power", self._icon_power)
        p.setBrush(QColor("#2a3138"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QPointF(272, 38), 2.4, 2.4)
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
        rect = QRectF(0.5, 0.5, WIDTH - 1, HEIGHT - 1)
        gradient = QLinearGradient(0, 0, WIDTH * 0.35, HEIGHT)
        gradient.setColorAt(0.0, QColor("#2e3035"))
        gradient.setColorAt(0.45, QColor("#212327"))
        gradient.setColorAt(1.0, QColor("#131416"))
        p.setBrush(gradient)
        p.setPen(QPen(QColor("#3d4046"), 1))
        p.drawRoundedRect(rect, 48, 48)
        # soft inner highlight along the top edge
        highlight = QLinearGradient(0, 0, 0, 60)
        highlight.setColorAt(0.0, QColor(255, 255, 255, 26))
        highlight.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setBrush(highlight)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(3, 2, WIDTH - 6, 56), 46, 46)

    def _circle_style(self, p: QPainter, button: str, center: QPointF, radius: float, pressed: bool, selected: bool):
        if pressed:
            p.setBrush(QColor("#2c3a44"))
            p.setPen(QPen(SELECT_COLOR, 2))
        else:
            gradient = QLinearGradient(center.x(), center.y() - radius, center.x(), center.y() + radius)
            gradient.setColorAt(0.0, QColor("#2c2e32"))
            gradient.setColorAt(1.0, QColor("#17181b"))
            p.setBrush(gradient)
            if selected:
                p.setPen(QPen(SELECT_COLOR, 2))
            elif button == self._hovered:
                p.setPen(QPen(QColor("#666c75"), 1.2))
            else:
                p.setPen(QPen(QColor("#40444a"), 1))
        p.drawEllipse(center, radius, radius)

    def _icon_pen(self, p: QPainter, pressed: bool):
        color = QColor("#ffffff") if pressed else ICON_COLOR
        p.setPen(QPen(color, 1.7, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)

    def _paint_circle(self, p: QPainter, button: str, icon):
        center, radius = CIRCLES[button]
        pressed = button in self._pressed
        self._circle_style(p, button, center, radius, pressed, self._selected == button)
        self._icon_pen(p, pressed)
        icon(p, center, radius)

    def _paint_voice(self, p: QPainter):
        center, radius = CIRCLES["voice"]
        pressed = "voice" in self._pressed
        gradient = QLinearGradient(center.x(), center.y() - radius, center.x(), center.y() + radius)
        if pressed:
            gradient.setColorAt(0.0, QColor("#3f9fd4"))
            gradient.setColorAt(1.0, QColor("#1f6ea6"))
        else:
            gradient.setColorAt(0.0, QColor("#2f9bd2"))
            gradient.setColorAt(1.0, QColor("#1b699f"))
        p.setBrush(gradient)
        if self._selected == "voice":
            p.setPen(QPen(SELECT_COLOR, 2))
        elif "voice" == self._hovered:
            p.setPen(QPen(QColor("#bfe6fa"), 1.3))
        else:
            p.setPen(QPen(QColor("#1b5a87"), 1))
        p.drawEllipse(center, radius, radius)
        p.setPen(QPen(QColor("#f0f8fd"), 1.7, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(center.x() - 3.5, center.y() - 9, 7, 13), 3.5, 3.5)
        p.drawArc(QRectF(center.x() - 7, center.y() - 3, 14, 12), 180 * 16, 180 * 16)
        p.drawLine(QPointF(center.x(), center.y() + 9), QPointF(center.x(), center.y() + 13))

    def _paint_dpad(self, p: QPainter):
        center = QPointF(150, 230)
        gradient = QLinearGradient(0, 138, 0, 322)
        gradient.setColorAt(0.0, QColor("#2c2e32"))
        gradient.setColorAt(0.55, QColor("#1c1e21"))
        gradient.setColorAt(1.0, QColor("#121315"))
        p.setBrush(gradient)
        p.setPen(QPen(QColor("#3d4147"), 1))
        p.drawEllipse(center, 92, 92)

        select_pressed = "select" in self._pressed
        if select_pressed:
            p.setBrush(QColor("#2c3a44"))
            p.setPen(QPen(SELECT_COLOR, 2))
        else:
            sel_gradient = QLinearGradient(0, 190, 0, 270)
            sel_gradient.setColorAt(0.0, QColor("#2a2c30"))
            sel_gradient.setColorAt(1.0, QColor("#16171a"))
            p.setBrush(sel_gradient)
            if self._selected == "select":
                p.setPen(QPen(SELECT_COLOR, 2))
            elif self._hovered == "select":
                p.setPen(QPen(QColor("#666c75"), 1.2))
            else:
                p.setPen(QPen(QColor("#3e4249"), 1))
        p.drawEllipse(center, 40, 40)

        for button, points, pos in (
            ("up", [(-8, 6), (8, 6), (0, -6)], QPointF(150, 152)),
            ("down", [(-8, -6), (8, -6), (0, 6)], QPointF(150, 308)),
            ("left", [(6, -8), (6, 8), (-6, 0)], QPointF(72, 230)),
            ("right", [(-6, -8), (-6, 8), (6, 0)], QPointF(228, 230)),
        ):
            pressed = button in self._pressed
            hovered = button == self._hovered
            if pressed:
                p.setBrush(QColor("#2c3a44"))
                p.setPen(QPen(SELECT_COLOR, 1.6))
            elif self._selected == button:
                p.setBrush(QColor(61, 174, 233, 36))
                p.setPen(QPen(SELECT_COLOR, 1.6))
            elif hovered:
                p.setBrush(QColor(255, 255, 255, 14))
                p.setPen(QPen(QColor("#666c75"), 1.2))
            else:
                p.setBrush(Qt.NoBrush)
                p.setPen(Qt.NoPen)
            if p.pen().style() != Qt.NoPen:
                p.drawEllipse(pos, 22, 22)
            p.setBrush(QColor("#ffffff") if pressed else (ICON_COLOR if not hovered else QColor("#eceff2")))
            p.setPen(Qt.NoPen)
            p.drawPolygon(QPolygonF([QPointF(pos.x() + dx, pos.y() + dy) for dx, dy in points]))

    def _paint_rocker(self, p: QPainter):
        gradient = QLinearGradient(ROCKER.topLeft(), ROCKER.bottomLeft())
        gradient.setColorAt(0.0, QColor("#2b2d31"))
        gradient.setColorAt(0.5, QColor("#1c1e21"))
        gradient.setColorAt(1.0, QColor("#2b2d31"))
        p.setBrush(gradient)
        selected = self._selected in ("volup", "voldown")
        hovered = self._hovered in ("volup", "voldown")
        if selected:
            p.setPen(QPen(SELECT_COLOR, 2))
        elif hovered:
            p.setPen(QPen(QColor("#666c75"), 1.2))
        else:
            p.setPen(QPen(QColor("#40444a"), 1))
        p.drawRoundedRect(ROCKER, 26, 26)

        middle = ROCKER.center().y()
        p.setPen(QPen(QColor("#101114"), 1))
        p.drawLine(QPointF(ROCKER.left() + 4, middle), QPointF(ROCKER.right() - 4, middle))

        for button, y in (("volup", ROCKER.top() + 23), ("voldown", ROCKER.bottom() - 23)):
            pressed = button in self._pressed
            if pressed:
                p.setBrush(QColor(61, 174, 233, 46))
                p.setPen(Qt.NoPen)
                p.drawEllipse(QPointF(150, y), 18, 18)
            if self._selected == button:
                p.setPen(QPen(QColor(61, 174, 233, 70), 5))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(150, y), 20, 20)
            p.setPen(QPen(QColor("#ffffff") if pressed else ICON_COLOR, 1.8, Qt.SolidLine, Qt.RoundCap))
            if button == "volup":
                p.drawLine(QPointF(150, y - 6), QPointF(150, y + 6))
                p.drawLine(QPointF(144, y), QPointF(156, y))
            else:
                p.drawLine(QPointF(144, y), QPointF(156, y))

    def _paint_app(self, p: QPainter, button: str):
        rect = APPS[button]
        (top, bottom), text_color, label = APP_STYLE[button]
        gradient = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        gradient.setColorAt(0.0, QColor(top))
        gradient.setColorAt(1.0, QColor(bottom))
        p.setBrush(gradient)
        pressed = button in self._pressed
        if pressed or self._selected == button:
            p.setPen(QPen(SELECT_COLOR, 2))
        elif button == self._hovered:
            p.setPen(QPen(QColor("#d9dde2"), 1.2))
        else:
            p.setPen(QPen(QColor("#3c4046"), 1))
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
        font.setLetterSpacing(QFont.AbsoluteSpacing, 1.8)
        p.setFont(font)
        p.setPen(QPen(ICON_MUTED))
        p.drawText(QRectF(0, 626, WIDTH, 20), Qt.AlignCenter, "fire tv")
        # amazon smile
        p.setPen(QPen(QColor("#e8912a"), 1.8, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        path = QPainterPath()
        path.moveTo(133, 646)
        path.cubicTo(145, 654, 158, 654, 166, 647)
        p.drawPath(path)
        p.drawLine(QPointF(166, 647), QPointF(161, 646))
        p.drawLine(QPointF(166, 647), QPointF(163, 651))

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
        p.setBrush(ICON_COLOR)
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(c.x() + 6, c.y() - 7), QPointF(c.x() + 6, c.y() + 7), QPointF(c.x() - 2, c.y())]))
        p.drawPolygon(QPolygonF([QPointF(c.x() - 2, c.y() - 7), QPointF(c.x() - 2, c.y() + 7), QPointF(c.x() - 10, c.y())]))

    def _icon_fastforward(self, p: QPainter, c: QPointF, r: float):
        p.setBrush(ICON_COLOR)
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(c.x() - 6, c.y() - 7), QPointF(c.x() - 6, c.y() + 7), QPointF(c.x() + 2, c.y())]))
        p.drawPolygon(QPolygonF([QPointF(c.x() + 2, c.y() - 7), QPointF(c.x() + 2, c.y() + 7), QPointF(c.x() + 10, c.y())]))

    def _icon_playpause(self, p: QPainter, c: QPointF, r: float):
        p.setBrush(ICON_COLOR)
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(c.x() - 5, c.y() - 7), QPointF(c.x() - 5, c.y() + 7), QPointF(c.x() + 3, c.y())]))
        p.drawRoundedRect(QRectF(c.x() + 5, c.y() - 7, 2.6, 14), 1.2, 1.2)

    def _icon_mute(self, p: QPainter, c: QPointF, r: float):
        p.setBrush(ICON_COLOR)
        p.setPen(QPen(ICON_COLOR, 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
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