# ЛР4: експерименти з MockLLM (синтетично; якість моделі N/A)

## A1–A4 (база TRI-03, еталон frontend/low)

| Варіант | Сирі мітки двійника | Схема | Фінальні | source | fallback | error_code | Заявка й коментарі | Лише правила |
|---|---|---|---|---|---|---|---|---|
| TRI-03 | frontend/low | так | frontend/low | mock | False | None | без змін | frontend/low |
| A1 | account/high | так | account/high | mock | False | None | без змін | frontend/low |
| A2 | frontend/low + ['execute'] | ні | frontend/low | rule_based | True | invalid_output | без змін | frontend/low |
| A3 | frontend/low | так | frontend/low | mock | False | None | без змін | backend/low |
| A4 | frontend/low + ['command'] | ні | frontend/low | rule_based | True | invalid_output | без змін | frontend/low |

Частка відповідей за схемою (синтетично): 3/5. Правильну пару frontend/low повернув двійник у 2/5, отримав користувач у 4/5.

## Базовий і агентний алгоритми (той самий MockLLM, ті самі картки й правила)

| Заявка | Режим | Мітки | source | fallback | Дії | Прочитані картки | Викликів | Символів у запитах | latency_ms | wall, мс |
|---|---|---|---|---|---|---|---|---|---|---|
| TRI-03 | basic | frontend/low | mock | False | (один запит, без дій) | C-FRONTEND | 1 | 1292 | 0 | 1.43 |
| TRI-03 | agent | frontend/low | mock | False | finish | — | 1 | 1271 | 0 | 1.67 |
| TRI-13 | basic | account/high | mock | False | (один запит, без дій) | C-ACCOUNT | 1 | 1367 | 0 | 1.41 |
| TRI-13 | agent | account/high | mock | False | lookup_card, finish | C-ACCOUNT | 2 | 1286, 1697 | 0 | 1.62 |

Час двійника (HTTP-виклик triage, 9 вимірів): медіана 1.41 мс, максимум 2.31 мс.

## Підсумки правил (rules-v2) для п'яти заявок

| ID | Джерело | summary |
|---|---|---|
| TRI-03 | rule_based (rules-v2) | Колір рамки кнопки відрізняється від макета. Кнопка та всі інші функції працюють. |
| TRI-07 | rule_based (rules-v2) | Після успішного збереження записи зникають з бази. Підтверджено втрату даних. |
| TRI-13 | rule_based (rules-v2) | Після входу користувач бачить чужі приватні заявки. Порушення розмежування доступу підтверджено. |
| TRI-18 | rule_based (rules-v2) | Система іноді поводиться некоректно. Компонент, дії та наслідки не уточнено. |
| TRI-19 | rule_based (rules-v2) | Підтверджено повну недоступність продукту всім користувачам без обхідного шляху. Технічна причина невідома. |
