import logging
import os
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

from . import notify
from .config import ConfigError, fingerprint, load_companies, load_roles
from .http import Http
from .match import location_ok, match
from .models import Decision, Details, FetchError, RunSummary
from .providers import PROVIDERS
from .state import Health, Seen, Weekly, load, save

log = logging.getLogger("watcher")
GROUP_ABOVE = 5
REPORT_HEADER = "| date | company | title | location | rule | score | link |\n|---|---|---|---|---|---|---|\n"


def _cell(s) -> str:
    return str(s).replace("|", "/").replace("\n", " ")


def judge(job, module, http, roles):
    """Returns (decision or None for a silent location drop, job with any details merged in)."""
    fetch_details = getattr(module, "fetch_details", None)
    cache: dict = {}

    def details() -> Details:
        if "d" not in cache:
            try:
                cache["d"] = fetch_details(job, http) if fetch_details else Details()
            except FetchError as e:
                log.warning("%s: details failed for %s (%s)", job.company, job.url, e)
                cache["d"] = Details()
        return cache["d"]

    if job.location_known and not location_ok(job.location, roles):
        return None, job
    d = match(job.title, lambda: job.description or details().description, roles)
    if cache.get("d"):
        job = replace(job, posted_at=job.posted_at or cache["d"].posted_at,
                      description=job.description or cache["d"].description)
    if job.location_known or d.result == "reject":
        return d, job
    det = details()
    job = replace(job, title=det.title or job.title, posted_at=job.posted_at or det.posted_at,
                  description=job.description or det.description)
    if not det.location:
        return Decision("near_miss", "location-unknown", d.score, d.normalized), job
    job = replace(job, location=det.location, location_known=True)
    return (d if location_ok(det.location, roles) else None), job


def run(dry_run=False, only=None, now=None, http=None, send=notify.send, state_dir="state",
        report_path="reports/near_misses.md", companies_path="config/companies.yaml",
        roles_path="config/roles.yaml") -> RunSummary:
    now = now or datetime.now(timezone.utc)
    today = now.date().isoformat()
    roles = load_roles(roles_path)
    companies = load_companies(companies_path)
    topic = os.environ.get("NTFY_TOPIC", "")
    if not topic and not dry_run:
        raise ConfigError("NTFY_TOPIC is not set")
    if only:
        targets = [c for c in companies if c.name.casefold() == only.casefold()]
        if not targets:
            raise ConfigError(f"no company named {only!r} in {companies_path}")
    else:
        targets = [c for c in companies if c.enabled]
    http = http or Http()
    paths = {k: Path(state_dir) / f"{k}.json" for k in ("seen", "health", "weekly")}
    seen, health, weekly = Seen(load(paths["seen"])), Health(load(paths["health"])), Weekly(load(paths["weekly"]))
    summary, rows, alerts, outbox = RunSummary(), [], [], {}

    def push(p: dict) -> bool:
        if dry_run:
            log.info("would push: %s | %s", p["title"], p["message"].replace("\n", " / "))
            return True
        ok = send(http, topic, **p)
        if ok:
            summary.pushes_sent += 1
        else:
            summary.pushes_failed += 1
        return ok

    def save_seen():
        if not dry_run:
            save(paths["seen"], seen.data)

    try:
        for c in targets:
            module = PROVIDERS.get(c.provider)
            weekly.add(companies_checked=1)
            try:
                if module is None:
                    raise FetchError(f"no adapter for provider {c.provider!r}")
                jobs = module.fetch(c, http, roles)
            except Exception as e:  # one company failing never stops the others
                msg = str(e) if isinstance(e, FetchError) else f"{type(e).__name__}: {e}"
                if not isinstance(e, FetchError):
                    log.exception("%s: unexpected error", c.name)
                log.warning("%s: fetch failed: %s", c.name, msg)
                summary.companies_failed += 1
                weekly.add(failures=1)
                if alert := health.failure(c.name, msg, today):
                    alerts.append(alert)
                continue
            summary.companies_ok += 1
            log.info("%s: %d jobs", c.name, len(jobs))
            if alert := health.success(c.name, len(jobs), today):
                alerts.append(alert)
            seen.close_missing(c.name, {j.id for j in jobs}, now)
            fp = fingerprint(c, roles)
            if seen.needs_baseline(c.name, fp):
                log.info("%s %s (%d jobs, no pushes)", "would baseline" if dry_run else "baseline", c.name, len(jobs))
                seen.baseline(c.name, fp, jobs, now)
                continue
            for job in jobs:
                if not seen.is_new(c.name, job.id):
                    continue
                summary.new_jobs += 1
                weekly.add(jobs_seen=1)
                decision, job = judge(job, module, http, roles)
                if decision is None:
                    seen.mark(c.name, job, "dropped", "location", now)
                elif decision.result == "accept":
                    outbox.setdefault(c.name, (c, module, []))[2].append((job, decision))
                    summary.accepted += 1
                    weekly.add(matches=1)
                else:
                    seen.mark(c.name, job, decision.result, decision.rule, now)
                    if decision.result == "near_miss":
                        rows.append(f"| {today} | {_cell(c.name)} | {_cell(job.title)} | {_cell(job.location)} "
                                    f"| {decision.rule} | {decision.score} | [link]({job.url}) |\n")
                        summary.near_misses += 1
                        weekly.add(near_misses=1)

        # Send, then mark seen: a failed push stays unseen and is retried next run.
        for c, module, items in outbox.values():
            if len(items) > GROUP_ABOVE:
                if push(notify.group_push(c, [j for j, _ in items])):
                    for job, d in items:
                        seen.mark(c.name, job, "accept", d.rule, now)
                    save_seen()
                continue
            for job, d in items:
                if (job.posted_at is None or job.description is None) and hasattr(module, "fetch_details"):
                    try:
                        det = module.fetch_details(job, http)
                        job = replace(job, posted_at=job.posted_at or det.posted_at,
                                      description=job.description or det.description)
                    except FetchError:
                        pass  # the push says "first seen" and has no requirements line
                if push(notify.job_push(job, d, roles)):
                    seen.mark(c.name, job, "accept", d.rule, now)
                    save_seen()

        for alert in alerts:
            if push(notify.health_push(alert, notify.run_url())):
                health.confirm(alert)
        if weekly.due(now) and push(notify.digest_push(weekly.data)):
            weekly.reset(now)
    finally:
        if not dry_run:
            weekly.add(runs=1)
            report = Path(report_path)
            report.parent.mkdir(parents=True, exist_ok=True)
            if not report.exists():
                report.write_text("# Near-misses\n\n" + REPORT_HEADER, encoding="utf-8")
            with report.open("a", encoding="utf-8") as f:
                f.writelines(rows)
            save(paths["seen"], seen.data)
            save(paths["health"], health.data)
            save(paths["weekly"], weekly.data)
    log.info("%s", summary)
    return summary
