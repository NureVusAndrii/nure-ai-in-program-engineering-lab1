"""Бізнес-правила (docs/requirements.md §7–§10). HTTP-коди тут не формуються."""

from datetime import datetime, timezone

from app import database
from app.errors import InvalidTransition, IssueClosed, IssueNotFound
from app.schemas import CommentCreate, IssueCreate, IssueUpdate, StatusUpdate

# Дозволені переходи (§7 T-02, T-03, T-06); no-op — окрема гілка; решта — 409.
_ALLOWED_TRANSITIONS = {("OPEN", "IN_PROGRESS"), ("OPEN", "CLOSED"), ("IN_PROGRESS", "CLOSED")}
# Поля, які змінює PATCH /issues/{id} (§6); порядок збігається з UPDATE в update_issue.
_EDITABLE = ("title", "description", "priority", "assignee_id")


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

    def list_issues(self, status: str | None = None, priority: str | None = None) -> list[dict]:
        """Фільтри разом — логічне AND (FR-02); для малого набору — фільтрація в Python."""
        conn = self._conn()
        try:
            rows = conn.execute("SELECT * FROM issues ORDER BY created_at, id").fetchall()
        finally:
            conn.close()
        issues = (dict(r) for r in rows)
        return [i for i in issues if matches_status(i, status) and matches_priority(i, priority)]

    def update_issue(self, issue_id: int, data: IssueUpdate) -> dict:
        """PATCH /issues/{id}: змінює лише передані поля (§8 P-01–P-09).

        BEGIN IMMEDIATE re-читає статус перед записом — атомарність §8.
        """
        changes = data.changes()
        conn = self._conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM issues WHERE id = ?", (issue_id,)).fetchone()
            if row is None:
                raise IssueNotFound(issue_id)
            if row["status"] == "CLOSED":
                raise IssueClosed(issue_id)
            # Фіксований UPDATE: відсутні поля отримують поточні значення (P-01).
            new = {col: changes.get(col, row[col]) for col in _EDITABLE}
            conn.execute(
                "UPDATE issues SET title = ?, description = ?, priority = ?, assignee_id = ?"
                " WHERE id = ?",
                (*[new[col] for col in _EDITABLE], issue_id),
            )
            result = self._get(conn, issue_id)
            conn.execute("COMMIT")
            return result
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def update_status(self, issue_id: int, data: StatusUpdate) -> dict:
        """PATCH /issues/{id}/status: переходи за матрицею §7 T-01…T-09."""
        conn = self._conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM issues WHERE id = ?", (issue_id,)).fetchone()
            if row is None:
                raise IssueNotFound(issue_id)
            current, requested = row["status"], data.status
            if current == requested:  # T-01, T-05, T-09: повтор — успіх без змін
                conn.execute("COMMIT")
                return dict(row)
            if (current, requested) not in _ALLOWED_TRANSITIONS:
                raise InvalidTransition(current, requested)
            conn.execute("UPDATE issues SET status = ? WHERE id = ?", (requested, issue_id))
            result = self._get(conn, issue_id)
            conn.execute("COMMIT")
            return result
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def add_comment(self, issue_id: int, data: CommentCreate) -> dict:
        """Коментар дозволений і для CLOSED (§7.1); відсутня заявка -> IssueNotFound."""
        conn = self._conn()
        try:
            conn.execute("BEGIN IMMEDIATE")
            self._get(conn, issue_id)
            cur = conn.execute(
                "INSERT INTO comments (issue_id, author_id, text, created_at)"
                " VALUES (?, ?, ?, ?)",
                (issue_id, data.author_id, data.text, _now()),
            )
            row = conn.execute("SELECT * FROM comments WHERE id = ?", (cur.lastrowid,)).fetchone()
            conn.execute("COMMIT")
            return dict(row)
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def list_comments(self, issue_id: int) -> list[dict]:
        conn = self._conn()
        try:
            self._get(conn, issue_id)
            rows = conn.execute(
                "SELECT * FROM comments WHERE issue_id = ? ORDER BY created_at, id",
                (issue_id,),
            ).fetchall()
        finally:
            conn.close()
        return [dict(r) for r in rows]


# --- Зріз D: предикати фільтрації (мікроексперимент ЛР2, крок 6) ---
# Контракт: value=None — «не фільтрувати»; інакше точне порівняння (регістр важливий).
# Чисті функції: вхід не змінюють, до БД не звертаються.


def matches_status(issue: dict, value: str | None) -> bool:
    return value is None or issue["status"] == value


def matches_priority(issue: dict, value: str | None) -> bool:
    if value is None:
        return True
    return issue["priority"] == value
