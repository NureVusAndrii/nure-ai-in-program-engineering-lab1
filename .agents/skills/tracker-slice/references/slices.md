# Зрізи Mini Issue Tracker

Розділи docs/ вказано посиланнями; правила не копіюються (єдине джерело — docs/).
Маршрути розміщено в app/routes.py, фабрика застосунку — в app/main.py.
Скорочення: RQ = docs/requirements.md, API = docs/api-contract.md.

## A. Створення й читання (FR-01, FR-02, FR-07)
- Код (app/): schemas.py, services.py, routes.py, database.py
- Тести (tests/): conftest.py, test_issues.py
- Читати: API §1–§3 — POST /issues, GET /issues, GET /issues/{id}; RQ §6 (Issue), §9, §10
- Критерії: RQ §5 — US-01 (AC-01-01…AC-01-07), US-02 (AC-02-01), US-03 (AC-03-01…AC-03-03)
- Сценарії: T01, T02, T03, T13

## B. Зміни й стани (FR-03, FR-04, FR-05)
- Код (app/): schemas.py, services.py, routes.py
- Тести (tests/): test_issues.py
- Читати: API §2 і розділи PATCH /issues/{id}, PATCH /issues/{id}/status;
  RQ §7 (T-01…T-09, §7.1), §8 (P-01…P-09, атомарність), §9
- Критерії: RQ §5 — US-04 (AC-04-01…AC-04-07), US-05 (AC-05-01…AC-05-07), US-06 (AC-06-01…AC-06-03)
- Сценарії: T07, T08, T09, T10, T14

## C. Коментарі (FR-06)
- Код (app/): schemas.py, services.py, routes.py
- Тести (tests/): test_comments.py
- Читати: API — POST і GET /issues/{id}/comments; RQ §6 (Comment), §7.1, §10
- Критерії: RQ §5 — US-07 (AC-07-01…AC-07-07)
- Сценарії: T11, T12

## D. Фільтри (FR-02)
- Код (app/): schemas.py, services.py, routes.py
- Тести (tests/): test_issues.py
- Читати: API — GET /issues, параметри status і priority; RQ §9 (R-04), §10
- Критерії: RQ §5 — US-02 (AC-02-02…AC-02-05)
- Сценарії: T04, T05, T06
