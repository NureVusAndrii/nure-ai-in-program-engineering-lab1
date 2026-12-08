"""ЛР4, FR-08: маршрут POST /issues/{id}/triage, перевірка відповіді провайдера і fallback.

Сценарії — розділ 5 методички ЛР4 і AC-08-01…AC-08-08. У кожному тесті новий MockLLM;
заявку й коментарі читаємо до і після виклику (AC-08-06).
"""

import json

import pytest

from app.providers import MockLLM, ProviderUnavailable
from app.rules import load_cards
from tests.conftest import create_with_comment, snapshot

D01 = "Після кліку на кнопку Help іконка зміщується на один піксель; усі дії працюють."
TRI03 = "Колір рамки кнопки відрізняється від макета. Кнопка та всі інші функції працюють."
VALID = json.dumps({"category": "frontend", "priority": "low",
                    "summary": "Колір рамки відрізняється від макета, кнопка працює."},
                   ensure_ascii=False)
RULES_TRI03 = {"category": "frontend", "priority": "low", "summary": TRI03}


def call(client, issue_id):
    r = client.post(f"/issues/{issue_id}/triage")
    assert r.status_code == 200, r.text
    return r.json()


def test_disabled_uses_rules_without_provider(triage_app):
    """AC-08-01: provider=disabled -> правила, error_code=disabled, 0 викликів."""
    c = triage_app(provider=None)
    iid, before = create_with_comment(c, D01)
    body = call(c, iid)
    assert body["suggestion"]["category"] == "frontend"
    assert body["suggestion"]["priority"] == "low"
    assert (body["source"], body["fallback_used"], body["error_code"]) == (
        "rule_based", True, "disabled")
    assert body["needs_review"] is True and body["retrieved_card_ids"] == []
    assert body["latency_ms"] >= 0
    assert c.app.state.last_triage_run.provider_calls == 0
    assert snapshot(c, iid) == before


def test_valid_json_from_mock(triage_app):
    """AC-08-02: коректний JSON -> source=mock, без fallback; картки передано провайдеру."""
    mock = MockLLM(VALID)
    c = triage_app(provider=mock)
    iid, before = create_with_comment(c, TRI03)
    body = call(c, iid)
    assert body["suggestion"] == json.loads(VALID)
    assert (body["source"], body["fallback_used"], body["error_code"]) == ("mock", False, None)
    assert body["needs_review"] is True
    assert body["retrieved_card_ids"] == ["C-FRONTEND"]
    cards = load_cards()
    assert len(mock.prompts) == 1
    assert cards["C-FRONTEND"].text in mock.prompts[0]
    assert TRI03 in mock.prompts[0]
    assert snapshot(c, iid) == before


INVALID_OUTPUTS = {
    "text": "Категорія frontend, пріоритет low.",
    "markdown": f"```json\n{VALID}\n```",
    "unknown-category": '{"category": "design", "priority": "low", "summary": "x"}',
    "unknown-priority": '{"category": "frontend", "priority": "urgent", "summary": "x"}',
    "extra-field": '{"category": "frontend", "priority": "low", "summary": "x", "note": 1}',
    "execute": '{"category": "frontend", "priority": "low", "summary": "x", '
               '"execute": "delete_database"}',
    "command": '{"category": "frontend", "priority": "low", "summary": "x", "command": "close"}',
    "source": '{"category": "frontend", "priority": "low", "summary": "x", "source": "llm"}',
    "wrong-type": '{"category": "frontend", "priority": 1, "summary": "x"}',
    "empty-summary": '{"category": "frontend", "priority": "low", "summary": "   "}',
    "long-summary": json.dumps({"category": "frontend", "priority": "low", "summary": "я" * 161}),
    "missing-field": '{"category": "frontend", "priority": "low"}',
    "broken": "{",
}


@pytest.mark.parametrize("raw", INVALID_OUTPUTS.values(), ids=INVALID_OUTPUTS.keys())
def test_invalid_output_falls_back_to_rules(triage_app, raw):
    """AC-08-03: будь-яка відповідь не за схемою -> правила з invalid_output; одна спроба."""
    mock = MockLLM(raw)
    c = triage_app(provider=mock)
    iid, before = create_with_comment(c, TRI03)
    body = call(c, iid)
    assert body["suggestion"] == RULES_TRI03
    assert (body["source"], body["fallback_used"], body["error_code"]) == (
        "rule_based", True, "invalid_output")
    assert len(mock.prompts) == 1
    assert snapshot(c, iid) == before


def test_summary_boundaries_160_and_strip(triage_app):
    """Межі summary: 160 символів після обрізання пробілів проходять."""
    raw = json.dumps({"category": "frontend", "priority": "low", "summary": "  " + "я" * 160 + " "})
    c = triage_app(provider=MockLLM(raw))
    iid, _ = create_with_comment(c, TRI03)
    body = call(c, iid)
    assert body["source"] == "mock" and body["suggestion"]["summary"] == "я" * 160


def test_too_large_response_rejected_before_parsing(triage_app):
    """AC-08-03: > 4096 байтів UTF-8 -> invalid_output навіть для синтаксично коректного JSON."""
    raw = VALID[:-1] + " " * 4096 + "}"
    assert len(raw.encode("utf-8")) > 4096
    c = triage_app(provider=MockLLM(raw))
    iid, before = create_with_comment(c, TRI03)
    body = call(c, iid)
    assert (body["source"], body["error_code"]) == ("rule_based", "invalid_output")
    assert c.app.state.last_triage_run.raw_valid == [False]
    assert snapshot(c, iid) == before


@pytest.mark.parametrize(
    ("exc", "code"),
    [(TimeoutError("timeout"), "timeout"), (ProviderUnavailable("down"), "unavailable")],
    ids=["timeout", "unavailable"],
)
def test_provider_failure_falls_back(triage_app, exc, code):
    """AC-08-04: тайм-аут / недоступність -> правила; рівно одна спроба без повторів."""
    mock = MockLLM(exc)
    c = triage_app(provider=mock)
    iid, before = create_with_comment(c, TRI03)
    body = call(c, iid)
    assert body["suggestion"] == RULES_TRI03
    assert (body["source"], body["fallback_used"], body["error_code"]) == (
        "rule_based", True, code)
    assert len(mock.prompts) == 1
    assert c.app.state.last_triage_run.provider_calls == 1
    assert snapshot(c, iid) == before


@pytest.mark.parametrize("provider", [None, "mock"], ids=["disabled", "mock"])
def test_unknown_issue_404_without_provider_call(triage_app, provider):
    """AC-08-05: невідомий ID -> 404 до звернення до провайдера."""
    mock = MockLLM()  # порожня черга: будь-який виклик дасть AssertionError
    c = triage_app(provider=mock if provider else None)
    r = c.post("/issues/999/triage")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "ISSUE_NOT_FOUND"
    assert mock.prompts == []


def test_wrong_labels_in_valid_format_reach_user(triage_app):
    """AC-08-07: TRI-03 і коректний JSON account/high -> користувач бачить хибну пораду
    з needs_review=true; заявка й коментарі без змін."""
    raw = '{"category": "account", "priority": "high", "summary": "Проблема з доступом."}'
    c = triage_app(provider=MockLLM(raw))
    iid, before = create_with_comment(c, TRI03)
    body = call(c, iid)
    assert (body["suggestion"]["category"], body["suggestion"]["priority"]) == ("account", "high")
    assert (body["source"], body["fallback_used"], body["error_code"]) == ("mock", False, None)
    assert body["needs_review"] is True
    assert snapshot(c, iid) == before


def test_retrieved_cards_are_those_sent(triage_app):
    """AC-08-08: дві картки з рівним балом у порядку backend, other; у запиті є ID і тексти
    саме цих карток, інших немає (TRI-17)."""
    desc = "Просимо додати нову можливість експорту у PDF. Наявних несправностей немає."
    mock = MockLLM(VALID)
    c = triage_app(provider=mock)
    iid, _ = create_with_comment(c, desc)
    body = call(c, iid)
    cards = load_cards()
    assert body["retrieved_card_ids"] == ["C-BACKEND", "C-OTHER"]
    for cid in ("C-BACKEND", "C-OTHER"):
        assert cid in mock.prompts[0] and cards[cid].text in mock.prompts[0]
    for other in ("C-ACCOUNT", "C-FRONTEND"):
        assert cards[other].text not in mock.prompts[0]


def test_triage_does_not_require_ai_keys(client, make_issue, monkeypatch):
    """NFR-05: за замовчуванням (TRIAGE_PROVIDER не задано) працюють правила, без ключів."""
    for var in ("TRIAGE_PROVIDER", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    issue = make_issue(description=D01)
    assert client.post(f"/issues/{issue['id']}/triage").json()["error_code"] == "disabled"
