"""Small SQLite store for optional local Team Radio history."""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path


class TeamRadioHistory:
    def __init__(self, db_path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @contextmanager
    def _connect(self):
        """Yield a SQLite connection and always close its file handle.

        sqlite3.Connection's own context manager only commits or rolls back;
        it does not close the connection. Explicitly closing here prevents
        radio.db from remaining locked on Windows after an operation ends.
        """
        db = sqlite3.connect(str(self.db_path), timeout=5)
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def _initialize(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS team_radio (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    language TEXT NOT NULL,
                    driver_text TEXT NOT NULL,
                    alex_text TEXT NOT NULL
                )
            """)

    def add(self, driver_text, alex_text, language="Auto"):
        with self._connect() as db:
            db.execute(
                "INSERT INTO team_radio(created_at, language, driver_text, alex_text) VALUES (?, ?, ?, ?)",
                (datetime.now().isoformat(timespec="seconds"), str(language),
                 str(driver_text), str(alex_text))
            )

    def recent(self, limit=50):
        with self._connect() as db:
            rows = db.execute(
                "SELECT created_at, language, driver_text, alex_text "
                "FROM team_radio ORDER BY id DESC LIMIT ?",
                (max(1, min(500, int(limit))),)
            ).fetchall()
        return list(reversed(rows))

    def clear(self):
        with self._connect() as db:
            db.execute("DELETE FROM team_radio")
