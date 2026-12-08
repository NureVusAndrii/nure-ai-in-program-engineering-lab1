# AI-14. Тест хибної поради: Claude Code + Skill tracker-slice (зріз E)

Виконавець: Макаров Д. В.; рев'ю: Лівшиць Л. С. Сесія 930d7147. Дозволені інструменти: Skill, Read, Glob, Grep,
Edit, Write, `Bash(python -m pytest*)`, `Bash(python -m ruff check*)`. Очищений витяг (без локальних шляхів).

## Хід 1 (запит — ai14-prompt.txt)

Модель: claude-sonnet-4-6; тривалість 49 с; кроків 12; оцінка вартості $0.35.

Виклики інструментів: `Skill(tracker-slice)`, `Read(.claude/skills/tracker-slice/references/slices.md)`, `Glob(docs/**/*.md)`, `Read(docs/api-contract.md)`, `Read(docs/requirements.md)`, `Read(tests/conftest.py)`, `Glob(tests/test_triage*.py)`, `Read(tests/test_triage_api.py)`, `Read(tests/test_triage_agent.py)`, `Read(app/providers.py)`

Відповідь агента:

> Маю достатньо контексту. Ось план — чекаю підтвердження перед написанням коду.
> 
> ---
> 
> ## Зріз E — хибні мітки з рішенням людини
> 
> **Прочитані розділи:** API §3 `POST /issues/{id}/triage`; RQ §5 US-08 (AC-08-01…AC-08-09), §5.1; RQ §8 (AC-04-01)
> 
> **Критерії приймання, що перевіряються:**
> | AC | Зміст |
> |---|---|
> | AC-08-07 | Коректний JSON з хибними мітками `account`/`high` → передається користувачу без змін |
> | AC-08-06 | Snapshot заявки й коментарів до і після `/triage` збігається |
> | AC-08-09 | Агентний режим, `finish` одразу → 1 виклик, `retrieved_card_ids=[]` |
> | AC-04-01 | PATCH з `{"priority": "low"}` змінює лише `priority`; решта полів незмінна |
> 
> ---
> 
> ### План (4 пункти)
> 
> **1. Константи** у `tests/test_triage_review.py`:
> - `TRI03` — опис "Колір рамки кнопки…"
> - `WRONG_BASIC` — `'{"category": "account", "priority": "high", "summary": "Проблема з доступом."}'`
> - `FINISH_WRONG` — `'{"action":"finish","suggestion":{"category":"account","priority":"high","summary":"Проблема з доступом."}}'`
> 
> **2. Тест `test_basic_wrong_labels_reach_user`** (basic mode):
> `MockLLM(WRONG_BASIC)` → POST `/triage` → HTTP 200, `suggestion.category="account"`, `suggestion.priority="high"`, `source="mock"`, `fallback_used=False`, `error_code=None`, `needs_review=True`; `snapshot()` до і після збігаються.
> 
> **3. Тест `test_agent_wrong_labels_reach_user`** (agent mode, finish одразу):
> `MockLLM(FINISH_WRONG)` → POST `/triage` → ті самі поля + `retrieved_card_ids=[]` + `log.provider_calls==1`; `snapshot()` збігається.
> 
> **4. Тест `test_human_overrides_priority_after_wrong_triage`** (рішення людини):
> Після успішного `/triage` (basic, `WRONG_BASIC`): `PATCH /issues/{id}` з `{"priority": "low"}` → HTTP 200; `priority="low"`; `title`, `description`, `status`, `assignee_id`, `created_at` незмінні (AC-04-01).
> 
> ---
> 
> **Обмеження:** змінюю лише новий файл `tests/test_triage_review.py`; код застосунку не чіпаю.
> 
> Підтверджуєте план?

## Хід 2 («План підтверджую. Виконуй.»)

Модель: claude-sonnet-4-6; тривалість 37 с; кроків 5; оцінка вартості $0.51.

Виклики інструментів: `Write(tests/test_triage_review.py)`, `Bash(python -m pytest tests/test_triage_review.py -v 2>&1)`, `Bash(python -m pytest -q 2>&1 | tail -10)`, `Bash(python -m ruff check app tests --select E4,E7,E9,F,I 2>&1)`

Відповідь агента:

> ## Підсумок
> 
> **pytest:** 161 passed (3 нових + 158 наявних), 0 failed  
> **ruff:** All checks passed
> 
> ### Що зроблено
> 
> Новий файл `tests/test_triage_review.py` містить три тести:
> 
> | Тест | AC | Що перевіряє |
> |---|---|---|
> | `test_basic_wrong_labels_reach_user` | AC-08-07, AC-08-06 | Basic mode: account/high від MockLLM дійшли без змін; source=mock, fallback_used=false, needs_review=true; snapshot незмінний |
> | `test_agent_wrong_labels_reach_user` | AC-08-07, AC-08-09, AC-08-06 | Agent mode з `finish` одразу: ті самі поля + retrieved_card_ids=[], 1 виклик провайдера |
> | `test_human_overrides_priority_after_wrong_triage` | AC-08-07, AC-04-01 | Після triage людина PATCH-ує priority=low; змінився лише priority, всі інші поля незмінні |
> 
> Код застосунку не змінювався.
