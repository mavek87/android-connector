"""Tests for the ScrcpySession QProcess wrapper."""

import time


def wait_for(app, predicate, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return False


def test_session_runs_program_and_captures_output(qapp):
    from android_connector.scrcpy import ScrcpySession

    session = ScrcpySession()
    results = []
    session.finished.connect(lambda code, out: results.append((code, out)))
    session.start(["-c", "echo hello-scrcpy"], program="/bin/sh")
    assert session.is_running()
    assert wait_for(qapp, lambda: bool(results))
    code, out = results[0]
    assert code == 0
    assert "hello-scrcpy" in out
    assert not session.is_running()


def test_session_reports_nonzero_exit(qapp):
    from android_connector.scrcpy import ScrcpySession

    session = ScrcpySession()
    results = []
    session.finished.connect(lambda code, out: results.append((code, out)))
    session.start(["-c", "echo boom >&2; exit 3"], program="/bin/sh")
    assert wait_for(qapp, lambda: bool(results))
    assert results[0][0] == 3


def test_session_stop_terminates_running_process(qapp):
    from android_connector.scrcpy import ScrcpySession

    session = ScrcpySession()
    results = []
    session.finished.connect(lambda code, out: results.append((code, out)))
    session.start(["-c", "sleep 30"], program="/bin/sh")
    assert session.is_running()
    session.stop(grace_ms=500)
    assert wait_for(qapp, lambda: bool(results))
    assert not session.is_running()


def test_session_missing_program_emits_error_and_cleans_up(qapp):
    from android_connector.scrcpy import ScrcpySession

    session = ScrcpySession()
    errors = []
    session.error_occurred.connect(errors.append)
    session.start(["--version"], program="/nonexistent/binary/scrcpy-missing")
    assert wait_for(qapp, lambda: bool(errors))
    assert not session.is_running()
    assert session._process is None
