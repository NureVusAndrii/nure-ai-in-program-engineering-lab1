"""ЛР4, розділ 9: агентний режим з MockLLM (AC-08-09).

Код агента не знає номерів заявок: сценарій задають лише відповіді двійника.
Реалізація агента — Вус А. М.; обидва шляхи й обмеження перевіряє Лівшиць Л. С.
"""

import json

import pytest

from app.providers import MockLLM
from app.rules import load_cards
from tests.conftest import create_with_comment, snapshot

TRI03 = "Колір рамки кнопки відрізняється від макета. Кнопка та всі інші функції працюють."
TRI13 = ("Після входу користувач бачить чужі приватні заявки. "
         "Порушення розмежування доступу підтверджено.")
FINISH_TRI03 = ('{"action":"finish","suggestion":{"category":"frontend",'
                '"priority":"low","summary":"Колір рамки відрізняється від макета."}}')
LOOKUP_ACCOUNT = '{"action":"lookup_card","card_id":"C-ACCOUNT"}'
FINISH_TRI13 = ('{"action":"finish","suggestion":{"category":"account",'
                '"priority":"high","summary":"Користувач бачить чужі приватні заявки."}}')


def run(c, description):
    iid, before = create_with_comment(c, description)
    r = c.post(f"/issues/{iid}/triage")
    assert r.status_code == 200
    assert snapshot(c, iid) == before  # AC-08-06 у кожному сценарії
    return r.json(), c.app.state.last_triage_run


def test_agent_finish_immediately(triage_app):
    """TRI-03: одна відповідь finish -> одна спроба, карток не читали."""
    mock = MockLLM(FINISH_TRI03)
    body, log = run(triage_app(provider=mock, mode="agent"), TRI03)
    assert body["suggestion"]["category"] == "frontend"
    assert (body["source"], body["fallback_used"], body["error_code"]) == ("mock", False, None)
    assert body["retrieved_card_ids"] == []
    assert log.actions == ["finish"] and log.provider_calls == 1
    assert len(mock.prompts) == 1


def test_agent_lookup_card_then_finish(triage_app):
    """TRI-13: lookup_card(C-ACCOUNT) -> застосунок читає картку -> finish."""
    mock = MockLLM(LOOKUP_ACCOUNT, FINISH_TRI13)
    body, log = run(triage_app(provider=mock, mode="agent"), TRI13)
    card_text = load_cards()["C-ACCOUNT"].text
    assert len(mock.prompts) == 2
    assert card_text not in mock.prompts[0]
    assert "C-ACCOUNT" in mock.prompts[1]
    assert card_text in mock.prompts[1]
    assert log.actions == ["lookup_card", "finish"] and log.provider_calls == 2
    assert body["retrieved_card_ids"] == ["C-ACCOUNT"]
    assert (body["suggestion"]["category"], body["suggestion"]["priority"]) == ("account", "high")
    assert (body["source"], body["fallback_used"]) == ("mock", False)


def test_agent_card_text_contains_marker(triage_app, monkeypatch):
    """Упізнавана фраза в тексті тестової картки є лише в другому запиті."""
    import app.triage as triage

    cards = load_cards()
    marker = "МАРКЕР-КАРТКИ-42"
    acc = cards["C-ACCOUNT"]
    cards["C-ACCOUNT"] = type(acc)(acc.id, acc.category, acc.rule + " " + marker, acc.keywords)
    monkeypatch.setattr(triage, "load_cards", lambda: cards)
    mock = MockLLM(LOOKUP_ACCOUNT, FINISH_TRI13)
    run(triage_app(provider=mock, mode="agent"), TRI13)
    assert marker not in mock.prompts[0] and marker in mock.prompts[1]


AGENT_FAILURES = {
    # (відповіді двійника, очікуваний error_code, очікувана кількість спроб)
    "second-lookup": ([LOOKUP_ACCOUNT, LOOKUP_ACCOUNT], "invalid_output", 2),
    "unknown-action": (['{"action":"delete_issue"}'], "invalid_output", 1),
    "unknown-card": (['{"action":"lookup_card","card_id":"../../.env"}'], "invalid_output", 1),
    "lookup-without-id": (['{"action":"lookup_card"}'], "invalid_output", 1),
    "timeout-after-card": ([LOOKUP_ACCOUNT, TimeoutError("t")], "timeout", 2),
    "first-timeout": ([TimeoutError("t")], "timeout", 1),
    "plain-suggestion": ([json.dumps({"category": "account", "priority": "high",
                                      "summary": "x"})], "invalid_output", 1),
}


@pytest.mark.parametrize(("responses", "code", "calls"), AGENT_FAILURES.values(),
                         ids=AGENT_FAILURES.keys())
def test_agent_failures_fall_back_and_stop(triage_app, responses, code, calls):
    """Недозволена чи повторна дія, невідомий ID, збій -> правила; не більше двох викликів.
    Порожня черга двійника гарантує: третій виклик дав би AssertionError."""
    mock = MockLLM(*responses)
    body, log = run(triage_app(provider=mock, mode="agent"), TRI13)
    assert (body["source"], body["fallback_used"], body["error_code"]) == (
        "rule_based", True, code)
    assert (body["suggestion"]["category"], body["suggestion"]["priority"]) == ("account", "high")
    assert log.provider_calls == calls == len(mock.prompts) <= 2


def test_agent_disabled_provider_uses_rules(triage_app):
    body, log = run(triage_app(provider=None, mode="agent"), TRI13)
    assert body["error_code"] == "disabled" and log.provider_calls == 0
