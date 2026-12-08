"""ЛР4: оцінювання класифікатора за правилами та пошуку карток (§7–§8 методички).

Класифікатор і пошук отримують лише title і description; expected_* бачить тільки цей скрипт.
Скрипт викликає функцію опрацювання напряму (TriageService.triage_text) з provider=disabled,
тобто без звернень до моделі. Для реальної моделі (за наявності) -- --provider llm зі спільним
лічильником викликів і зупинкою після 30.

Запуск з кореня репозиторію:
    python scripts/evaluate_triage.py --data data/triage-dev.jsonl --run-id dev-rules-v1
    python scripts/evaluate_triage.py --data data/triage-test.jsonl --run-id test-rules-v1
Результат: reports/lr4/<run-id>.jsonl (рядок на заявку) і reports/lr4/<run-id>-metrics.json.
"""

import argparse
import json
import statistics
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.rules import RULES_VERSION  # noqa: E402
from app.triage import PROMPT_VERSION, TriageService  # noqa: E402

OUT = ROOT / "reports" / "lr4"
CARD_OF = {"account": "C-ACCOUNT", "backend": "C-BACKEND", "frontend": "C-FRONTEND",
           "other": "C-OTHER"}
LLM_CALL_LIMIT = 30


class CountingProvider:
    """Обгортка реального провайдера: спільний лічильник, зупинка після LLM_CALL_LIMIT."""

    def __init__(self, inner):
        self.inner, self.source, self.calls = inner, inner.source, 0

    def generate(self, prompt, schema=None):
        if self.calls >= LLM_CALL_LIMIT:
            raise SystemExit("Ліміт 30 викликів реальної моделі вичерпано")
        self.calls += 1
        return self.inner.generate(prompt, schema)


def git_rev() -> str:
    return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                          capture_output=True, text=True).stdout.strip() or "N/A"


def evaluate(data: Path, run_id: str, provider_name: str, model: str) -> dict:
    provider = None
    if provider_name == "llm":
        from app.providers import OllamaProvider
        provider = CountingProvider(OllamaProvider(model))
    service = TriageService(provider, "basic")
    records = [json.loads(line) for line in data.read_text(encoding="utf-8").splitlines() if line]
    rows = []
    for rec in records:
        run = service.triage_text(0, rec["title"], rec["description"])  # лише вхідні поля
        r = run.response
        rows.append({
            "run_id": run_id, "id": rec["id"], "mode": "basic", "provider": provider_name,
            "model": model if provider_name == "llm" else "N/A",
            "rules_version": RULES_VERSION, "prompt_version": PROMPT_VERSION,
            "code_rev": git_rev(), "source": r["source"],
            "expected_category": rec["expected_category"],
            "expected_priority": rec["expected_priority"],
            "category": r["suggestion"]["category"], "priority": r["suggestion"]["priority"],
            "summary": r["suggestion"]["summary"],
            "raw_valid": run.raw_valid[-1] if run.raw_valid else "N/A",
            "fallback_used": r["fallback_used"], "error_code": r["error_code"],
            "provider_calls": run.provider_calls, "latency_ms": r["latency_ms"],
            "selected_card_ids": run.selected_card_ids,
            "retrieved_card_ids": r["retrieved_card_ids"],
        })
    n = len(rows)
    cat = sum(x["category"] == x["expected_category"] for x in rows)
    pri = sum(x["priority"] == x["expected_priority"] for x in rows)
    both = sum(x["category"] == x["expected_category"] and x["priority"] == x["expected_priority"]
               for x in rows)
    hit = sum(CARD_OF[x["expected_category"]] in x["selected_card_ids"] for x in rows)
    attempts = sum(x["provider_calls"] for x in rows)
    valid = sum(x["raw_valid"] is True for x in rows)
    lat = [x["latency_ms"] for x in rows]
    metrics = {
        "run_id": run_id, "data": data.name, "n": n, "provider": provider_name,
        "rules_version": RULES_VERSION, "code_rev": git_rev(),
        "category_accuracy": f"{cat}/{n}", "priority_accuracy": f"{pri}/{n}",
        "both_accuracy": f"{both}/{n}", "hit_at_2": f"{hit}/{n}",
        "schema_valid_share": f"{valid}/{attempts}" if attempts else "N/A",
        "fallback_share": f"{sum(x['fallback_used'] for x in rows)}/{n}",
        "latency_ms": {"median": statistics.median(lat), "max": max(lat), "n": n},
        "llm_quality": "N/A" if provider_name != "llm" else "див. рядки",
        "errors": [{k: x[k] for k in ("id", "expected_category", "expected_priority",
                                      "category", "priority")}
                   for x in rows if (x["category"], x["priority"])
                   != (x["expected_category"], x["expected_priority"])],
        "hit_misses": [x["id"] for x in rows if CARD_OF[x["expected_category"]]
                       not in x["selected_card_ids"]],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"{run_id}.jsonl", "w", encoding="utf-8") as f:
        for x in rows:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    (OUT / f"{run_id}-metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return metrics


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/triage-test.jsonl")
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--provider", choices=["disabled", "llm"], default="disabled")
    ap.add_argument("--model", default="N/A")
    a = ap.parse_args()
    m = evaluate(ROOT / a.data, a.run_id, a.provider, a.model)
    print(json.dumps(m, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
