# Мікроексперимент, гілка AI: matches_priority

Інструмент: Claude Code 2.1.332, модель claude-sonnet-4-6, сесія b5362b20-cf45-4ca2-8358-0124d4b9b91b. Skill tracker-slice v1 був у репозиторії, але агент його **не вибрав**.
Час: хід 1 — 15 с (реалізація + 1 прогін pytest), хід 2 — 16 с. Показана вартість: $0.43.

## Хід 1. Запит
«Реалізуй предикат matches_priority(issue, value) в app/services.py за контрактом у коментарі над ним (зріз D, мікроексперимент). Перевірки вже є в tests/test_predicates.py. matches_status не змінюй — його робить інший учасник без AI.»

Інструменти: Glob, Read, Read, Edit, Bash(python -m pytest tests/test_predicates.py -v 2>&1)

Відповідь: Всі 4 тести для `matches_priority` — зелені. Провали — лише `matches_status` (ще `NotImplementedError`), яку за умовою задачі не чіпаю.

`matches_priority` реалізовано: 4/4 тестів проходять. Провали належать `matches_status`, яку реалізує інший учасник.

## Хід 2. Запит
«План підтверджую. Виконуй.»

Агент спробував `git add` і `git commit`; обидві команди відхилено дозволами (дозволені лише pytest і ruff).
Відповідь: Схоже, дозволи обмежують `git add`. Чи можеш підтвердити виконання цих команд, або дозволити git-операції у налаштуваннях?

Якщо хочеш — можу показати команди для ручного виконання:

```bash
git add app/services.py
git commit -m "Зріз D: реалізовано matches_priority (мікроексперимент ЛР2, крок 6)

Чиста функція: value=None → True, інакше точне порівняння issue[\"priority\"] == value
(регістр важливий). Всі 4 тести matches_priority зелені.

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"
```

Реалізацію завершено, 4/4 тестів зелені — залишилось лише закомітити.
