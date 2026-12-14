from email.message import EmailMessage

from watcher import mail
from watcher.config import load_roles

HTML = """<p>New jobs for your alert</p>
<a href="https://x.wd1.myworkdayjobs.com/job/1"><b>Senior Data Engineer</b></a>
<a href="https://x.wd1.myworkdayjobs.com/job/1?dup">Senior Data Engineer</a>
<a href="https://x.wd1.myworkdayjobs.com/job/2">Sales Manager</a>
<a href="https://x.wd1.myworkdayjobs.com/unsubscribe">Unsubscribe</a>"""


def alert() -> bytes:
    m = EmailMessage()
    m["From"], m["Subject"] = "Nasdaq <nasdaq@myworkday.com>", "Jobs for you"
    m.set_content("plain")
    m.add_alternative(HTML, subtype="html")
    return m.as_bytes()


def test_pushes_only_matching_titles_once():
    from email import message_from_bytes, policy
    pushes = mail.pushes_for(message_from_bytes(alert(), policy=policy.default), load_roles())
    assert [(p["title"], p["click"]) for p in pushes] == [
        ("Senior Data Engineer - Nasdaq", "https://x.wd1.myworkdayjobs.com/job/1")]


class FakeImap:
    def __init__(self):
        self.flagged = []

    def login(self, *a): pass
    def select(self, label): return ("OK", [b"1"])
    def search(self, *a): return ("OK", [b"1"])
    def fetch(self, num, spec): return ("OK", [(b"1", alert())])
    def store(self, num, *a): self.flagged.append(num)
    def logout(self): pass


def test_mail_marked_read_only_after_push(monkeypatch):
    monkeypatch.setenv("GMAIL_USER", "u")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "p")
    monkeypatch.setenv("NTFY_TOPIC", "t")
    failed, ok = FakeImap(), FakeImap()
    assert mail.run(send=lambda *a, **k: False, imap=failed) == 0
    assert mail.run(send=lambda *a, **k: True, imap=ok) == 0
    assert failed.flagged == [] and ok.flagged == [b"1"]


def test_no_gmail_secrets_skips(monkeypatch):
    monkeypatch.delenv("GMAIL_USER", raising=False)
    assert mail.run(imap=object()) == 0
