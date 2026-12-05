"""Наскрізні вимоги до відповідей: NFR-02 (формат помилок), порядок перевірок 422 -> 404 -> 409."""


def _assert_error(r, status, code):
    assert r.status_code == status
    err = r.json()["error"]
    assert err["code"] == code
    assert isinstance(err["message"], str) and err["message"]
    assert isinstance(err["details"], list)
    for d in err["details"]:
        assert set(d) == {"field", "reason"}
    text = r.text.lower()
    assert "traceback" not in text and "sqlite" not in text and "select " not in text


def test_error_body_format(client, make_issue):
    issue = make_issue()
    _assert_error(client.post("/issues", json={}), 422, "VALIDATION_ERROR")
    _assert_error(client.get("/issues/999"), 404, "ISSUE_NOT_FOUND")
    client.patch(f"/issues/{issue['id']}/status", json={"status": "CLOSED"})
    _assert_error(
        client.patch(f"/issues/{issue['id']}/status", json={"status": "OPEN"}),
        409, "INVALID_STATUS_TRANSITION",
    )
    _assert_error(
        client.patch(f"/issues/{issue['id']}", json={"title": "New title"}), 409, "ISSUE_CLOSED"
    )


def test_check_order_422_before_404_before_409(client, make_issue):
    # некоректне тіло для неіснуючої заявки -> 422, а не 404
    assert client.patch("/issues/999", json={}).status_code == 422
    issue = make_issue()
    client.patch(f"/issues/{issue['id']}/status", json={"status": "CLOSED"})
    # некоректне тіло для закритої заявки -> 422, а не 409
    assert client.patch(f"/issues/{issue['id']}", json={"title": "ab"}).status_code == 422


def test_core_works_without_ai(client, make_issue, monkeypatch):
    """NFR-05: жодних змінних AI не потрібно; модуль AI у ЛР2 відсутній."""
    for var in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    issue = make_issue()
    assert client.get(f"/issues/{issue['id']}").status_code == 200
