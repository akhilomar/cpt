import itertools

import httpx
import pytest

from tests.conftest import mock_http
from watcher.http import Http
from watcher.models import FetchError

URL = "https://example.com/api"


def responder(*responses):
    queue = list(responses)

    def handler(request):
        if request.url.path == "/robots.txt":
            return robots_response
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item
    robots_response = httpx.Response(404)
    return handler


def make(*responses, robots=None):
    waits = []
    handler = responder(*responses)
    if robots is not None:
        inner = handler

        def handler(request):
            return robots if request.url.path == "/robots.txt" else inner(request)
    http = Http(transport=httpx.MockTransport(handler), sleep=waits.append,
                clock=itertools.count(0, 1000).__next__)
    return http, waits


def test_429_twice_then_ok():
    http, waits = make(httpx.Response(429), httpx.Response(429), httpx.Response(200, json={"a": 1}))
    assert http.get_json(URL) == {"a": 1}
    assert waits == [15, 30]


def test_retry_after_used_when_small_and_ignored_when_large():
    http, waits = make(httpx.Response(503, headers={"retry-after": "3"}),
                       httpx.Response(503, headers={"retry-after": "120"}),
                       httpx.Response(200, json=[]))
    http.get_json(URL)
    assert waits == [3, 4]


def test_404_not_retried():
    http, waits = make(httpx.Response(404))
    with pytest.raises(FetchError, match="HTTP 404"):
        http.get_json(URL)
    assert waits == []


def test_three_timeouts_then_ok_and_four_timeouts_fail():
    t = httpx.ReadTimeout("slow")
    http, _ = make(t, t, t, httpx.Response(200, json={}))
    assert http.get_json(URL) == {}
    http, _ = make(t, t, t, t)
    with pytest.raises(FetchError, match="ReadTimeout"):
        http.get_json(URL)


def test_invalid_json():
    http, _ = make(httpx.Response(200, text="<html>"))
    with pytest.raises(FetchError, match="invalid JSON"):
        http.get_json(URL)


def test_same_host_spacing():
    http, calls = mock_http({("GET", "https://a.com/"): [{}, {}], ("GET", "https://b.com/"): [{}]})
    http.get_json("https://a.com/1")
    http.get_json("https://b.com/1")
    http.get_json("https://a.com/2", min_interval=1.0)
    assert http.slept["t"] == pytest.approx(1.0)


@pytest.mark.parametrize("robots,allowed", [
    (httpx.Response(200, text="User-agent: *\nDisallow: /jobs"), False),
    (httpx.Response(200, text="User-agent: *\nDisallow: /\nAllow: /jobs"), True),  # longest match wins (Micron)
    (httpx.Response(404), True),
    (httpx.Response(403), True),
    (httpx.Response(503), False),
])
def test_robots(robots, allowed):
    http, _ = make(httpx.Response(200, text="page"), robots=robots)
    if allowed:
        assert http.get_text("https://example.com/jobs", html=True) == "page"
    else:
        with pytest.raises(FetchError, match="robots"):
            http.get_text("https://example.com/jobs", html=True)


def test_robots_not_checked_for_json():
    http, _ = make(httpx.Response(200, json={"ok": 1}),
                   robots=httpx.Response(200, text="User-agent: *\nDisallow: /"))
    assert http.get_json("https://example.com/jobs") == {"ok": 1}


def test_dump_dir_writes_one_file_per_response(tmp_path):
    handler = responder(httpx.Response(200, json={"a": 1}), httpx.Response(200, text="<p>"))
    http = Http(transport=httpx.MockTransport(handler), sleep=lambda s: None, dump_dir=tmp_path)
    http.get_json(URL)
    http.get_text(URL)
    assert sorted(p.suffix for p in tmp_path.iterdir()) == [".html", ".json"]


def test_robots_allows_paths_it_does_not_list():
    http, _ = make(httpx.Response(200, text="page"),
                   robots=httpx.Response(200, text="User-agent: *\r\nDisallow:/search-jobs/\r\n"))
    assert http.get_text("https://example.com/sitemap.xml", html=True) == "page"


def test_robots_timeout_is_retried_before_disallowing():
    seen = []

    def handler(request):
        if request.url.path == "/robots.txt":
            seen.append(1)
            if len(seen) == 1:
                raise httpx.ConnectTimeout("blip")
            return httpx.Response(200, text="User-agent: *\nDisallow: /private")
        return httpx.Response(200, text="page")
    http = Http(transport=httpx.MockTransport(handler), sleep=lambda s: None)
    assert http.get_text("https://example.com/jobs", html=True) == "page" and len(seen) == 2
