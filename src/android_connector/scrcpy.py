"""scrcpy process session: QProcess lifecycle and bounded output buffering."""

from collections import deque

from PyQt6.QtCore import QObject, QProcess, pyqtSignal


class ScrcpySession(QObject):
    """Wraps the scrcpy QProcess; emits structured events instead of raw process signals."""

    started = pyqtSignal()
    error_occurred = pyqtSignal(str)
    finished = pyqtSignal(int, str)  # exit code, captured output

    def __init__(self, parent=None):
        super().__init__(parent)
        self._process: QProcess | None = None
        self._output: deque[str] = deque(maxlen=100)

    def is_running(self) -> bool:
        return self._process is not None and self._process.state() != QProcess.ProcessState.NotRunning

    def start(self, args: list[str], program: str = "scrcpy"):
        self._output.clear()
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self._process.readyReadStandardOutput.connect(self._read_output)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)
        self.started.emit()
        self._process.start(program, args)

    def stop(self, grace_ms: int = 2500):
        if not self.is_running():
            return
        assert self._process is not None
        self._process.terminate()
        if not self._process.waitForFinished(grace_ms):
            self._process.kill()

    # --------------------------------------------------------------- private

    def _read_output(self):
        if self._process is not None:
            chunk = bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="ignore")
            if chunk:
                self._output.append(chunk)

    def _on_error(self, err):
        if self._process is not None and self._process.state() == QProcess.ProcessState.NotRunning:
            self._process.deleteLater()
            self._process = None
        self.error_occurred.emit(f"Failed to start scrcpy ({err})")

    def _on_finished(self, exit_code, _exit_status):
        if self._process is not None:
            tail = bytes(self._process.readAllStandardOutput()).decode("utf-8", errors="ignore")
            if tail:
                self._output.append(tail)
            self._process.deleteLater()
            self._process = None
        self.finished.emit(exit_code, "".join(self._output).strip())
