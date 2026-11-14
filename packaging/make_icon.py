"""Draws the ByteBell Code icon (black tile, cyan </>) as PNG and Windows .ico. No fonts needed.
Usage: python packaging/make_icon.py"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtCore import QPointF, QRectF, Qt  # noqa: E402
from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def draw(size):
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size
    p.setBrush(QColor("#0D1112"))
    p.setPen(QPen(QColor("#00E5FF"), s * 0.045))
    p.drawRoundedRect(QRectF(s * 0.06, s * 0.06, s * 0.88, s * 0.88), s * 0.2, s * 0.2)
    pen = QPen(QColor("#00E5FF"), s * 0.075, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPolyline([QPointF(s * .36, s * .30), QPointF(s * .20, s * .50), QPointF(s * .36, s * .70)])
    p.drawPolyline([QPointF(s * .64, s * .30), QPointF(s * .80, s * .50), QPointF(s * .64, s * .70)])
    p.setPen(QPen(QColor("#EDF2F4"), s * 0.06, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(QPointF(s * .55, s * .26), QPointF(s * .45, s * .74))
    p.end()
    return img


def main():
    app = QGuiApplication(sys.argv)  # noqa: F841 - Qt needs it alive
    (ROOT / "bytebellcode" / "assets").mkdir(exist_ok=True)
    draw(256).save(str(ROOT / "bytebellcode" / "assets" / "icon.png"))
    ico = ROOT / "packaging" / "windows" / "icon.ico"
    ico.parent.mkdir(parents=True, exist_ok=True)
    # Qt's ICO writer stores a single image; 256x256 is accepted by every Windows version since Vista
    ok = draw(256).save(str(ico), "ICO")
    print("icon.png written; icon.ico", "written" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
