"""Static UI resources: package-resource loaders and drawn icons."""

from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap


def load_resource(name: str) -> str:
    """Load a static resource shipped inside the package (style.qss, help.html)."""
    return (Path(__file__).parent / name).read_text(encoding="utf-8")


def load_stylesheet() -> str:
    return load_resource("style.qss")


def make_android_tray_icon(active: bool = False, size: int = 64) -> QIcon:
    """Draw the Android robot head icon: white when idle, Android green when active.

    Rendered at high resolution so it stays crisp on HiDPI displays.
    """
    s = size / 32.0  # design grid is 32x32, scaled to the requested size
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)

    color = QColor("#3ddc84") if active else QColor("#f2f2f2")

    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    ant_pen = QPen(color, 2.3 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
    p.setPen(ant_pen)
    p.drawLine(QPointF(11.0 * s, 12.0 * s), QPointF(7.8 * s, 6.2 * s))
    p.drawLine(QPointF(21.0 * s, 12.0 * s), QPointF(24.2 * s, 6.2 * s))

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    dome = QPainterPath()
    dome.moveTo(4.0 * s, 24.5 * s)
    dome.arcTo(QRectF(4.0 * s, 10.5 * s, 24.0 * s, 28.0 * s), 0.0, 180.0)
    dome.closeSubpath()
    p.drawPath(dome)

    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
    p.drawEllipse(QPointF(11.2 * s, 19.2 * s), 1.8 * s, 1.8 * s)
    p.drawEllipse(QPointF(20.8 * s, 19.2 * s), 1.8 * s, 1.8 * s)

    p.end()
    return QIcon(pix)


def get_app_icon() -> QIcon:
    """Resolve the application icon from theme or fall back to the built-in Android icon."""
    for name in ("android-connector", "scrcpy"):
        theme_icon = QIcon.fromTheme(name)
        if not theme_icon.isNull():
            return theme_icon
    return make_android_tray_icon(active=True)
