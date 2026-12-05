"""Зріз C: коментарі. Сценарії T11, T12 (US-07)."""

import pytest


def test_t11_valid_comment_appears_in_list(client, make_issue):
    issue = make_issue()
    r = client.post(f"/issues/{issue['id']}/comments", json={"author_id": 1, "text": " Reproduced "})
    assert r.status_code == 201
    comment = r.json()
    assert comment["issue_id"] == issue["id"]
    assert comment["author_id"] == 1
    assert comment["text"] == "Reproduced"  # зберігається обрізаний текст (D-07)
    assert comment["created_at"].endswith("Z")
    assert client.get(f"/issues/{issue['id']}/comments").json() == [comment]


@pytest.mark.parametrize(
    ("text", "code"),
    [("", 422), ("   ", 422), ("x" * 1000, 201), ("x" * 1001, 422)],
)
def test_t11_text_boundaries(client, make_issue, text, code):
    issue = make_issue()
    r = client.post(f"/issues/{issue['id']}/comments", json={"author_id": 2, "text": text})
    assert r.status_code == code
    if code == 422:
        assert r.json()["error"]["details"] == [{"field": "text", "reason": "length_out_of_range"}]
        assert client.get(f"/issues/{issue['id']}/comments").json() == []


@pytest.mark.parametrize("author_id", [3, 0, "1", True, None])
def test_unknown_or_invalid_author_422(client, make_issue, author_id):
    issue = make_issue()
    r = client.post(f"/issues/{issue['id']}/comments", json={"author_id": author_id, "text": "Hi"})
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "author_id"
    assert client.get(f"/issues/{issue['id']}/comments").json() == []


def test_comments_in_creation_order(client, make_issue):
    issue = make_issue()
    for author, text in [(1, "first"), (2, "second"), (1, "third")]:
        client.post(f"/issues/{issue['id']}/comments", json={"author_id": author, "text": text})
    texts = [c["text"] for c in client.get(f"/issues/{issue['id']}/comments").json()]
    assert texts == ["first", "second", "third"]


def test_t12_missing_issue_404(client):
    r = client.post("/issues/999/comments", json={"author_id": 1, "text": "Hi"})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "ISSUE_NOT_FOUND"
    assert client.get("/issues/999/comments").status_code == 404


def test_t12_comment_on_closed_issue_allowed(client, make_issue):
    issue = make_issue()
    assert client.patch(f"/issues/{issue['id']}/status", json={"status": "CLOSED"}).status_code == 200
    r = client.post(f"/issues/{issue['id']}/comments", json={"author_id": 1, "text": "Closed, ok"})
    assert r.status_code == 201


def test_validation_checked_before_existence(client):
    # порядок 422 -> 404 (requirements.md §9)
    r = client.post("/issues/999/comments", json={"author_id": 3, "text": "   "})
    assert r.status_code == 422
    assert {d["field"] for d in r.json()["error"]["details"]} == {"author_id", "text"}


def test_comments_empty_list(client, make_issue):
    issue = make_issue()
    r = client.get(f"/issues/{issue['id']}/comments")
    assert r.status_code == 200
    assert r.json() == []
