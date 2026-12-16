"""Static UI resources: stylesheet loader, help content, and drawn icons."""

from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

HELP_HTML = """
<style>
  body { color: #e8eaed; font-family: Ubuntu, Cantarell, sans-serif; font-size: 13px; line-height: 1.45; }
  h3 { color: #6ea8fe; margin-top: 12px; margin-bottom: 4px; }
  p, li { color: #d4d8df; }
  code { background-color: #2a2c34; padding: 1px 5px; border-radius: 4px; color: #ffd580; }
  ol, ul { margin-top: 4px; padding-left: 20px; }
</style>

<h3>1. What is the "Pair..." button for?</h3>
<p>
  <b>Pair...</b> is the Wi-Fi equivalent of Bluetooth pairing (replacing the USB
  <i>"Allow USB debugging?"</i> prompt). You only need it <b>once per new Android device</b>
  when connecting wirelessly for the first time. After pairing with the 6-digit code,
  the device remembers this PC permanently.
</p>

<h3>2. First-time setup on a new Android device</h3>
<ol>
  <li>
    Open <b>Settings → About phone / tablet → Software information</b> and tap
    <b>Build number 7 times</b> to unlock <i>Developer options</i>.
  </li>
  <li>Go to <b>Settings → Developer options</b> and enable:
    <ul>
      <li><b>USB debugging</b> (for USB cable connection)</li>
      <li><b>Wireless debugging</b> (for Wi-Fi connection)</li>
    </ul>
  </li>
</ol>

<h3>3. Connecting via USB cable (easiest)</h3>
<ol>
  <li>
    Plug the Android device into your PC with a USB data cable and tap <b>Allow</b>
    on the device prompt.
  </li>
  <li>Click <b>Start Screen</b> — USB is automatically prioritized over Wi-Fi.</li>
</ol>

<h3>4. Connecting via Wi-Fi (cable-free)</h3>
<ol>
  <li>
    <i>First time only:</i> On the device, open
    <b>Wireless debugging → Pair device with pairing code</b>. Keep the popup open,
    click <b>Pair...</b> in Android Connector, enter IP, pairing port and 6-digit code,
    then click <b>OK</b>.
  </li>
  <li>
    Enter the device <b>IP</b> and main <b>Port</b> shown at the top of the
    <i>Wireless debugging</i> screen and click <b>Start Screen</b>.
  </li>
  <li>
    If <i>Auto-pin port</i> is enabled in <b>Settings</b>, Android Connector automatically
    switches the device to the fixed ADB port (default <code>5555</code>) so you won't
    need to check the port again until the device reboots.
  </li>
</ol>

<h3>5. Everyday tips</h3>
<ul>
  <li>
    <b>Tray icon:</b> Closing the window with <b>X</b> hides it to the top bar tray icon
    (green = active, white = idle). Use <b>Quit</b> in the tray menu to exit completely.
  </li>
  <li><b>Minimize (—):</b> Keeps the window minimized in the dock with its Android icon.</li>
  <li>
    <b>Wake screen:</b> If the device goes to sleep, click <b>Wake Screen</b>
    (or right-click / press <code>Alt+P</code> inside the mirrored window).
  </li>
</ul>
"""

def load_stylesheet() -> str:
    """Load the dark theme QSS shipped with the package (style.qss resource)."""
    return (Path(__file__).parent / "style.qss").read_text(encoding="utf-8")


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
