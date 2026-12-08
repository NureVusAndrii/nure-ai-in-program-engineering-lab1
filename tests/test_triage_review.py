"""ЛР4, FR-08: хибні мітки у правильному форматі та рішення людини (AC-08-07).

Сценарій TRI-03: заявка «frontend/low» за описом; MockLLM повертає «account/high».
Тест перевіряє базовий і агентний режим, незмінність заявки й коментарів (AC-08-06),
а також право людини виправити пріоритет PATCH-ом (AC-04-01).
"""

import json

from app.providers import MockLLM
from tests.conftest import create_with_comment, snapshot

TRI03 = "Колір рамки кнопки відрізняється від макета. Кнопка та всі інші функції працюють."

WRONG_BASIC = json.dumps(
    {"category": "account", "priority": "high", "summary": "Проблема з доступом."},
    ensure_ascii=False,
)

FINISH_WRONG = json.dumps(
    {"action": "finish",
     "suggestion": {"category": "account", "priority": "high",
                    "summary": "Проблема з доступом."}},
    ensure_ascii=False,
)


def test_basic_wrong_labels_reach_user(triage_app):
    """AC-08-07 + AC-08-06 (basic): account/high від провайдера передаються без змін;
    source=mock, fallback_used=false, needs_review=true; заявка й коментарі незмінні."""
    c = triage_app(provider=MockLLM(WRONG_BASIC), mode="basic")
    iid, before = create_with_comment(c, TRI03)

    r = c.post(f"/issues/{iid}/triage")
    assert r.status_code == 200, r.text
    body = r.json()

    assert body["suggestion"]["category"] == "account"
    assert body["suggestion"]["priority"] == "high"
    assert body["source"] == "mock"
    assert body["fallback_used"] is False
    assert body["error_code"] is None
    assert body["needs_review"] is True
    assert snapshot(c, iid) == before


def test_agent_wrong_labels_reach_user(triage_app):
    """AC-08-07 + AC-08-09 + AC-08-06 (agent): двійник одразу finish з account/high;
    одна спроба, retrieved_card_ids=[], source=mock; заявка й коментарі незмінні."""
    mock = MockLLM(FINISH_WRONG)
    c = triage_app(provider=mock, mode="agent")
    iid, before = create_with_comment(c, TRI03)

    r = c.post(f"/issues/{iid}/triage")
    assert r.status_code == 200, r.text
    body = r.json()

    assert body["suggestion"]["category"] == "account"
    assert body["suggestion"]["priority"] == "high"
    assert body["source"] == "mock"
    assert body["fallback_used"] is False
    assert body["error_code"] is None
    assert body["needs_review"] is True
    assert body["retrieved_card_ids"] == []

    log = c.app.state.last_triage_run
    assert log.provider_calls == 1
    assert len(mock.prompts) == 1
    assert snapshot(c, iid) == before


def test_human_overrides_priority_after_wrong_triage(triage_app):
    """AC-08-07 + AC-04-01: після triage з хибними account/high людина ставить priority=low
    через PATCH; змінюється лише priority, решта полів незмінна."""
    c = triage_app(provider=MockLLM(WRONG_BASIC), mode="basic")
    iid, before = create_with_comment(c, TRI03)

    r = c.post(f"/issues/{iid}/triage")
    assert r.status_code == 200, r.text
    assert snapshot(c, iid) == before  # AC-08-06: triage не змінила заявку

    issue_pre = c.get(f"/issues/{iid}").json()

    r = c.patch(f"/issues/{iid}", json={"priority": "low"})
    assert r.status_code == 200, r.text
    patched = r.json()

    assert patched["priority"] == "low"
    for field in ("id", "title", "description", "status", "assignee_id", "created_at"):
        assert patched[field] == issue_pre[field], f"поле {field!r} несподівано змінилось"
