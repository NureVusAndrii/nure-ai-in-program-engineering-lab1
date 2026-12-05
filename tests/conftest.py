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
