"""Бізнес-правила (docs/requirements.md §7–§10). HTTP-коди тут не формуються."""

from datetime import datetime, timezone

from app import database
from app.errors import IssueNotFound
from app.schemas import IssueCreate


def _now() -> str:
    # ISO 8601, UTC, мікросекунди, суфікс Z (NFR-06)
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


class IssueService:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def _conn(self):
        return database.connect(self.db_path)

    @staticmethod
    def _get(conn, issue_id: int) -> dict:
        row = conn.execute("SELECT * FROM issues WHERE id = ?", (issue_id,)).fetchone()
        if row is None:
            raise IssueNotFound(issue_id)
        return dict(row)

    def list_users(self) -> list[dict]:
        conn = self._conn()
        try:
            rows = conn.execute("SELECT id, name FROM users ORDER BY id").fetchall()
        finally:
            conn.close()
        return [dict(r) for r in rows]

    def create_issue(self, data: IssueCreate) -> dict:
        conn = self._conn()
        try:
            cur = conn.execute(
                "INSERT INTO issues (title, description, priority, created_at)"
                " VALUES (?, ?, ?, ?)",
                (data.title, data.description, data.priority, _now()),
            )
            return self._get(conn, cur.lastrowid)
        finally:
            conn.close()

    def get_issue(self, issue_id: int) -> dict:
        conn = self._conn()
        try:
            return self._get(conn, issue_id)
        finally:
            conn.close()

    def list_issues(self) -> list[dict]:
        conn = self._conn()
        try:
            rows = conn.execute("SELECT * FROM issues ORDER BY created_at, id").fetchall()
        finally:
            conn.close()
        return [dict(r) for r in rows]
