# Mini Issue Tracker

Навчальний REST-сервіс обліку заявок (ХНУРЕ, «AI в програмній інженерії», ЛР1–ЛР4).
Команда ПЗПІ-23-7: Гарнат А. С., Лівшиць Л. С., Вус А. М., Куликов О. В., Макаров Д. В.

Специфікація (ЛР1) — `docs/requirements.md`, `docs/api-contract.md`, `docs/architecture.md`.
Звіти: ЛР2 — `docs/lab-02.md`, ЛР3 — `docs/lab-03.md`.

## Вимоги

- Python 3.11+ (перевірено на Python 3.13.12, macOS).
- Залежності зафіксовано в `requirements-lock.txt` (FastAPI, Pydantic, Uvicorn, pytest, httpx, Ruff).

## Встановлення з чистого клону

```bash
python -m venv .venv
# Linux/macOS:        source .venv/bin/activate
# Windows cmd:        .venv\Scripts\activate.bat
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
```

## Запуск

```bash
python -m uvicorn app.main:create_app --factory --host 127.0.0.1
```

Застосунок створюється фабрикою `create_app(db_path)`, глобального `app` немає: так імпорт
у тестах не створює робочу базу. Тому в команді є `--factory`.

- Документація API (Swagger UI): http://127.0.0.1:8000/docs
- Робоча база: `data/issues.db` (створюється автоматично, у Git не потрапляє).
  Інший файл: змінна `ISSUES_DB_PATH`, наприклад `ISSUES_DB_PATH=data/demo.db`.

Сервіс прив'язаний до `127.0.0.1` і не призначений для публічного розміщення.

## Тести та лінтер

```bash
python -m pytest -q
python -m ruff check app tests --select E4,E7,E9,F,I
```

Кожен тест працює з окремою тимчасовою базою (`tmp_path`); фікстура в `tests/conftest.py`
перевіряє, що `data/issues.db` після прогону не змінився (NFR-03).

## ЛР3: покриття, Bandit, мутації

```bash
mkdir -p reports/lr3
python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=json:reports/lr3/coverage-t1.json
python -m bandit -r app -f json -o reports/lr3/bandit-r0.json
python scripts/lr3_matrix.py control   # контрольні запити R0, M1–M3
python scripts/lr3_matrix.py matrix    # T0/T1 × R0/M1–M3 -> reports/lr3/matrix.csv, runs/
python scripts/lr3_matrix.py fixes     # fail -> fix -> pass для M1 і M3, патчі в reports/lr3/patches/
python scripts/lr3_matrix.py bandit    # Bandit для M3 і виправленої M3
python scripts/lr3_matrix.py timing    # час повного прогону T0 і T1 на R0
```

Мутації й виправлення лежать у гілках `exp/m1`, `exp/m2`, `exp/m3`, `exp/m1-fix`, `exp/m3-fix` (від `lab02-implemented`),
у `main` не зливаються. Скрипт експортує `app/` і `tests/` потрібних комітів у тимчасову теку, робоча копія не змінюється.

## Приклад роботи з API

```bash
curl -s -X POST localhost:8000/issues -H 'Content-Type: application/json' \
     -d '{"title": "Login fails", "description": "500 on submit", "priority": "high"}'
curl -s -X PATCH localhost:8000/issues/1 -H 'Content-Type: application/json' -d '{"assignee_id": 2}'
curl -s -X POST localhost:8000/issues/1/comments -H 'Content-Type: application/json' \
     -d '{"author_id": 1, "text": "Reproduced"}'
curl -s -X PATCH localhost:8000/issues/1/status -H 'Content-Type: application/json' -d '{"status": "CLOSED"}'
curl -s -X PATCH localhost:8000/issues/1/status -H 'Content-Type: application/json' -d '{"status": "OPEN"}'   # 409
curl -s 'localhost:8000/issues?status=OPEN&priority=high'
```

## Маршрути

| Метод і шлях | Призначення |
|---|---|
| GET /health | перевірка запуску |
| GET /users | два тестові користувачі |
| POST /issues | створити заявку |
| GET /issues | список; фільтри `status`, `priority` (разом — AND) |
| GET /issues/{id} | одна заявка |
| PATCH /issues/{id} | часткова зміна `title`, `description`, `priority`, `assignee_id` |
| PATCH /issues/{id}/status | зміна статусу за матрицею переходів |
| POST /issues/{id}/comments | додати коментар |
| GET /issues/{id}/comments | коментарі заявки |

FR-08 (рекомендація AI) буде реалізовано в ЛР4.

## Skill для AI-агентів

Skill `tracker-slice` лежить у `.agents/skills/tracker-slice/` (Codex, Copilot, Cursor,
Gemini CLI, OpenCode). Claude Code шукає Skills у `.claude/skills/`, тому там є символьне
посилання `.claude/skills/tracker-slice -> ../../.agents/skills/tracker-slice`.
На Windows без увімкнених symlink у Git (`git config core.symlinks true`) посилання
стає текстовим файлом — тоді скопіюйте теку вручну.

## Навчальні обмеження

- Немає автентифікації: `author_id` і `assignee_id` — це вибір із довідника, а не підтвердження особи.
- Немає видалення заявок, пагінації, повнотекстового пошуку, frontend, Docker.
- Дані синтетичні; не зберігайте в сервісі персональні дані.
