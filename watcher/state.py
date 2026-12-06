import json
import os
from datetime import datetime, timedelta
from pathlib import Path


def load(path) -> dict:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save(path, data) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    os.replace(tmp, p)  # a killed run never leaves a half-written file


class Seen:
    """seen.json: {company: {fingerprint, baseline_done, jobs: {job_id: record}}}.
    ponytail: no pruning (author decision D5); the file grows by every job ever judged.
    Upgrade: drop entries not returned for 60 days once the file gets slow to diff."""

    def __init__(self, data: dict):
        self.data = data

    def needs_baseline(self, company: str, fp: str) -> bool:
        e = self.data.get(company)
        return not e or not e.get("baseline_done") or e.get("fingerprint") != fp

    def baseline(self, company: str, fp: str, jobs, now: datetime) -> None:
        e = self.data.setdefault(company, {"jobs": {}})
        for job in jobs:
            e["jobs"].setdefault(job.id, _record(job, "baseline", None, now))
        e.update(fingerprint=fp, baseline_done=True)

    def is_new(self, company: str, job_id: str) -> bool:
        return job_id not in self.data.get(company, {}).get("jobs", {})

    def mark(self, company: str, job, decision: str, rule, now: datetime) -> None:
        self.data.setdefault(company, {"jobs": {}})["jobs"][job.id] = _record(job, decision, rule, now)

    def close_missing(self, company: str, current_ids, now: datetime) -> None:
        """Stamp "closed" on jobs the site no longer lists (for reports/trends.md); clear it if one returns.
        Only closing jobs change, so the committed file stays small."""
        for job_id, rec in self.data.get(company, {}).get("jobs", {}).items():
            if job_id in current_ids:
                rec.pop("closed", None)
            elif "closed" not in rec:
                rec["closed"] = now.date().isoformat()


def _record(job, decision, rule, now) -> dict:
    return {"first_seen": now.isoformat(timespec="minutes"), "title": job.title, "url": job.url,
            "location": job.location, "decision": decision, "rule": rule}


class Health:
    """health.json per company. Alert states: failing (3rd failure in a row), zero (a successful
    fetch with 0 jobs), recovered (back to normal). alerted is set only after the push succeeds."""

    def __init__(self, data: dict):
        self.data = data

    def _entry(self, company: str) -> dict:
        return self.data.setdefault(company, {"consecutive_failures": 0, "alerted": None})

    def failure(self, company: str, error: str, today: str):
        e = self._entry(company)
        e.update(consecutive_failures=e["consecutive_failures"] + 1, last_error=error, last_attempt=today)
        if e["consecutive_failures"] >= 3 and e["alerted"] != "failing":
            return {"company": company, "state": "failing", "detail": error}
        return None

    def success(self, company: str, count: int, today: str):
        e = self._entry(company)
        e.update(consecutive_failures=0, last_error=None, last_success=today, last_attempt=today,
                 last_job_count=count)
        if count == 0 and e["alerted"] != "zero":
            return {"company": company, "state": "zero", "detail": "returned 0 jobs"}
        if count > 0 and e["alerted"]:
            return {"company": company, "state": "recovered", "detail": f"{count} jobs"}
        return None

    def confirm(self, alert: dict) -> None:
        self._entry(alert["company"])["alerted"] = None if alert["state"] == "recovered" else alert["state"]


class Weekly:
    KEYS = ("runs", "companies_checked", "jobs_seen", "matches", "near_misses", "failures")

    def __init__(self, data: dict):
        self.data = data

    def add(self, **counts) -> None:
        for k, v in counts.items():
            self.data[k] = self.data.get(k, 0) + v

    def due(self, now: datetime) -> bool:
        last = self.data.get("last_digest_at")
        if not last:
            self.data["last_digest_at"] = now.isoformat(timespec="minutes")
            return False
        return now - datetime.fromisoformat(last) >= timedelta(days=7)

    def reset(self, now: datetime) -> None:
        self.data.update({k: 0 for k in self.KEYS}, last_digest_at=now.isoformat(timespec="minutes"))
