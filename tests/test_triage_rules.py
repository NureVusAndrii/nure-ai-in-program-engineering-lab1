"""ЛР4, FR-08: класифікатор за правилами і пошук карток (AC-08-01, AC-08-08).

Гарнат А. С. Еталони D01–D04 — з data/triage-dev.jsonl (на них налаштовано правила).
"""

import json
from pathlib import Path

import pytest

from app.rules import RuleBasedClassifier, load_cards, make_summary, select_cards

DEV = [json.loads(line) for line in
       (Path(__file__).resolve().parents[1] / "data" / "triage-dev.jsonl").read_text(
           encoding="utf-8").splitlines() if line]


@pytest.mark.parametrize("rec", DEV, ids=[r["id"] for r in DEV])
def test_rules_on_dev_examples(rec):
    out = RuleBasedClassifier().classify(rec["title"], rec["description"])
    assert (out["category"], out["priority"]) == (rec["expected_category"],
                                                  rec["expected_priority"])
    assert 1 <= len(out["summary"]) <= 160


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("Після входу видно чужі заявки через API.", ["C-ACCOUNT", "C-BACKEND"]),  # 1:1 -> порядок
        ("Іконка зміщена; кнопка працює.", ["C-FRONTEND"]),
        ("Щось не так.", ["C-OTHER"]),  # без збігів -> лише C-OTHER
        ("Сервер API і база SQL падають, кнопка теж.", ["C-BACKEND", "C-FRONTEND"]),  # 4 > 1
    ],
)
def test_select_cards_scores_order_and_default(description, expected):
    assert select_cards("Навчальна заявка", description, load_cards()) == expected


def test_select_cards_matches_word_prefix_only():
    """«недоступність» не є словом, що починається з «доступ»."""
    assert select_cards("x", "Повна недоступність продукту.", load_cards()) == ["C-OTHER"]


def test_summary_cut_on_sentence_boundary():
    text = "Перше речення про збій. " + "Друге речення " * 15 + "."
    s = make_summary("t", text)
    assert s == "Перше речення про збій."
    assert make_summary("Назва", "") == "Назва"
