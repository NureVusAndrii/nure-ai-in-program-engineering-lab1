"""SQLite: схема, з'єднання, початкове заповнення (docs/architecture.md §2)."""

import os
import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = "data/issues.db"

USERS = ((1, "Agent A"), (2, "Agent B"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS issues (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT NOT NULL CHECK (length(title) BETWEEN 3 AND 120),
    description TEXT NOT NULL DEFAULT '' CHECK (length(description) <= 2000),
    status      TEXT NOT NULL DEFAULT 'OPEN'
                CHECK (status IN ('OPEN', 'IN_PROGRESS', 'CLOSED')),
    priority    TEXT NOT NULL DEFAULT 'medium'
                CHECK (priority IN ('low', 'medium', 'high')),
    assignee_id INTEGER NULL REFERENCES users(id),
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_id   INTEGER NOT NULL REFERENCES issues(id),
    author_id  INTEGER NOT NULL REFERENCES users(id),
    text       TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 1000),
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_issues_filter ON issues(status, priority);
CREATE INDEX IF NOT EXISTS idx_comments_issue ON comments(issue_id, created_at, id);
"""


def resolve_db_path(db_path: str | None = None) -> str:
    """Явний шлях > ISSUES_DB_PATH > data/issues.db (NFR-03)."""
    return db_path or os.environ.get("ISSUES_DB_PATH") or DEFAULT_DB_PATH


def connect(db_path: str) -> sqlite3.Connection:
    # isolation_level=None: транзакції відкриваються явно (BEGIN IMMEDIATE).
    conn = sqlite3.connect(db_path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")  # вмикається для кожного з'єднання
    return conn


def init_db(db_path: str) -> None:
    """Створює таблиці й двох користувачів; повторний виклик нічого не дублює."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    try:
        conn.executescript(SCHEMA)
        conn.executemany(
            "INSERT OR IGNORE INTO users (id, name) VALUES (?, ?)", USERS
        )
    finally:
        conn.close()
