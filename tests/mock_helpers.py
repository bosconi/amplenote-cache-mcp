"""Shared mock helpers for tests that need a mock DatabaseConnection."""

import sqlite3

from contextlib import contextmanager
from unittest.mock import Mock


def mock_db_connection_from_conn(conn: sqlite3.Connection) -> Mock:
    """Create a mock DatabaseConnection that wraps a real sqlite3.Connection.

    Supports both the legacy get_readonly_connection() API and the
    new readonly_cursor() context manager.
    """
    mock = Mock()
    mock.get_readonly_connection.return_value = conn

    @contextmanager
    def _readonly_cursor():
        yield conn.cursor()

    mock.readonly_cursor = _readonly_cursor
    return mock


def mock_db_connection_from_factory(factory) -> Mock:
    """Create a mock DatabaseConnection backed by a factory that produces fresh connections.

    Each call to get_readonly_connection() or readonly_cursor() invokes the factory
    to get a new connection, matching tests that need isolated connections per call.
    """
    mock = Mock()
    mock.get_readonly_connection.side_effect = factory

    @contextmanager
    def _readonly_cursor():
        conn = factory()
        try:
            yield conn.cursor()
        finally:
            conn.close()

    mock.readonly_cursor = _readonly_cursor
    return mock
