"""Бізнес-правила (docs/requirements.md §7–§10). HTTP-коди тут не формуються."""

from app import database


class IssueService:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def _conn(self):
        return database.connect(self.db_path)

    def list_users(self) -> list[dict]:
        conn = self._conn()
        try:
            rows = conn.execute("SELECT id, name FROM users ORDER BY id").fetchall()
        finally:
            conn.close()
        return [dict(r) for r in rows]
