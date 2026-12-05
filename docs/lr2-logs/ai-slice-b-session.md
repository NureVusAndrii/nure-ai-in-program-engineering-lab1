# Агентна задача: зріз B зі Skill tracker-slice v0

Інструмент: Claude Code 2.1.332, модель claude-sonnet-4-6, сесія 04ae5e2d-b2d7-459b-b0d6-f9d35551ba41.
Дозволені інструменти: Skill, Read, Glob, Grep, Edit, Write, `Bash(python -m pytest*)`, `Bash(python -m ruff check*)`.
Час: хід 1 (план) — 45 с, хід 2 (реалізація і перевірки) — 159 с. Показана вартість: $1.20.

## Хід 1. Запит
«Використай Skill tracker-slice для зрізу B: часткове редагування PATCH /issues/{id}, окрема зміна статусу PATCH /issues/{id}/status за таблицею станів, призначення і зняття виконавця.»

Інструменти агента: Skill(tracker-slice), Read, Read, Read, Read, Read, Read, Read, Read, Read, Read, Read

## Хід 1. Відповідь агента (план)
---

**Зріз B** — зміни й стани (FR-03, FR-04, FR-05)

**Прочитані розділи:** API §2, PATCH /issues/{id}, PATCH /issues/{id}/status; RQ §7 (T-01…T-09, §7.1), §8 (P-01…P-09), §9

---

## Перевірки

| Критерій | Що перевіряє |
|---|---|
| AC-04-01…07 | Часткове редагування: одне поле, атомарність, порожнє тіло, статус як поле, null_not_allowed, закрита заявка, не знайдено |
| AC-05-01…07 | Усі дозволені/заборонені переходи T-01…T-09, невалідний enum |
| AC-06-01…03 | Призначити виконавця, зняти (null), невалідний assignee_id |

**Сценарії: T07, T08, T09, T10, T14**

---

## План (4 пункти)

1. **`services.py`** — `update_issue(issue_id, data: IssueUpdate)`:  
   `BEGIN IMMEDIATE`, re-read статус у транзакції → якщо CLOSED → `IssueClosed`; будує parameterized `UPDATE` лише з `data.changes()`; повертає актуальну заявку.

2. **`services.py`** — `update_status(issue_id, data: StatusUpdate)`:  
   `BEGIN IMMEDIATE`, re-read статус → no-op якщо той самий (T-01, T-05, T-09); `InvalidTransition` для заборонених (T-04, T-07, T-08); інакше `UPDATE`.

3. **`routes.py`** — два нові маршрути:  
   `PATCH /issues/{id}` (тіло `IssueUpdate` → 200) і `PATCH /issues/{id}/status` (тіло `StatusUpdate` → 200).

4. **`tests/test_issues.py`** — тести T07–T10, T14, що покривають AC-04-01…07, AC-05-01…07, AC-06-01…03.

---

Підтверджуєте план? Якщо так — реалізую.

## Хід 2. Запит
«План підтверджую. Виконуй.»

Інструменти агента: Edit, Edit, Edit, Edit, Edit, Bash(python -m pytest -q 2>&1), Bash(python -m ruff check app tests --select E4,E7,E9,F,I 2>&1)

## Хід 2. Підсумок агента
Усі перевірки пройшли.

---

## Підсумок

**pytest:** 42 passed (0 failed) — включно з 16 новими тестами Зрізу B.  
**ruff:** All checks passed.

### Що зроблено

| Файл | Зміни |
|---|---|
| `app/services.py` | `update_issue` (BEGIN IMMEDIATE, CLOSED-guard, parameterized UPDATE) і `update_status` (матриця T-01…T-09, no-op, InvalidTransition) |
| `app/routes.py` | `PATCH /issues/{id}` і `PATCH /issues/{id}/status` |
| `tests/test_issues.py` | 16 тестів: T07–T10, T14; покривають AC-04-01…07, AC-05-01…07, AC-06-01…03 |

### Що не зроблено / рішення за людиною

- Зріз C (коментарі FR-06) і Зріз D (фільтри FR-02) — окремі ітерації.
- `StarletteDeprecationWarning` щодо `httpx` — не стосується зрізу, зміна залежностей заборонена.
