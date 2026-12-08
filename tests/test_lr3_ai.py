"""ЛР3: тести з первинної відповіді AI (reports/lr3/t-ai-draft.txt) після рев'ю.

Рішення щодо кожного тесту — docs/lab-03.md §3 і docs/ai-log.md (AI-11).
Оракул — критерії приймання ЛР1 (docs/requirements.md §5, §7, §8).
"""

import pytest

# §7: усі 9 пар (поточний → запитаний). Підготовка, запит, код, статус після GET.
# AI дав 6 пар (без T-04, T-07, T-08); решту додано під час рев'ю.
MATRIX = [
    ("T-01", [], "OPEN", 200, "OPEN"),
    ("T-02", [], "IN_PROGRESS", 200, "IN_PROGRESS"),
    ("T-03", [], "CLOSED", 200, "CLOSED"),
    ("T-04", ["IN_PROGRESS"], "OPEN", 409, "IN_PROGRESS"),
    ("T-05", ["IN_PROGRESS"], "IN_PROGRESS", 200, "IN_PROGRESS"),
    ("T-06", ["IN_PROGRESS"], "CLOSED", 200, "CLOSED"),
    ("T-07", ["CLOSED"], "OPEN", 409, "CLOSED"),
    ("T-08", ["CLOSED"], "IN_PROGRESS", 409, "CLOSED"),
    ("T-09", ["CLOSED"], "CLOSED", 200, "CLOSED"),
]


@pytest.mark.parametrize(
    ("setup", "target", "code", "after"),
    [m[1:] for m in MATRIX],
    ids=[m[0] for m in MATRIX],
)
def test_status_transition_matrix(client, make_issue, setup, target, code, after):
    """§7 T-01…T-09, AC-05-01…AC-05-06: код відповіді й статус у повторному GET.

    Для заборонених (409) і повторних (200 без змін) переходів повторний GET
    збігається з початковим станом повністю: «не змінює жодного поля» (§7).
    """
    issue = make_issue(priority="high")
    iid = issue["id"]
    client.patch(f"/issues/{iid}", json={"assignee_id": 1})
    for s in setup:
        assert client.patch(f"/issues/{iid}/status", json={"status": s}).status_code == 200
    before = client.get(f"/issues/{iid}").json()

    r = client.patch(f"/issues/{iid}/status", json={"status": target})

    assert r.status_code == code
    got = client.get(f"/issues/{iid}").json()
    assert got["status"] == after
    if code == 409:
        assert r.json()["error"]["code"] == "INVALID_STATUS_TRANSITION"
    if code == 409 or before["status"] == target:
        assert got == before


def test_patch_atomicity_priority_and_unknown_assignee(client, make_issue):
    """AC-04-02, AC-06-03, §8 P-06 (картка M2).

    Дано: priority=medium, відомий виконавець 1. PATCH {priority: high, assignee_id: 999}
    → 422 unknown_user; після GET priority=medium і assignee_id=1.
    """
    issue = make_issue(priority="medium")
    client.patch(f"/issues/{issue['id']}", json={"assignee_id": 1})
    before = client.get(f"/issues/{issue['id']}").json()

    r = client.patch(f"/issues/{issue['id']}", json={"priority": "high", "assignee_id": 999})

    assert r.status_code == 422
    assert {"field": "assignee_id", "reason": "unknown_user"} in r.json()["error"]["details"]
    after = client.get(f"/issues/{issue['id']}").json()
    assert (after["priority"], after["assignee_id"]) == ("medium", 1)
    assert after == before


@pytest.mark.parametrize("title", ["O'Brien", "Save button"])
def test_title_exact_round_trip(client, title):
    """AC-01-01, AC-01-02 (картка M3): допустима назва зберігається без змін.

    POST → 201; і відповідь, і GET за повернутим id містять точно той самий рядок.
    """
    r = client.post("/issues", json={"title": title})
    assert r.status_code == 201, r.text
    assert r.json()["title"] == title
    assert client.get(f"/issues/{r.json()['id']}").json()["title"] == title


def test_patch_title_on_closed_issue_is_forbidden(client, make_issue):
    """AC-04-06: Given CLOSED, PATCH {"title": "New title"} → 409 ISSUE_CLOSED.

    GET повертає початковий title і status=CLOSED (нічого не змінено).
    """
    issue = make_issue()
    original_title = issue["title"]
    client.patch(f"/issues/{issue['id']}/status", json={"status": "CLOSED"})
    r = client.patch(f"/issues/{issue['id']}", json={"title": "New title"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "ISSUE_CLOSED"
    after = client.get(f"/issues/{issue['id']}").json()
    assert after["title"] == original_title
    assert after["status"] == "CLOSED"
