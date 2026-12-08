#!/bin/bash
# ЛР4: демонстрація FR-08 через справжній HTTP-сервер (uvicorn) без мережі й без LLM.
# 1) provider=disabled; 2) provider=mock, basic: правильна відповідь, невалідний JSON, тайм-аут;
# 3) provider=mock, agent: lookup_card -> finish. Запуск з кореня: bash scripts/demo_triage.sh
set -u
PORT=8765; DB="$(mktemp -d)/demo.db"; MOCK="$(mktemp -d)/mock.json"
start() {  # $1 = provider, $2 = mode
  ISSUES_DB_PATH="$DB" TRIAGE_PROVIDER="$1" TRIAGE_MODE="$2" TRIAGE_MOCK_FILE="$MOCK" \
    python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port $PORT >/dev/null 2>&1 &
  PID=$!; for _ in $(seq 40); do curl -s "localhost:$PORT/health" >/dev/null && break; sleep 0.25; done
}
stop() { kill $PID; wait $PID 2>/dev/null; }
req() { echo "\$ curl -X $1 $2${3:+ -d '$3'}"; if [ -n "${3:-}" ]; then
  curl -s -X "$1" "localhost:$PORT$2" -H 'Content-Type: application/json' -d "$3"; else
  curl -s -X "$1" "localhost:$PORT$2"; fi; echo; }

echo "## 1. TRIAGE_PROVIDER=disabled (за замовчуванням)"; start disabled basic
req POST /issues '{"title": "Навчальна заявка", "description": "Колір рамки кнопки відрізняється від макета. Кнопка та всі інші функції працюють."}'
req POST /issues/1/comments '{"author_id": 1, "text": "Перевірено"}'
req POST /issues/1/triage
req POST /issues/999/triage
stop

echo; echo "## 2. TRIAGE_PROVIDER=mock, basic: коректний JSON, потім \"{\", потім тайм-аут"
printf '%s' '["{\"category\":\"frontend\",\"priority\":\"low\",\"summary\":\"Колір рамки відрізняється від макета, кнопка працює.\"}", "{", "TIMEOUT"]' > "$MOCK"
start mock basic
req POST /issues/1/triage
req POST /issues/1/triage
req POST /issues/1/triage
req GET /issues/1
req GET /issues/1/comments
stop

echo; echo "## 3. TRIAGE_PROVIDER=mock, TRIAGE_MODE=agent: lookup_card -> finish (TRI-13)"
printf '%s' '["{\"action\":\"lookup_card\",\"card_id\":\"C-ACCOUNT\"}", "{\"action\":\"finish\",\"suggestion\":{\"category\":\"account\",\"priority\":\"high\",\"summary\":\"Користувач бачить чужі приватні заявки.\"}}"]' > "$MOCK"
start mock agent
req POST /issues '{"title": "Навчальна заявка", "description": "Після входу користувач бачить чужі приватні заявки. Порушення розмежування доступу підтверджено."}'
req POST /issues/2/triage
stop
