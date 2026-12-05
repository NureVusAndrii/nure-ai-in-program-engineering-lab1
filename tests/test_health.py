from fastapi.testclient import TestClient

from app.main import create_app


def test_health_ok(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_users_directory(client):
    assert client.get("/users").json() == [
        {"id": 1, "name": "Agent A"},
        {"id": 2, "name": "Agent B"},
    ]


def test_reinit_does_not_duplicate_users(db_path):
    create_app(db_path)
    with TestClient(create_app(db_path)) as c:
        assert len(c.get("/users").json()) == 2
