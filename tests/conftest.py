"""Shared pytest fixtures."""

import pytest


@pytest.fixture(scope="session")
def qapp():
    """Provide a QCoreApplication instance for QThread/signal-based tests."""
    from PyQt6.QtCore import QCoreApplication

    app = QCoreApplication.instance()
    if app is None:
        app = QCoreApplication([])
    return app
