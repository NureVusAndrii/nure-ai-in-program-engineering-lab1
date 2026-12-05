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


# --- Зріз B: зміни й стани (T07–T10, T14) ---


def test_t07_patch_changes_single_field(client, make_issue):
    """AC-04-01: змінюється лише передане поле, решта без змін."""
    issue = make_issue(priority="medium")
    r = client.patch(f"/issues/{issue['id']}", json={"priority": "high"})
    assert r.status_code == 200
    upd = r.json()
    assert upd["priority"] == "high"
    assert upd["title"] == issue["title"]
    assert upd["status"] == "OPEN"
    assert upd["assignee_id"] is None


def test_t14_patch_empty_body_422(client, make_issue):
    """AC-04-03: порожнє тіло → 422 empty_update."""
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}", json={})
    assert r.status_code == 422
    assert {"field": "body", "reason": "empty_update"} in r.json()["error"]["details"]


def test_t14_patch_status_field_rejected(client, make_issue):
    """AC-04-04: status у тілі PATCH → 422 unknown_field; статус не змінився."""
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}", json={"status": "CLOSED"})
    assert r.status_code == 422
    assert {"field": "status", "reason": "unknown_field"} in r.json()["error"]["details"]
    assert client.get(f"/issues/{issue['id']}").json()["status"] == "OPEN"


def test_t07_patch_null_title_not_allowed(client, make_issue):
    """AC-04-05: явний null для title → 422 null_not_allowed."""
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}", json={"title": None})
    assert r.status_code == 422
    assert {"field": "title", "reason": "null_not_allowed"} in r.json()["error"]["details"]


def test_t07_patch_not_found_404(client):
    """AC-04-07: заявки немає → 404."""
    r = client.patch("/issues/999", json={"priority": "high"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "ISSUE_NOT_FOUND"


def test_t07_patch_mixed_valid_invalid_is_atomic(client, make_issue):
    """AC-04-02: змішані валідні й невалідні поля → 422; жодну зміну не збережено."""
    issue = make_issue(priority="medium")
    r = client.patch(f"/issues/{issue['id']}", json={"priority": "high", "title": "ab"})
    assert r.status_code == 422
    assert {"field": "title", "reason": "length_out_of_range"} in r.json()["error"]["details"]
    assert client.get(f"/issues/{issue['id']}").json()["priority"] == "medium"
    assert client.get(f"/issues/{issue['id']}").json()["title"] == issue["title"]


@pytest.mark.parametrize("body", [{"foo": 1}, {"id": 5}, {"created_at": "x"}])
def test_t14_patch_unknown_field_422(client, make_issue, body):
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}", json=body)
    assert r.status_code == 422
    assert r.json()["error"]["details"] == [{"field": next(iter(body)), "reason": "unknown_field"}]
    assert client.get(f"/issues/{issue['id']}").json() == issue


@pytest.mark.parametrize("field", ["title", "description", "priority"])
def test_t07_null_not_allowed_for_all_non_nullable(client, make_issue, field):
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}", json={field: None})
    assert r.json()["error"]["details"] == [{"field": field, "reason": "null_not_allowed"}]
    assert client.get(f"/issues/{issue['id']}").json() == issue


def test_t09_allowed_transitions(client, make_issue):
    """AC-05-01, 05-03: T-02 OPEN→IN_PROGRESS, T-06 IN_PROGRESS→CLOSED."""
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}/status", json={"status": "IN_PROGRESS"})
    assert r.status_code == 200
    assert r.json()["status"] == "IN_PROGRESS"
    r = client.patch(f"/issues/{issue['id']}/status", json={"status": "CLOSED"})
    assert r.status_code == 200
    assert r.json()["status"] == "CLOSED"


def test_t09_open_to_closed_direct(client, make_issue):
    """AC-05-02: T-03 OPEN→CLOSED без проміжного кроку."""
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}/status", json={"status": "CLOSED"})
    assert r.status_code == 200
    assert r.json()["status"] == "CLOSED"


def test_t10_forbidden_transitions(client, make_issue):
    """AC-05-04, 05-05: T-04 IN_PROGRESS→OPEN і T-07 CLOSED→OPEN → 409."""
    issue = make_issue()
    client.patch(f"/issues/{issue['id']}/status", json={"status": "IN_PROGRESS"})
    # T-04: IN_PROGRESS → OPEN
    r = client.patch(f"/issues/{issue['id']}/status", json={"status": "OPEN"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"
    assert client.get(f"/issues/{issue['id']}").json()["status"] == "IN_PROGRESS"
    # T-07: CLOSED → OPEN
    client.patch(f"/issues/{issue['id']}/status", json={"status": "CLOSED"})
    r = client.patch(f"/issues/{issue['id']}/status", json={"status": "OPEN"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"
    # T-08: CLOSED → IN_PROGRESS
    r = client.patch(f"/issues/{issue['id']}/status", json={"status": "IN_PROGRESS"})
    assert r.status_code == 409


def test_t09_repeat_status_noop(client, make_issue):
    """AC-05-06: T-01 OPEN→OPEN і T-09 CLOSED→CLOSED → 200 без змін."""
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}/status", json={"status": "OPEN"})
    assert r.status_code == 200
    assert r.json() == client.get(f"/issues/{issue['id']}").json()
    client.patch(f"/issues/{issue['id']}/status", json={"status": "CLOSED"})
    r = client.patch(f"/issues/{issue['id']}/status", json={"status": "CLOSED"})
    assert r.status_code == 200
    assert r.json()["status"] == "CLOSED"


def test_t09_invalid_status_enum_422(client, make_issue):
    """AC-05-07: невалідний enum → 422 invalid_enum."""
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}/status", json={"status": "DONE"})
    assert r.status_code == 422
    assert {"field": "status", "reason": "invalid_enum"} in r.json()["error"]["details"]
    r = client.patch(f"/issues/{issue['id']}/status", json={"status": "closed"})
    assert r.status_code == 422


def test_t09_status_missing_field_422(client, make_issue):
    """AC-05-07: тіло без поля status → 422 required."""
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}/status", json={})
    assert r.status_code == 422
    assert {"field": "status", "reason": "required"} in r.json()["error"]["details"]


def test_t09_status_not_found_404(client):
    """404 для відсутньої заявки при зміні статусу."""
    r = client.patch("/issues/999/status", json={"status": "OPEN"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "ISSUE_NOT_FOUND"


def test_patch_closed_issue_409(client, make_issue):
    """AC-04-06, P-08: редагування CLOSED → 409 ISSUE_CLOSED; дані не змінилися."""
    issue = make_issue(priority="medium")
    client.patch(f"/issues/{issue['id']}/status", json={"status": "CLOSED"})
    r = client.patch(f"/issues/{issue['id']}", json={"priority": "high"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "ISSUE_CLOSED"
    assert client.get(f"/issues/{issue['id']}").json()["priority"] == "medium"


def test_t08_assign_and_unassign(client, make_issue):
    """AC-06-01, 06-02: призначити виконавця і зняти (null)."""
    issue = make_issue()
    r = client.patch(f"/issues/{issue['id']}", json={"assignee_id": 2})
    assert r.status_code == 200
    assert r.json()["assignee_id"] == 2
    r = client.patch(f"/issues/{issue['id']}", json={"assignee_id": None})
    assert r.status_code == 200
    assert r.json()["assignee_id"] is None


@pytest.mark.parametrize("bad", [3, 0, "1", True])
def test_t08_invalid_assignee_422(client, make_issue, bad):
    """AC-06-03: assignee_id поза {1,2} → 422."""
    issue = make_issue()
    client.patch(f"/issues/{issue['id']}", json={"assignee_id": 1})
    r = client.patch(f"/issues/{issue['id']}", json={"assignee_id": bad})
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "assignee_id"
    assert client.get(f"/issues/{issue['id']}").json()["assignee_id"] == 1


# --- Зріз D: фільтри status і priority (T04, T05, T06) ---


@pytest.fixture
def four_issues(client, make_issue):
    """Чотири комбінації: (OPEN, high), (OPEN, low), (IN_PROGRESS, high), (CLOSED, low)."""
    a = make_issue(title="Open high", priority="high")
    b = make_issue(title="Open low", priority="low")
    c = make_issue(title="In progress high", priority="high")
    d = make_issue(title="Closed low", priority="low")
    client.patch(f"/issues/{c['id']}/status", json={"status": "IN_PROGRESS"})
    client.patch(f"/issues/{d['id']}/status", json={"status": "CLOSED"})
    return [client.get(f"/issues/{x['id']}").json() for x in (a, b, c, d)]


def ids(response):
    assert response.status_code == 200
    return [i["id"] for i in response.json()]


def test_t04_status_filter_only(client, four_issues):
    a, b, c, d = four_issues
    assert ids(client.get("/issues", params={"status": "OPEN"})) == [a["id"], b["id"]]
    assert ids(client.get("/issues", params={"status": "CLOSED"})) == [d["id"]]


def test_t04_no_matches_returns_empty_list(client, make_issue):
    make_issue()
    r = client.get("/issues", params={"status": "IN_PROGRESS"})
    assert r.status_code == 200
    assert r.json() == []


def test_t05_priority_filter_only(client, four_issues):
    a, b, c, d = four_issues
    assert ids(client.get("/issues", params={"priority": "low"})) == [b["id"], d["id"]]
    assert ids(client.get("/issues", params={"priority": "medium"})) == []


@pytest.mark.parametrize(
    "params",
    [{"priority": "urgent"}, {"priority": "High"}, {"status": "open"}, {"status": "DONE"}],
)
def test_t05_invalid_filter_value_422(client, params):
    r = client.get("/issues", params=params)
    assert r.status_code == 422
    field = next(iter(params))
    assert r.json()["error"]["details"] == [{"field": field, "reason": "invalid_enum"}]


def test_t06_two_filters_are_and(client, four_issues):
    a, b, c, d = four_issues
    # «важливі відкриті заявки» (D-09): лише перетин, а не об'єднання
    assert ids(client.get("/issues", params={"status": "OPEN", "priority": "high"})) == [a["id"]]
    assert ids(client.get("/issues", params={"status": "CLOSED", "priority": "high"})) == []
