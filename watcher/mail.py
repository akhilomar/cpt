"""Job-alert emails, for companies the watcher cannot fetch (Workday answers it with HTTP 429).
Reads unread mail under the Gmail label "job-alerts" over IMAP and pushes every linked job
title that matches roles.yaml. A mail is marked read only after all its pushes went out."""
import email
import imaplib
import logging
import os
from email import policy
from email.utils import parseaddr
from html.parser import HTMLParser

from . import notify
from .config import ConfigError, load_roles
from .http import Http
from .match import match

log = logging.getLogger("watcher")
LABEL = "job-alerts"


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self._href, self._text = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href, self._text = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self._href:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href:
            self.links.append((" ".join(" ".join(self._text).split()), self._href))
            self._href = None


# shortcut: a job counts only if its title is the link text (true for Workday alerts);
# upgrade with a per-sender rule if an alert puts the title outside the link.
def pushes_for(msg, roles) -> list[dict]:
    body = msg.get_body(preferencelist=("html",))
    if body is None:
        return []
    parser = _Links()
    parser.feed(body.get_content())
    name, addr = parseaddr(str(msg["From"]))
    company, out, done = name or addr, [], set()
    for title, url in parser.links:
        if title and title.lower() not in done and match(title, lambda: None, roles).result == "accept":
            done.add(title.lower())
            out.append({"title": f"{title} - {company}", "message": f"job-alert email: {msg['Subject']}",
                        "click": url, "priority": 4, "tags": ("briefcase", "email")})
    return out


def run(dry_run=False, send=notify.send, imap=None) -> int:
    user, password, topic = (os.environ.get(k) for k in ("GMAIL_USER", "GMAIL_APP_PASSWORD", "NTFY_TOPIC"))
    if not (user and password):
        log.info("mail: GMAIL_USER / GMAIL_APP_PASSWORD not set, skipped")
        return 0
    if not topic and not dry_run:
        raise ConfigError("NTFY_TOPIC is not set")
    roles, http = load_roles(), Http()
    imap = imap or imaplib.IMAP4_SSL("imap.gmail.com")
    try:
        imap.login(user, password)
    except imaplib.IMAP4.error as e:
        log.error("mail: Gmail login failed (%s); check the app password", e)
        return 1
    if imap.select(LABEL)[0] != "OK":
        log.error("mail: no Gmail label %r", LABEL)
        return 1
    for num in imap.search(None, "UNSEEN")[1][0].split():
        msg = email.message_from_bytes(imap.fetch(num, "(BODY.PEEK[])")[1][0][1], policy=policy.default)
        pushes = pushes_for(msg, roles)
        log.info("mail: %r, %d matching jobs", msg["Subject"], len(pushes))
        if dry_run:
            for p in pushes:
                log.info("would push: %s | %s", p["title"], p["click"])
        elif all([send(http, topic, **p) for p in pushes]):  # a list, so every push is tried
            imap.store(num, "+FLAGS", "\\Seen")
    imap.logout()
    return 0
