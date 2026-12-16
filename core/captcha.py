
import random


CHARS = "ABCDEFGHJKMNPQRTUVWXY346789"


def new_code(n=4):
    return "".join(random.choice(CHARS) for _ in range(n))


def render(code, w=200, h=64):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import (QColor, QFont, QPainter, QPainterPath, QPen,
                               QPixmap)

    pm = QPixmap(w, h)
    pm.fill(QColor("#0E1116"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)


    p.setPen(QPen(QColor(120, 140, 170, 55), 1))
    for i in range(-h, w, 12):
        p.drawLine(i, 0, i + h, h)


    for _ in range(110):
        p.setPen(QPen(QColor(150, 175, 205, random.randint(40, 110)), 1))
        p.drawPoint(random.randint(0, w - 1), random.randint(0, h - 1))


    from PySide6.QtGui import QFontMetrics

    step = w // (len(code) + 1)
    for i, ch in enumerate(code):
        f = QFont("Consolas")
        f.setPixelSize(random.randint(int(h * 0.40), int(h * 0.52)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(random.randint(170, 255), random.randint(185, 255),
                        random.randint(200, 255)))
        fm = QFontMetrics(f)
        tw = fm.horizontalAdvance(ch)

        base_y = (fm.ascent() - fm.descent()) / 2.0
        p.save()
        cx = step * (i + 1) + random.randint(-3, 3)
        cy = h // 2 + random.randint(-4, 4)
        p.translate(cx, cy)
        p.rotate(random.randint(-18, 18))
        p.drawText(QPointF(-tw / 2.0, base_y), ch)
        p.restore()


    path = QPainterPath()
    path.moveTo(0, random.randint(6, h - 6))
    y = h // 2
    for x in range(0, w + 20, 20):
        y = max(4, min(h - 4, y + random.randint(-12, 12)))
        path.lineTo(x, y)
    p.setPen(QPen(QColor(90, 160, 255, 130), 1))
    p.drawPath(path)
    p.end()
    return pm
