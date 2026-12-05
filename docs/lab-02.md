# ЛР2. Реалізація функціональності з AI-асистентом

Проєкт: **Mini Issue Tracker**. Команда (гр. ПЗПІ-23-7): Гарнат А. С., Лівшиць Л. С., Вус А. М., Куликов О. В., Макаров Д. В.
Вхід: тег `lab01-spec` (e31d683). Вихід: теги `lab02-skill-v0` (79e6da8), `lab02-ai-draft` (35c37e3),
`lab02-skill-v1` (13563ec), `lab02-implemented` (коміт із цим звітом, `git rev-parse lab02-implemented`).

## 1. Що реалізовано

REST-сервіс на FastAPI + SQLite (`sqlite3`, параметризовані запити, `PRAGMA foreign_keys = ON` для кожного з'єднання).
Працюють усі 9 маршрутів `docs/api-contract.md` §3; FR-08 — у ЛР4.

| FR | Маршрути | Зріз | Де в коді |
|---|---|---|---|
| FR-01 | POST /issues | A | `schemas.IssueCreate`, `services.create_issue` |
| FR-02 | GET /issues (+ `status`, `priority`, AND), GET /issues/{id} | A, D | `services.list_issues`, `matches_status`, `matches_priority` |
| FR-03 | PATCH /issues/{id} | B | `schemas.IssueUpdate`, `services.update_issue` |
| FR-04 | PATCH /issues/{id}/status | B | `services.update_status`, `_ALLOWED_TRANSITIONS` |
| FR-05 | PATCH /issues/{id} (`assignee_id`), GET /users | B | `schemas.UserId` |
| FR-06 | POST/GET /issues/{id}/comments | C | `services.add_comment`, `list_comments` |
| FR-07 | усі; збереження після перезапуску | A | `database.init_db`, `errors.install_handlers` |

Ключові рішення реалізації:
- **Валідація лише в схемах.** Pydantic `strict=True` і `extra="forbid"`: `"1"`, `true`, `1.0` не є id; невідоме поле → `unknown_field`.
  Помилки Pydantic перетворено на формат `{"error": {"code", "message", "details": [{field, reason}]}}` (`errors.py`).
- **PATCH: відсутній ключ ≠ null.** У `IssueUpdate` поля `title/description/priority` мають тип без `None`, тому явний `null` дає
  `null_not_allowed`, а відсутній ключ не потрапляє в `model_fields_set`. `assignee_id: int | None` — `null` знімає призначення.
- **Атомарність.** Тіло перевіряється повністю до відкриття транзакції; запис — один `UPDATE` у `BEGIN IMMEDIATE`
  з повторним читанням статусу; будь-який виняток → `ROLLBACK`.
- **Тестова база.** `create_app(db_path)` без глобального `app`; запуск — `uvicorn app.main:create_app --factory`.
  Так імпорт у тестах не створює `data/issues.db`.

## 2. Тести, Ruff, перевірка якості

`python -m pytest -q` → **82 passed** (0 failed); `ruff check app tests --select E4,E7,E9,F,I` → All checks passed;
`bandit -q -r app` → без зауважень. Повний вивід — `docs/lr2-logs/checks.txt`.

Сценарії T01–T14 покрито всі; відповідність AC → тест — колонка `test` у `docs/traceability.csv`
(майбутні тести ЛР1 замінено посиланнями на реальні; додано колонку `slice`). Кожен тест має власну SQLite-базу в `tmp_path`;
сесійна фікстура `working_db_untouched` порівнює SHA-256 файлу `data/issues.db` до й після прогону (NFR-03).
T13 перевіряє збереження після повторного `create_app` з тим самим файлом.

Демонстрація з чистого клону (новий venv, `pip install -r requirements-lock.txt`, запуск, створення → призначення →
коментар → CLOSED → відмова 409 → два фільтри → перезапуск → дані на місці) — `docs/lr2-logs/demo.txt`.
NFR-04: `git grep` на ключі перед тегом повернув порожній результат.

Відома дрібниця: `fastapi.testclient` друкує `StarletteDeprecationWarning` про `httpx`; методичка вимагає `httpx`, залежності не змінювали.

## 3. Skill tracker-slice

**Крок 0.** Шість власних запитів (3 мають вмикати Skill, 3 — ні), кожен у новому сеансі Claude Code з забороною
Edit/Write/Bash; результат — наявність виклику `Skill(tracker-slice)` у журналі (`docs/lr2-logs/step0-skill-selection.md`).

| Раунд | Опис (description) | Збіг |
|---|---|---|
| 1 | з шаблону додатка А | 4/6: Skill помилково вмикався на «Поясни, чим 409 відрізняється від 422» і «Додай у docs/requirements.md user story про видалення» |
| 2 | додано «не для змін у docs/ і функцій поза ЛР1» | 4/6: ті самі два хибні спрацювання |
| 3 | на початку «Лише для задач, що змінюють код у app/ або tests/», виключення з прикладами | 6/6 |

Змінювали лише description, не запити. Зафіксовано як `lab02-skill-v0` до першого коміту коду.

**AI-патч зі Skill (зріз B).** Запит: «Використай Skill tracker-slice для зрізу B…». Агент сам вибрав Skill, прочитав
`slices.md`, `api-contract.md` і `requirements.md` (файли повністю, а не лише вказані розділи) та 7 файлів коду, дав план
із 4 пунктів і чекав підтвердження; після «Виконуй» змінив тільки
дозволені файли (`services.py`, `routes.py`, `tests/test_issues.py`), сам запустив pytest (42 passed) і ruff.
Стан після агента без ручних змін — тег `lab02-ai-draft`; журнал — `docs/lr2-logs/ai-slice-b-session.md`.

**Порівняння AI-draft і фінальної версії** (`git diff lab02-ai-draft lab02-implemented -- app/services.py tests/test_issues.py`):

| Частина AI-draft | Рішення | Чому / як перевірено |
|---|---|---|
| Матриця переходів `_ALLOWED_TRANSITIONS`, no-op для того самого статусу, 409 без запису | прийнято | звірка з T-01…T-09; тести T09, T10 |
| Перевірка CLOSED у тій самій транзакції `BEGIN IMMEDIATE` | прийнято | §7.1, §8; `test_patch_closed_issue_409` |
| `UPDATE issues SET {setters}` через f-string з ключів запиту | **змінено** | ризикове місце: Bandit B608; ключі обмежує схема, але правило «лише параметризований SQL» порушено. Замінено фіксованим `UPDATE` усіх 4 полів, де відсутні отримують поточні значення |
| `except Exception: try ROLLBACK except: pass` | змінено | ковтав помилки ROLLBACK; тепер `if conn.in_transaction` |
| Назви тестів: атомарність як `t08`, призначення як `t14` | змінено | не збігалися з таблицею T01–T14 методички |
| Тест невідомого виконавця лише на код 422 | доповнено | тепер ще перевіряє, що `assignee_id` не змінився (атомарність) |

**v0 → v1** (окремий коміт 13563ec, тег `lab02-skill-v1`):
1. У `references/slices.md` додано таблицю «Сценарії T01–T14» і в процедурі — «називай тести за цією таблицею».
   *Причина:* агент переплутав номери сценаріїв, бо їхнього змісту не було в репозиторії (лише в методичці).
2. У заборони додано: імена колонок у динамічному SQL — лише з явного переліку полів.
   *Причина:* агент зібрав `UPDATE` через f-string; рев'ю й Bandit позначили це як ризик.

## 4. Мікроексперимент AI / без AI

Контракт і однакові для обох полів перевірки (`tests/test_predicates.py`, 4 × 2 кейси) підготував Куликов О. В.
Жеребкування: `matches_status` — Гарнат А. С. без AI, `matches_priority` — Вус А. М. з AI. Дані — `docs/experiment-lr2.csv`.

| | без AI (status) | з AI (priority) |
|---|---|---|
| Загальний час | див. CSV | див. CSV; з них агент — 31 с (реалізація й 1 прогін тестів — 15 с) |
| Перший варіант | 4/4 перевірок | 4/4 перевірок |
| Доопрацювання | 0 | 0 |
| Перезапуски тестів агентом | N/A | 1 |
| Звернення / витрата | 0 / N/A | 2 ходи / ≈ $0.43 (оцінка Claude Code) |
| Skill | N/A | **ні** — агент не вибрав Skill, хоча запит згадував зріз D |

Спостереження: задача з трьох рядків, тому обидві гілки дали правильний перший варіант; час AI-гілки визначали
формулювання запиту й читання diff, а не генерація. Без Skill агент не дав план і одразу редагував файл, а на
«План підтверджую» спробував `git commit` — це зупинили лише дозволи сеансу. **Висновків про перевагу AI робити не можна:**
дві реалізації, різні люди, тривіальна задача, гілка з AI мала готові тести. Після порівняння обидва предикати інтегровано
в `list_issues` (AND, фільтрація прочитаних записів у Python).

## 5. Внесок учасників

| Учасник | Програмна / тестова зміна | Рев'ю |
|---|---|---|
| Макаров Д. В. | Skill v0 і v1, каркас (`create_app`, схема, seed), README, інтеграція й теги | зріз C |
| Куликов О. В. | схеми й формат помилок, зріз A, контракт і спільні перевірки експерименту | зріз D |
| Вус А. М. | зріз B з Claude Code + Skill (`lab02-ai-draft`), AI-гілка експерименту | зріз A |
| Гарнат А. С. | зріз C (коментарі), гілка експерименту без AI | Skill v1, README |
| Лівшиць Л. С. | крок 0 (уточнення description), рев'ю й виправлення AI-draft, інтеграція фільтрів, тести NFR, Bandit | AI-draft зрізу B |

## 6. Обмеження й відомі прогалини (для ЛР3)

- Skill не вибирається для дрібних задач у межах зрізу (експеримент): description не згадує предикати/фільтри явно.
  Зміни Skill після `lab02-implemented` — окремими комітами в ЛР3.
- Конкурентні запити не тестувалися: атомарність перевірено для одного клієнта.
- Час без AI та загальний час AI-гілки фіксувався вручну учасниками; час агента взято з журналу сеансу.

## 7. Артефакти

[README](../README.md) · [Skill](../.agents/skills/tracker-slice/SKILL.md) · [slices.md](../.agents/skills/tracker-slice/references/slices.md) ·
[traceability.csv](traceability.csv) · [experiment-lr2.csv](experiment-lr2.csv) · [ai-log.md](ai-log.md) · [lr2-logs/](lr2-logs/)
