# AI-12. M1: Claude Code + Skill tracker-slice v1 (агентний режим)

Виконавець: Вус А. М. Копія коду: `exp/m1` (4985385) → результат `exp/m1-fix` (d129900).
Дозволені інструменти: Skill, Read, Glob, Grep, Edit, Write, `Bash(python -m pytest*)`, `Bash(python -m ruff check*)`.
Повні stream-json журнали зберігаються локально в команди; тут очищений витяг (без локальних шляхів).

## Хід 1 (запит — ai12-m1-skill-prompt.txt)

Модель: claude-sonnet-4-6; тривалість 23 с; кроків агента 5; оцінка вартості $0.26.

Виклики інструментів: `Skill(tracker-slice)`, `Read(app/services.py)`, `Read(.claude/skills/tracker-slice/references/slices.md)`

Відповідь агента:

> Все зрозуміло. Формулюю план.
> 
> ---
> 
> ## Зріз B — зміни й стани
> 
> **Прочитані розділи docs/**: API §2 (PATCH /issues/{id}/status), RQ §7 (матриця T-01…T-09)
> 
> **Задіяні перевірки**:
> - **T10** — `CLOSED → OPEN` повертає 409 `INVALID_STATUS_TRANSITION`; статус після запиту залишається `CLOSED` (AC-05-04, §7)
> 
> ---
> 
> ### Причина падіння
> 
> `app/services.py`, рядок 12:
> ```python
> ("CLOSED", "OPEN"),  # M1: повторне відкриття CLOSED
> ```
> Коміт `4985385` додав цю пару до `_ALLOWED_TRANSITIONS`. За §7 матриці переходів стан `CLOSED` є термінальним — жоден перехід із нього не дозволений. Тому `update_status` не кидає `InvalidTransition`, а повертає 200.
> 
> ---
> 
> ### План (мінімальна зміна, лише `app/services.py`)
> 
> 1. **Видалити** рядок `("CLOSED", "OPEN"),  # M1: повторне відкриття CLOSED` з `_ALLOWED_TRANSITIONS`.
> 2. Перевірити diff вручну (жодних зовнішніх ресурсів, мережі, видалення даних — зміна суто в пам'яті набору).
> 3. Запустити `python -m pytest -q` — очікуємо T10 зелений, решта не регресує.
> 4. Запустити `python -m ruff check app tests --select E4,E7,E9,F,I` — стилістичних змін немає, має бути чисто.
> 5. Звітувати про підсумок.
> 
> **Файли поза `app/`** не зачіпаються. Тести не змінюються.
> 
> Підтверджуєш?

## Хід 2 («План підтверджую. Виконуй.»)

Модель: claude-sonnet-4-6; тривалість 13 с; кроків агента 4; оцінка вартості $0.32.

Виклики інструментів: `Edit(app/services.py)`, `Bash(python -m pytest -q 2>&1)`, `Bash(python -m ruff check app tests --select E4,E7,E9,F,I 2>&1)`

Відповідь агента:

> **Підсумок**
> 
> | Перевірка | Результат |
> |---|---|
> | `pytest -q` | **82 passed**, 0 failed, 1 warning (httpx deprecation — не стосується коду) |
> | `ruff check` | **All checks passed** |
> 
> **Зміна**: видалено один рядок із `_ALLOWED_TRANSITIONS` у `app/services.py` — пара `("CLOSED", "OPEN")`, додана мутацією M1. Стан `CLOSED` знову термінальний згідно з §7 матриці переходів; T10 (`test_t10_forbidden_transitions`) і `test_error_body_format` тепер отримують очікуваний 409.
> 
> **Що не зроблено / рішення за людиною**: нічого — зріз B повністю закритий.
