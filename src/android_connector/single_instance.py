"""Single-instance enforcement via a local socket: a second launch focuses the running one."""

from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstance(QObject):
    """Locks the app to one instance; emits client_connected when another launch tries to start."""

    client_connected = pyqtSignal()

    def __init__(self, key: str, parent=None):
        super().__init__(parent)
        self._key = key
        self._server: QLocalServer | None = None

    def try_focus_existing(self) -> bool:
        """Return True if another instance is already running (it was asked to focus itself)."""
        probe = QLocalSocket()
        probe.connectToServer(self._key)
        if probe.waitForConnected(250):
            probe.write(b"SHOW")
            probe.waitForBytesWritten(250)
            probe.disconnectFromServer()
            return True
        return False

    def start(self):
        QLocalServer.removeServer(self._key)
        self._server = QLocalServer(self)
        self._server.listen(self._key)
        self._server.newConnection.connect(self._handle_connection)

    def _handle_connection(self):
        sock = self._server.nextPendingConnection()
        if sock is not None:
            sock.waitForReadyRead(200)
            sock.close()
            sock.deleteLater()
        self.client_connected.emit()
