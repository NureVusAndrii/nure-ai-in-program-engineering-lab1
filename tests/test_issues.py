"""Зріз A: створення й читання. Сценарії T01, T02, T03, T13."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def test_t01_create_minimal_body(client):
    r = client.post("/issues", json={"title": "Typo on page"})
    assert r.status_code == 201
    issue = r.json()
    assert issue["id"] > 0
    assert issue["status"] == "OPEN"
    assert issue["priority"] == "medium"
    assert issue["description"] == ""
    assert issue["assignee_id"] is None
    assert issue["created_at"].endswith("Z")  # NFR-06


@pytest.mark.parametrize(
    ("title", "code"),
    [
        ("  ab  ", 422),          # 2 символи після trim
        ("  abc  ", 201),         # 3 символи після trim
        ("x" * 120, 201),
        ("x" * 121, 422),
    ],
)
def test_t02_title_length_after_trim(client, title, code):
    r = client.post("/issues", json={"title": title})
    assert r.status_code == code
    if code == 201:
        assert r.json()["title"] == title.strip()
    else:
        assert r.json()["error"]["details"] == [
            {"field": "title", "reason": "length_out_of_range"}
        ]
        assert client.get("/issues").json() == []


def test_description_boundaries(client):
    assert client.post("/issues", json={"title": "abc", "description": "d" * 2000}).status_code == 201
    assert client.post("/issues", json={"title": "abc", "description": "d" * 2001}).status_code == 422


@pytest.mark.parametrize("field", ["status", "id", "created_at", "assignee_id", "foo"])
def test_create_rejects_server_and_unknown_fields(client, field):
    r = client.post("/issues", json={"title": "abc", field: 1})
    assert r.status_code == 422
    assert {"field": field, "reason": "unknown_field"} in r.json()["error"]["details"]


def test_create_error_body_lists_all_fields(client):
    r = client.post("/issues", json={"title": " ab ", "priority": "High", "status": "CLOSED"})
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert {"field": "title", "reason": "length_out_of_range"} in err["details"]
    assert {"field": "priority", "reason": "invalid_enum"} in err["details"]
    assert {"field": "status", "reason": "unknown_field"} in err["details"]


def test_t03_list_and_detail_match_created(client, make_issue):
    first = make_issue(title="First issue")
    second = make_issue(title="Second issue", priority="high")
    assert client.get("/issues").json() == [first, second]
    assert client.get(f"/issues/{second['id']}").json() == second


def test_t03_unknown_id_404(client):
    r = client.get("/issues/999")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "ISSUE_NOT_FOUND"


def test_non_integer_id_422(client):
    assert client.get("/issues/abc").status_code == 422


def test_t13_data_survives_restart(db_path):
    with TestClient(create_app(db_path)) as c1:
        created = c1.post("/issues", json={"title": "Persisted"}).json()
    with TestClient(create_app(db_path)) as c2:  # повторна ініціалізація тієї ж БД
        assert c2.get(f"/issues/{created['id']}").json() == created
        assert c2.get("/users").json() == [
            {"id": 1, "name": "Agent A"},
            {"id": 2, "name": "Agent B"},
        ]


def test_non_integer_id_error_names_path_field(client):
    assert client.get("/issues/abc").json()["error"]["details"] == [
        {"field": "id", "reason": "invalid_type"}
    ]


@pytest.mark.parametrize("field", ["title", "description", "priority"])
def test_create_null_not_allowed(client, field):
    r = client.post("/issues", json={"title": "abc", field: None})
    assert r.status_code == 422
    assert r.json()["error"]["details"] == [{"field": field, "reason": "null_not_allowed"}]
