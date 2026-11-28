# Stage 5: Initial Zoom Out Report

*   **Target:** `docs/designs/career-page-watcher.md` (full file)
*   **Goldfish context:** `concepts_brief.md`, `design_draft.md`
*   **Reviewers:** egm-zoom-out, egm-inventive-catalyst

## Part 1: egm-zoom-out

**Verdict: approve with changes.** No blockers. 5 major and 5 nit findings.

Context sufficiency: PASS. The root problem ("no silent misses") is clear, and health tracking,
no partial lists and no automatic fall-through all address it directly.

### Major

**ZO-M1. The adapter and matcher interfaces contradict each other across sections.**
Sections 3, 4, 6, the section 1 diagram and files 5, 8 and 9 give three different adapter
contracts and two matcher signatures:
*   Sec 4: `fetch(company, http)` + `fetch_description` + `fetch_posted_at`.
*   File 9: `fetch(company, http, roles)` + `fetch_details -> Details`.
*   Sec 6: `match(title, location, get_description)` with location as step 0.
*   File 8: `match(title, get_description, roles)` with location in the runner.

`Decision` also has `detail` in one place and `normalized` in the other.
**Fix:** keep `fetch(company, http, roles)` + optional `fetch_details(job, http) -> Details`, and
`match(title, get_description, roles)` with location in the runner. Update sections 1, 3, 4 and 6.

**ZO-M2. Workday "N Locations" can silently drop India jobs.** (file 11, Q10, Sec 6 step 0)
The plan takes only the place segment of `externalPath`. A "Singapore; Bengaluru" job whose path
starts with Singapore is dropped without a near-miss or a health signal.
**Fix:** for any job whose location is unknown or incomplete, call `fetch_details` before the
location check. The same rule replaces the sitemap special case. Failing that, send such jobs to
near-misses instead of dropping them.

**ZO-M3. Workday truncation is a silent partial list.** (Sec 4 notes, file 11, health schema)
`total >= 2000` counts as success, with `truncated` only in health and the log. That contradicts
"a partial list is never returned" and G2.
**Fix:** add a third alert state, `alerted: "truncated"`, with one low-priority push.

**ZO-M4. Every run rewrites state: about 96 bot commits a day with large diffs.** (Sec 7, Sec 11,
file 25) `last_attempt` and per-job `last_seen` change on every run, so `seen.json` is rewritten
each time. The churn exists only for 60-day pruning and the activity keep-alive.
**Fix:** either (a) store those times at day granularity, or (b) drop `last_seen` and pruning
entirely. Do not make the keep-alive depend on per-run churn (Q17).

**ZO-M5. Five adapters built for providers no company uses.** (Sec 4, files 14-23)
The brief says "Also *design for* SmartRecruiters, Darwinbox, Keka, Oracle Recruiting Cloud,
SuccessFactors". The plan *builds* them, tested only against hand-made fixtures.
**Fix:** ask the author whether "design for" means "build now". If not, keep the table rows and
`check-company` patterns, and build each module when a real company needs it. If yes, record it as
an author decision.

### Nit

*   **ZO-N1. Code-level detail in the implementation plan.** Helper names, regex literals, the full
    Phenom body and state helper method lists (files 7, 8, 13, 25). Keep contracts, leave literals
    to the code.
*   **ZO-N2. False precision on unverified endpoints.** The Sec 4 table is very specific although
    none of it was tested. Mark the rows "unverified (career-ops)".
*   **ZO-N3. Adapter-specific branch in the runner** ("sitemap -> fetch_details first"). Replace it
    with the generic rule in ZO-M2.
*   **ZO-N4. Per-host spacing is more general than needed** while companies run one at a time.
    Minor, and the politeness rule requires spacing anyway.
*   **ZO-N5. File 42 lists the doc itself as a file to create.** Drop it. Decide whether
    `design_draft.md` and `concepts_brief.md` are deleted or moved under `docs/`.

### Checked, not flagged

*   Health alert dedupe and the "recovered" push.
*   The fingerprint re-baseline.
*   The digest inside the run.
*   No automatic fall-through.
*   Workday search terms.
*   Send-then-commit.
*   The CI workflow that checks config edits.

### Not checked

*   Third-party endpoint claims.
*   A diff of `design_draft.md` against the target.

## Part 2: egm-inventive-catalyst

Context sufficiency: PASS. Areas found free of false compromise:
*   Alt E (no automatic fallback).
*   Alt G (no facets).
*   Alt D (no career-ops dependency).
*   Send-then-commit, a real choice because ntfy and git share no transaction.

The reviewer did not flag the five fixture-only adapters, because the brief's "do not drop as
YAGNI" list covers them. This disagrees with ZO-M5.

### Major

**IC-M1. State is saved only at the end of the run, so a bug can cause a duplicate push on
every run.**
*   State files are written at runner step 8, after the outbox, alerts and digest.
*   An exception after sending loses every `seen.mark` from that run. Examples: a bug in
    `digest_push`, or a failure writing `near_misses.md`.
*   If the bug is deterministic, the same jobs are re-pushed every run: a poison loop, not "one
    duplicate".

**Fix:**
*   Save `seen.json` atomically right after each successful push. This is a local write, not a
    commit, and the `if: always()` commit then records it.
*   Wrap alerts, digest and report in their own try/except.
*   Add a "crash after send" test.

**IC-M2. Tuning `roles.yaml` never rescues the job that prompted the edit.**
*   Judged jobs are never re-judged, so in CUJ 4 the live near-miss is never pushed after the fix.

**Fix:**
*   Store a `roles.yaml` fingerprint.
*   When it changes, re-match still-live jobs marked near_miss, reject or dropped, and send
    newly accepted ones through the normal outbox, which groups more than 5.
*   Location must then be stored in `seen.json`.

**IC-M3. Multi-location Workday jobs are dropped silently and permanently.**
*   This is the same issue as ZO-M2.

**Fix:**
*   Treat a multi-location job that fails the location check as "location unknown".
*   Match the title first, and call `fetch_details` for the real location list only on accept or
    near-miss.

**IC-M4. A bad config fails the run "loudly", but only in the Actions log; the phone never hears
of it.**

**Fix:**
*   An invalid company entry is skipped with a low-priority health alert, and the other
    companies run.
*   A `roles.yaml` or YAML parse error still fails the run, but sends one low-priority alert
    first.

**IC-M5. Nothing detects the watcher itself not running.**
*   Causes: the schedule is disabled (Q17), an Actions outage or long delays (Q2), a broken setup
    step.
*   The weekly digest is the only check, which means up to 7 days of silence.

**Fix options:**
*   (a) An external dead-man's-switch ping service. This breaks the ntfy-only non-goal.
*   (b) ntfy scheduled messages that each run cancels and re-schedules. Unverified.
*   At minimum, record it as an open question and state the detection delay.

**IC-M6. Workday rule-5 coverage is framed as "full crawl every run, or never".**

**Fix:**
*   Add a once-a-day full-board pass per Workday tenant, gated on `last_full_crawl`.
*   Optionally use an incremental crawl if CXS can sort by posted date. Unverified.

### Nit

*   **IC-N7. Per-run volatile fields force about 96 commits a day.** Keep `last_attempt` and `runs`
    out of committed files, and add at most one heartbeat commit a day. Same issue as ZO-M4.
*   **IC-N8. One failed page holds back jobs from pages that succeeded.** The adapter returns
    `(jobs, complete)`. On an incomplete fetch, push the new jobs found, but skip touch, prune,
    the zero check and baseline completion.
*   **IC-N9. Workday truncation is never alerted.** Same issue as ZO-M3. Add `alerted: "truncated"`.
*   **IC-N10. A fingerprint re-baseline silences real new jobs.** During a re-baseline, still match
    jobs whose provider `posted_at` is newer than the last success. This does not help Workday.
*   **IC-N11. Breakage is caught only at exactly 0 jobs.** Also alert when the count drops below
    about 20% of the 7-day median.
*   **IC-N12. Reconcile duplicates from ntfy's message cache.** Tag pushes with the job id and poll
    `/json?poll=1&since=` at the start of each run. Cache retention is unverified.
*   **IC-N13 (altitude). The Playwright grep in the workflow ignores `enabled`.** A
    `python -m watcher needs-playwright` command would reuse the config loader.

### Not checked (reviewer)

*   ntfy scheduled-message cancellation.
*   ntfy cache polling.
*   Workday CXS sort options.
*   Whether bot commits count as activity.

## Overlaps between the two reviewers

*   ZO-M2 = IC-M3: multi-location drop.
*   ZO-M3 = IC-N9: truncation not alerted.
*   ZO-M4 = IC-N7: per-run commit churn.
*   **Disagreement:** ZO-M5 wants the five unused adapters deferred. IC says the brief requires
    them. That is the author's call.
