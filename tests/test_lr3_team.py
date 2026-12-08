"""ЛР3: власні сценарії учасників (не з відповіді AI).

Автор кожного сценарію вказаний у docstring; походження — docs/lab-03.md §3.
"""

import pytest


def test_closed_stays_closed_in_list_after_rejected_reopen(client, make_issue):
    """Вус А. М. AC-05-04, §7 T-07/T-08: після відмов 409 закрита заявка не
    з'являється у фільтрі status=OPEN і лишається у status=CLOSED."""
    issue = make_issue()
    iid = issue["id"]
    client.patch(f"/issues/{iid}/status", json={"status": "CLOSED"})
    for target in ("OPEN", "IN_PROGRESS", "OPEN"):
        assert client.patch(f"/issues/{iid}/status", json={"status": target}).status_code == 409
    assert client.get("/issues", params={"status": "OPEN"}).json() == []
    assert [i["id"] for i in client.get("/issues", params={"status": "CLOSED"}).json()] == [iid]


@pytest.mark.parametrize(
    ("title", "description"),
    [
        ('It\'s "quoted"', "O'Brien's laptop; -- not a comment"),
        ("D'Artagnan", "Ім'я з апострофом: п'ять"),
    ],
)
def test_quotes_preserved_on_create_patch_and_list(client, title, description):
    """Гарнат А. С. AC-01-01, AC-04-01 (картка M3): апостроф і лапки зберігаються
    точно в POST, у GET за id, у списку і після PATCH назви."""
    r = client.post("/issues", json={"title": title, "description": description})
    assert r.status_code == 201
    iid = r.json()["id"]
    got = client.get(f"/issues/{iid}").json()
    assert (got["title"], got["description"]) == (title, description)
    assert client.get("/issues").json()[0]["title"] == title
    r = client.patch(f"/issues/{iid}", json={"title": title + " v2"})
    assert r.status_code == 200
    assert client.get(f"/issues/{iid}").json()["title"] == title + " v2"


def test_sql_like_title_is_stored_as_text(client, make_issue):
    """Макаров Д. В. Межа довіри (§5 методички ЛР3): текст, схожий на SQL, — це лише
    дані. Назва зберігається дослівно, інші заявки й таблиця на місці."""
    first = make_issue(title="Login fails")
    title = "x'); DROP TABLE issues; --"
    r = client.post("/issues", json={"title": title})
    assert r.status_code == 201
    assert client.get(f"/issues/{r.json()['id']}").json()["title"] == title
    assert [i["id"] for i in client.get("/issues").json()] == [first["id"], r.json()["id"]]


@pytest.mark.parametrize(
    "body",
    [
        {"description": "New text", "assignee_id": 999},
        {"priority": "low", "description": "d" * 2001},
    ],
    ids=["unknown-assignee", "too-long-description"],
)
def test_rejected_patch_keeps_all_fields(client, make_issue, body):
    """Лівшиць Л. С. AC-04-02, AC-06-03, §8 P-06: валідне поле разом із невалідним
    → 422; повторний GET збігається з початковим станом у всіх полях."""
    issue = make_issue(priority="medium", description="Old text")
    client.patch(f"/issues/{issue['id']}", json={"assignee_id": 2})
    before = client.get(f"/issues/{issue['id']}").json()
    r = client.patch(f"/issues/{issue['id']}", json=body)
    assert r.status_code == 422
    assert client.get(f"/issues/{issue['id']}").json() == before


@pytest.mark.parametrize("raw", ["[]", '"x"', '{"priority": "high"'], ids=["list", "string", "broken"])
def test_patch_body_not_object_422(client, make_issue, raw):
    """Куликов О. В. §8 P-09: тіло не є JSON-об'єктом → 422; дані без змін."""
    issue = make_issue()
    r = client.patch(
        f"/issues/{issue['id']}", content=raw, headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.get(f"/issues/{issue['id']}").json() == issue


def test_patch_same_value_is_success_without_changes(client, make_issue):
    """Куликов О. В. §8 P-07: значення збігається з поточним → 200, дані без змін."""
    issue = make_issue(priority="medium")
    r = client.patch(f"/issues/{issue['id']}", json={"priority": "medium"})
    assert r.status_code == 200
    assert r.json() == issue
    assert client.get(f"/issues/{issue['id']}").json() == issue
