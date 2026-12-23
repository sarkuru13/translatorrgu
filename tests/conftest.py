"""Keep all SQLite-backed tests away from user data, including Streamlit reruns."""

import sqlite3
from pathlib import Path

import pytest

from src import reviews


@pytest.fixture(autouse=True)
def isolated_sqlite(tmp_path, monkeypatch):
    connect = sqlite3.connect
    root = tmp_path.resolve()

    def guarded_connect(database, *args, **kwargs):
        if database != ":memory:" and not Path(database).resolve().is_relative_to(root):
            raise AssertionError(f"Test tried to access a non-test database: {database}")
        return connect(database, *args, **kwargs)

    monkeypatch.setattr(sqlite3, "connect", guarded_connect)
    monkeypatch.setattr(reviews, "REVIEWS_DB", root / "reviews.sqlite")
