import json
import socket
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

from watcher.http import Http

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 11, 28, 6, 7, tzinfo=timezone.utc)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def guard(*args, **kwargs):
        raise RuntimeError("tests must not open network connections")
    monkeypatch.setattr(socket.socket, "connect", guard)


def load_fixture(provider: str, name: str):
    path = FIXTURES / provider / name
    text = path.read_text(encoding="utf-8")
    return json.loads(text) if path.suffix == ".json" else text


def mock_http(routes: dict, robots: str = "") -> tuple[Http, list]:
    """routes: {(method, url_prefix): [response, ...]} answered in order. A response is a
    dict/list (JSON), a str (HTML), an int (status) or an Exception to raise."""
    queues = {k: list(v) for k, v in routes.items()}
    calls = []

    def handler(request: httpx.Request):
        url = str(request.url)
        calls.append((request.method, url, request.content))
        if url.endswith("/robots.txt"):
            return httpx.Response(200, text=robots)
        for (method, prefix), queue in sorted(queues.items(), key=lambda kv: -len(kv[0][1])):
            if request.method == method and url.startswith(prefix):
                assert queue, f"no responses left for {method} {prefix}"
                item = queue.pop(0)
                if isinstance(item, Exception):
                    raise item
                if isinstance(item, int):
                    return httpx.Response(item)
                if isinstance(item, str):
                    return httpx.Response(200, text=item, headers={"content-type": "text/html"})
                return httpx.Response(200, json=item)
        raise AssertionError(f"unexpected request {request.method} {url}")

    clock = {"t": 0.0}

    def sleep(seconds):
        clock["t"] += seconds

    http = Http(transport=httpx.MockTransport(handler), sleep=sleep, clock=lambda: clock["t"])
    http.slept = clock
    return http, calls


class FakeSend:
    def __init__(self, ok=True):
        self.ok, self.pushes = ok, []

    def __call__(self, http, topic, title, message, click=None, priority=3, tags=()):
        self.pushes.append({"title": title, "message": message, "click": click,
                            "priority": priority, "tags": tuple(tags)})
        return self.ok if not callable(self.ok) else self.ok(title)
