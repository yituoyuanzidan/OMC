
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget


class PauseOverlay(QWidget):
    def __init__(self, parent=None, size=88, text=""):
        super().__init__(parent)
        self._size = int(size)
        self._text = text or ""
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background:transparent;")
        self.hide()

    def set_text(self, text):
        self._text = text or ""
        self.update()

    def set_active(self, on):
        on = bool(on)
        if on:
            self.raise_()
            self.show()
        else:
            self.hide()

    def fit(self, size=None):
        p = self.parentWidget()
        if p is None:
            return
        self.setGeometry(0, 0, p.width(), p.height())
        if size is None:
            short = min(p.width(), p.height())


            self._size = int(max(92, min(180, short * 0.16)))
        else:
            self._size = int(size)

    def paintEvent(self, ev):
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing, True)
            w = self.width()
            h = self.height()
            cx = w / 2.0
            cy = h / 2.0

            limit = min(w, h) / 2.0 - (44.0 if self._text else 6.0)
            r = max(24.0, min(float(self._size), limit))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 140))
            p.drawEllipse(QPointF(cx, cy), r, r)
            bw = r * 0.23
            bh = r * 0.86
            gap = r * 0.24
            p.setBrush(QColor(255, 255, 255, 240))
            p.drawRoundedRect(
                QRectF(cx - gap / 2.0 - bw, cy - bh / 2.0, bw, bh),
                bw / 2.6, bw / 2.6)
            p.drawRoundedRect(
                QRectF(cx + gap / 2.0, cy - bh / 2.0, bw, bh),
                bw / 2.6, bw / 2.6)

            if self._text and h > 120:
                p.setPen(QColor(255, 255, 255, 225))
                f = p.font()
                f.setBold(True)
                f.setPixelSize(int(max(14, min(24, h * 0.045))))
                p.setFont(f)
                ty = cy + r + 6
                p.drawText(QRectF(0, ty, w, max(18.0, h - ty - 4)),
                           Qt.AlignHCenter | Qt.AlignTop, self._text)
        finally:
            p.end()


class PauseHost(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.overlay = PauseOverlay(self)
        self._paused = False

    def set_paused(self, on):
        self._paused = bool(on)
        self.overlay.fit()
        self.overlay.set_active(self._paused)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.overlay.fit()
