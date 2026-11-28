import logging
import os
import re
from datetime import datetime, timezone

from .http import Http
from .match import stack_found
from .models import FetchError

log = logging.getLogger("watcher")
NTFY = "https://ntfy.sh/"
MAX_LINES = 20
EXCERPT = 240


# ponytail: the requirements line is the text after the first configured heading, cut at 240
# characters; upgrade to provider fields (as done for Jibe's "qualifications") where a site has them.
def requirements_excerpt(description: str | None, headings) -> str | None:
    """Text after the first requirements heading (roles.yaml requirement_headings)."""
    text = " ".join((description or "").replace("’", "'").split())
    if not text or not headings:
        return None
    pattern = r"\b(?:" + "|".join(re.escape(h) for h in headings) + r")\s*[:\-–]?\s*"
    m = re.search(pattern, text, re.I)
    if not m or not text[m.end():]:
        return None
    rest = text[m.end():]
    return rest if len(rest) <= EXCERPT else rest[:EXCERPT].rsplit(" ", 1)[0] + "..."


def send(http, topic, title, message, click=None, priority=3, tags=()) -> bool:
    body = {"topic": topic, "title": title, "message": message, "priority": priority, "tags": list(tags)}
    if click:
        body["click"] = click
    try:
        http.request("POST", NTFY, json=body, min_interval=0.5)
    except FetchError as e:
        log.warning("ntfy: failed (%s)", str(e).replace(topic, "***"))
        return False
    log.info("ntfy: sent")
    return True


def repo_url() -> str | None:
    repo = os.environ.get("GITHUB_REPOSITORY")
    return f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{repo}" if repo else None


def run_url() -> str | None:
    base, run = repo_url(), os.environ.get("GITHUB_RUN_ID")
    return f"{base}/actions/runs/{run}" if base and run else None


def job_push(job, decision, roles=None) -> dict:
    when = f"posted {job.posted_at}" if job.posted_at else f"first seen {datetime.now(timezone.utc).date()}"
    lines = [f"location: {job.location or 'unknown'}", when]
    skills = stack_found(job.description, roles) if roles else []
    if skills:
        lines.append("skills: " + ", ".join(skills))
    if req := requirements_excerpt(job.description, roles.requirement_headings if roles else None):
        lines.append("requirements: " + req)
    lines.append(f"rule: {decision.rule} ({decision.score})")
    return {"title": f"{job.title} - {job.company}", "message": "\n".join(lines),
            "click": job.url, "priority": 4, "tags": ("briefcase",)}


def group_push(company, jobs) -> dict:
    lines = [f"{j.title} - {j.location or 'location unknown'}" for j in jobs[:MAX_LINES]]
    if len(jobs) > MAX_LINES:
        lines.append(f"...and {len(jobs) - MAX_LINES} more")
    return {"title": f"{len(jobs)} new matches - {company.name}", "message": "\n".join(lines),
            "click": company.careers_url, "priority": 4, "tags": ("briefcase",)}


def health_push(alert, click=None) -> dict:
    titles = {"failing": "failing", "zero": "returned 0 jobs", "recovered": "recovered"}
    return {"title": f"Watcher: {alert['company']} {titles[alert['state']]}", "message": alert["detail"],
            "click": click, "priority": 2, "tags": ("warning", "watcher-health")}


def digest_push(counters: dict) -> dict:
    lines = [f"{k.replace('_', ' ')}: {counters.get(k, 0)}" for k in
             ("runs", "companies_checked", "jobs_seen", "matches", "near_misses", "failures")]
    return {"title": "Watcher weekly digest", "message": "\n".join(lines), "click": repo_url(),
            "priority": 3, "tags": ("bar_chart", "watcher-digest")}


def test_push() -> dict:
    return {"title": "Watcher test", "message": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "click": repo_url(), "priority": 3, "tags": ("test_tube",)}


def notify_test(http=None) -> bool:
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        log.error("NTFY_TOPIC is not set")
        return False
    return send(http or Http(), topic, **test_push())
