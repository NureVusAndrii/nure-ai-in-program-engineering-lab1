"""ЛР4: адаптер OllamaProvider без реальної моделі — локальний фейковий HTTP-сервер.

Вус А. М. Перевіряє лише HTTP-обробку адаптера: тіло запиту (stream=false, format),
витяг поля response, тайм-аут -> TimeoutError, недоступність -> ProviderUnavailable.
"""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from app.providers import OllamaProvider, ProviderUnavailable


class _Handler(BaseHTTPRequestHandler):
    delay = 0.0
    seen: list = []

    def do_POST(self):  # noqa: N802
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Handler.seen.append(body)
        time.sleep(_Handler.delay)
        out = json.dumps({"response": '{"category":"other"}', "done": True}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


@pytest.fixture
def server():
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    _Handler.delay, _Handler.seen = 0.0, []
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_adapter_sends_schema_and_returns_text(server):
    p = OllamaProvider("test-model", server)
    assert p.generate("prompt", {"type": "object"}) == '{"category":"other"}'
    sent = _Handler.seen[0]
    assert (sent["model"], sent["stream"], sent["format"]) == ("test-model", False, {"type": "object"})


def test_adapter_timeout(server):
    _Handler.delay = 0.5
    with pytest.raises(TimeoutError):
        OllamaProvider("m", server, timeout=0.1).generate("prompt")


def test_adapter_unavailable():
    with pytest.raises(ProviderUnavailable):
        OllamaProvider("m", "http://127.0.0.1:9", timeout=1).generate("prompt")
