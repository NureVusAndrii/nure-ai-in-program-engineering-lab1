import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

WORKING_DB = Path(__file__).resolve().parents[1] / "data" / "issues.db"


def _digest(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


@pytest.fixture(scope="session", autouse=True)
def working_db_untouched():
    """NFR-03: робоча база не створюється і не змінюється під час прогону."""
    before = _digest(WORKING_DB)
    yield
    assert _digest(WORKING_DB) == before


@pytest.fixture
def db_path(tmp_path) -> str:
    return str(tmp_path / "test.db")


@pytest.fixture
def client(db_path):
    with TestClient(create_app(db_path)) as c:
        yield c


@pytest.fixture
def make_issue(client):
    def _make(**fields):
        body = {"title": "Login fails", **fields}
        r = client.post("/issues", json=body)
        assert r.status_code == 201, r.text
        return r.json()

    return _make


# --- ЛР4 (FR-08) -------------------------------------------------------------------


@pytest.fixture
def triage_app(db_path):
    """Фабрика клієнта з заданим провайдером (новий MockLLM на кожен тест) і режимом."""
    clients = []

    def _make(provider=None, mode="basic"):
        c = TestClient(create_app(db_path, provider=provider, triage_mode=mode))
        c.__enter__()
        clients.append(c)
        return c

    yield _make
    for c in clients:
        c.__exit__(None, None, None)


def create_with_comment(client, description, title="Навчальна заявка"):
    """Заявка з коментарем і знімок її стану для перевірки незмінності (AC-08-06)."""
    issue = client.post("/issues", json={"title": title, "description": description}).json()
    client.post(f"/issues/{issue['id']}/comments", json={"author_id": 1, "text": "Перевірено"})
    return issue["id"], snapshot(client, issue["id"])


def snapshot(client, issue_id):
    return (client.get(f"/issues/{issue_id}").json(),
            client.get(f"/issues/{issue_id}/comments").json())
