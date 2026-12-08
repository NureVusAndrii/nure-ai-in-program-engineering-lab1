"""FR-08: класифікатор за правилами (baseline) і пошук карток категорій.

Правила описано в README.md (розділ «ЛР4») і requirements.md §5.1. Класифікатор отримує лише
назву й опис; еталонні мітки йому недоступні.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path

RULES_VERSION = "rules-v2"
CARDS_PATH = Path(__file__).resolve().parents[1] / "data" / "category_cards.json"
CATEGORY_ORDER = ("account", "backend", "frontend", "other")  # також порядок за рівних балів

# Категорія: перший набір, у якому є слово, що ПОЧИНАЄТЬСЯ з ключового (як у пошуку карток).
# Порядок важливий: права доступу -> account навіть для API (§5.1).
# v1 -> v2: збіг підрядка замінено збігом початку слова («доступ» ловив «недоступне»),
# «прав» прибрано («правильний», «несправностей»), додано «дозвол», «розмежуван».
CATEGORY_RULES = (
    ("account", ("вхід", "вход", "ввійти", "увійти", "парол", "сесі", "обліков", "доступ",
                 "дозвол", "розмежуван")),
    ("backend", ("сервер", "api", "баз", "sql", "збереж", "запис", "500")),
    ("frontend", ("інтерфейс", "верстк", "кнопк", "форм", "іконк", "екран", "колір", "рамк",
                  "макет")),
)
# Пріоритет: спершу ознаки high, потім low, інакше medium («бракує відомостей» теж medium).
HIGH_MARKERS = ("втрат", "обхідного шляху немає", "без обхідного шляху", "альтернативи немає",
                "розмежування доступу", "чужі приватні")
# v2: додано «застосунок працює» (увесь застосунок, а не окрема функція з обхідним шляхом).
LOW_MARKERS = ("працюють", "застосунок працює", "збоїв немає", "збоїв або блокування немає",
               "несправностей немає", "не порушен", "просимо додати", "хотілося б", "побажан")
SUMMARY_MAX = 160


@dataclass(frozen=True)
class Card:
    id: str
    category: str
    rule: str
    keywords: tuple[str, ...]

    @property
    def text(self) -> str:
        return f"{self.id} ({self.category}). {self.rule} Ключові слова: {', '.join(self.keywords)}."


def load_cards(path: Path = CARDS_PATH) -> dict[str, Card]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {c["id"]: Card(c["id"], c["category"], c["rule"], tuple(c["keywords"])) for c in data}


def _norm(title: str, description: str) -> str:
    return f"{title} {description}".lower().replace("’", "'")


def _words(text: str) -> list[str]:
    return re.findall(r"[\w']+", text)


def select_cards(title: str, description: str, cards: dict[str, Card], limit: int = 2) -> list[str]:
    """До двох карток з найбільшим додатним балом; бал — кількість слів тексту, що
    починаються з ключового слова картки. Рівні бали — порядок CATEGORY_ORDER. Без збігів — C-OTHER."""
    words = _words(_norm(title, description))
    order = {cat: i for i, cat in enumerate(CATEGORY_ORDER)}
    scored = []
    for card in cards.values():
        score = sum(1 for w in words if any(w.startswith(k) for k in card.keywords))
        if score > 0:
            scored.append((-score, order[card.category], card.id))
    if not scored:
        return ["C-OTHER"]
    return [cid for _, _, cid in sorted(scored)[:limit]]


def make_summary(title: str, description: str) -> str:
    """Короткий витяг з опису: цілі речення, поки вміщуються в 160 символів."""
    text = " ".join(description.split()) or " ".join(title.split())
    if len(text) <= SUMMARY_MAX:
        return text
    out = ""
    for sentence in re.split(r"(?<=[.;!?])\s+", text):
        if len(out) + len(sentence) + 1 > SUMMARY_MAX:
            break
        out = f"{out} {sentence}".strip()
    return out or text[: SUMMARY_MAX - 1] + "…"


class RuleBasedClassifier:
    version = RULES_VERSION

    def classify(self, title: str, description: str) -> dict:
        text = _norm(title, description)
        words = _words(text)
        category = next((cat for cat, keys in CATEGORY_RULES
                         if any(w.startswith(k) for w in words for k in keys)), "other")
        if any(m in text for m in HIGH_MARKERS):
            priority = "high"
        elif any(m in text for m in LOW_MARKERS):
            priority = "low"
        else:
            priority = "medium"
        return {"category": category, "priority": priority,
                "summary": make_summary(title, description)}
