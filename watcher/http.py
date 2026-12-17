import logging
import os
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from . import __version__
from .models import FetchError

log = logging.getLogger("watcher")

RETRY_EXC = (httpx.TimeoutException, httpx.ConnectError, httpx.RemoteProtocolError)
BACKOFF = (2, 4, 8)  # waits between the 4 attempts
BACKOFF_429 = (15, 30, 60)  # "too many requests": back off for longer (Workday rate-limits bursts)
AGENT = "career-page-watcher"


def user_agent() -> str:
    repo = os.environ.get("GITHUB_REPOSITORY")
    return f"{AGENT}/{__version__}" + (f" (+https://github.com/{repo})" if repo else "")


def _retryable(status: int) -> bool:
    return status == 429 or 500 <= status < 600


def _retry_after(resp) -> int | None:
    value = resp.headers.get("retry-after", "") if resp is not None else ""
    return int(value) if value.isdigit() and int(value) <= 60 else None


class Http:
    def __init__(self, transport=None, sleep=time.sleep, clock=time.monotonic, dump_dir=None):
        self.dump_dir = Path(dump_dir) if dump_dir else None
        self.client = httpx.Client(
            timeout=20,
            follow_redirects=True,
            headers={"User-Agent": user_agent()},
            transport=transport,
            event_hooks={"response": [self._dump]} if dump_dir else {},
        )
        self.sleep, self.clock = sleep, clock
        self._last: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser] = {}
        self._dumped = 0

    def _dump(self, resp: httpx.Response) -> None:
        resp.read()
        self._dumped += 1
        ext = "json" if "json" in resp.headers.get("content-type", "") else "html"
        self.dump_dir.mkdir(parents=True, exist_ok=True)
        (self.dump_dir / f"{self._dumped:03d}-{resp.url.host}.{ext}").write_bytes(resp.content)

    def request(self, method: str, url: str, *, min_interval: float = 1.0, **kw) -> httpx.Response:
        host = urlsplit(url).hostname or ""
        resp, err = None, ""
        for attempt in range(4):
            wait = min_interval - (self.clock() - self._last.get(host, float("-inf")))
            if wait > 0:
                self.sleep(wait)
            self._last[host] = self.clock()
            try:
                resp = self.client.request(method, url, **kw)
            except RETRY_EXC as e:
                resp, err = None, f"{type(e).__name__} {url}"
            except httpx.HTTPError as e:
                raise FetchError(f"{type(e).__name__} {url}") from e
            else:
                if resp.status_code < 400:
                    return resp
                err = f"HTTP {resp.status_code} {url}"
                if not _retryable(resp.status_code):
                    raise FetchError(err)
            if attempt == 3:
                raise FetchError(err)
            slow = resp is not None and resp.status_code == 429
            self.sleep(_retry_after(resp) or (BACKOFF_429 if slow else BACKOFF)[attempt])
        raise AssertionError("unreachable")

    def get_json(self, url: str, **kw):
        return self._json(self.request("GET", url, **kw), url)

    def post_json(self, url: str, body, **kw):
        return self._json(self.request("POST", url, json=body, **kw), url)

    def get_text(self, url: str, *, html: bool = False, **kw) -> str:
        if html and not self.allowed(url):
            raise FetchError(f"blocked by robots.txt {url}")
        return self.request("GET", url, **kw).text

    @staticmethod
    def _json(resp: httpx.Response, url: str):
        try:
            return resp.json()
        except ValueError as e:
            raise FetchError(f"invalid JSON {url}") from e

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        rp = self._robots.get(base)
        if rp is None:
            rp = urllib.robotparser.RobotFileParser()
            try:  # same retries and spacing as any request, so one network blip does not block
                rp.parse(self.request("GET", base + "/robots.txt").text.splitlines())
            except FetchError as e:
                if str(e).startswith("HTTP 4"):
                    rp.allow_all = True  # RFC 9309: 4xx means no restrictions
                else:
                    rp.disallow_all = True  # RFC 9309: 5xx or unreachable means disallow
            # RFC 9309: the longest matching rule wins (Allow on a tie); robotparser takes the first in file order
            for entry in rp.entries + [e for e in [rp.default_entry] if e]:
                entry.rulelines.sort(key=lambda r: (len(r.path), r.allowance), reverse=True)
            self._robots[base] = rp
        return rp.can_fetch(AGENT, url)
