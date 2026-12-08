"""Провайдери тексту для FR-08 (ЛР4): тестовий двійник і адаптер локальної моделі.

Провайдер лише отримує готовий запит (prompt) і повертає текст. Читання файлів, SQL і зміна
заявок поза його інтерфейсом. Очікувані збої:
- TimeoutError — перевищено час очікування (error_code=timeout);
- ProviderUnavailable (ConnectionError) — сервіс моделі недоступний (error_code=unavailable).
"""

import json
import os
import socket
import urllib.error
import urllib.request
from collections import deque
from typing import Protocol


class ProviderUnavailable(ConnectionError):
    """Сервіс моделі недоступний або повернув не-200."""


class TextProvider(Protocol):
    source: str  # "mock" або "llm" — джерело поради за успіху

    def generate(self, prompt: str, schema: dict | None = None) -> str: ...


class MockLLM:
    """Тестовий двійник: черга заданих відповідей або винятків; записує отримані запити."""

    source = "mock"

    def __init__(self, *responses):
        self.responses = deque(responses)
        self.prompts: list[str] = []

    def generate(self, prompt: str, schema: dict | None = None) -> str:
        self.prompts.append(prompt)
        if not self.responses:
            raise AssertionError("Незапланований виклик провайдера")
        response = self.responses.popleft()
        if isinstance(response, Exception):
            raise response
        return response

    @classmethod
    def from_file(cls, path: str) -> "MockLLM":
        """Для демонстрації без тестів: JSON-масив рядків; "TIMEOUT"/"UNAVAILABLE" — збої."""
        items = json.loads(open(path, encoding="utf-8").read())
        special = {"TIMEOUT": TimeoutError("mock timeout"),
                   "UNAVAILABLE": ProviderUnavailable("mock unavailable")}
        return cls(*[special.get(x, x) for x in items])


class OllamaProvider:
    """Адаптер локальної Ollama: POST /api/generate, stream=false, JSON Schema у format.

    Один виклик — одна спроба, без автоматичних повторів; тайм-аут 8 с.
    """

    source = "llm"

    def __init__(self, model: str, url: str = "http://127.0.0.1:11434", timeout: float = 8.0,
                 options: dict | None = None):
        self.model, self.url, self.timeout = model, url.rstrip("/"), timeout
        self.options = options or {"temperature": 0}

    def generate(self, prompt: str, schema: dict | None = None) -> str:
        body = {"model": self.model, "prompt": prompt, "stream": False, "options": self.options}
        if schema is not None:
            body["format"] = schema
        req = urllib.request.Request(
            f"{self.url}/api/generate", data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        try:  # URL задає лише конфігурація застосунку (OLLAMA_URL), не дані заявки
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # nosec B310
                payload = json.loads(resp.read().decode("utf-8"))
        except (TimeoutError, socket.timeout) as exc:
            raise TimeoutError("model timeout") from exc
        except urllib.error.URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise TimeoutError("model timeout") from exc
            raise ProviderUnavailable(str(exc.reason)) from exc
        except (ValueError, OSError) as exc:  # HTTP-тіло не JSON, обрив з'єднання
            raise ProviderUnavailable(type(exc).__name__) from exc
        text = payload.get("response")
        if not isinstance(text, str):
            raise ProviderUnavailable("no response field")
        return text


def provider_from_env() -> TextProvider | None:
    """TRIAGE_PROVIDER: disabled (за замовчуванням) | mock | llm. Ключів не потребує (NFR-04/05)."""
    name = os.environ.get("TRIAGE_PROVIDER", "disabled")
    if name == "disabled":
        return None
    if name == "mock":
        return MockLLM.from_file(os.environ["TRIAGE_MOCK_FILE"])
    if name == "llm":
        return OllamaProvider(os.environ.get("OLLAMA_MODEL", "qwen2.5:3b"),
                              os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"))
    raise ValueError(f"Unknown TRIAGE_PROVIDER={name!r}")
