# Consolidated Review Report: Career-Page Job Watcher

*   **Target:** `docs/designs/career-page-watcher.md` (1,182 lines; FeatureRange 1-731,
    DetailedRange 732-1182)
*   **Mode:** consolidated, all rubrics, run without stopping between stages
*   **Goldfish context:** `concepts_brief.md`, `design_draft.md`
*   **Stage reports:**
    *   `zoom_out_report.md` (stage 5)
    *   `comprehension_report.md` (stage 6)
    *   `critic_report.md` (stage 7)
    *   `intermediate_zoom_out_report.md` (stage 8)
    *   `implementation_readiness_report.md` (stage 9)
*   **Date:** 2026-11-28

## Verdict

**Not ready to implement.** The core architecture holds up: no reviewer challenged the overall
shape (adapters, then matcher, then ntfy, with state committed to the repo).

There are four blockers. Each one, if built as written, breaks the main promise: no silent
misses and no floods.
1.  The fuzzy rule accepts almost any title that contains "engineer". This was verified by running
    rapidfuzz.
2.  The first state commit can fail forever, so no job is ever pushed.
3.  The starting config fails its own validation.
4.  Workday jobs posted to several locations are dropped silently.

There are also roughly 25 majors. Most of them are contradictions inside the doc (three versions
of the adapter interface, the push target, rule numbering), plus a few more silent-miss paths.

Stage 8's advice applies to the whole fix list. Fix these in the cheapest form, and replace text
rather than adding to it. Several proposed fixes were deliberately dropped (section 4).

## 1. Author decisions needed before fixing

These have more than one defensible answer, so the author has to choose.

| # | Decision | Options | Raised by |
|---|---|---|---|
| D1 | Build the 5 adapters no starting company uses (SmartRecruiters, Darwinbox, Keka, Oracle, SuccessFactors)? | (a) Defer them: keep the section 4 table rows and the `check-company` patterns. (b) Build them now, tested only against fixtures. | ZO-M5, IZ-19 (defer). IC says the brief requires them. Stage 8 points out that the brief's "do not drop as YAGNI" covers only Hard requirements 1-7, and these five are listed under Fetching. |
| D2 | How to detect the watcher itself not running | (a) Accepted risk: rely on GitHub's failure emails and the weekly digest, and state the detection delay. (b) An external heartbeat service, which breaks the ntfy-only non-goal. | IC-M5, DE-M2, IZ-11 |
| D3 | Remove `workday_search_terms` from the re-baseline fingerprint | (a) Remove them: newly visible live matches are pushed, grouped if there are more than 5. (b) Keep them: re-baseline silently, which is the current Q9 behaviour. | IZ-2, DE-M6, Q9 |
| D4 | How to run `check-company`, `notify-test` and `test-match` | (a) A `command` choice input plus an `arg` input on `workflow_dispatch`. (b) Accept running them locally as an exception to "nothing on my laptop". | Comp #7, IZ-3, CB-M13 |
| D5 | Drop `last_seen` and the 60-day pruning | (a) Drop both. `seen.json` grows by a few thousand rows a year, and per-run commit churn ends. (b) Keep them, with day-granular dates. | ZO-M4, IC-N7, DE-N5, IZ-9 |
| D6 | Q1: public or private repo (still open) | It decides the cron interval, cost and privacy. CB-N8 adds that the 60-day schedule disable applies only to public repos, so Q17 only matters if public. | Q1, CB-N8 |

## 2. Consolidated action items

### 🔴 Blockers

**C1. Fuzzy matching accepts any title whose words are a subset of a synonym.**
*   **Verified:** `token_set_ratio` gives 100.0 for "cloud engineer", "engineer", "developer" and
    "engineer platform" against the synonyms.
*   **Fix:**
    *   After removing level tokens and `allow_extra_words`, require the title's word set to
        equal the synonym's word set.
    *   Add trace and test rows for "Cloud Engineer", "Lead Engineer", "Developer",
        "Platform Engineer", "Data Architect" and "Analytics Manager".
    *   Trace generic+stack again, since it now becomes reachable.
    *   Fix file 33's "Software Engineer rejected with 2 keywords". It scores 76.2, so it is a
        near-miss.
*   **Sources:** DE-B1, IR-B1, IR-M2, CB-M6.

**C2. The state commit fails when `reports/` does not exist.**
*   Baseline runs write no near-misses, so `git add state reports` fails, state is never
    committed, and every run baselines again.
*   **Fix:** the runner always creates `reports/near_misses.md` with its header, and a test
    covers "first run writes reports/".
*   **Sources:** CB-B1.

**C3. The starting `companies.yaml` fails validation.** Mastercard has no `careers_url`.
*   **Fix:** either give it a placeholder that validates, or skip the provider and URL checks for
    `enabled: false` entries.
*   Add a test.
*   **Sources:** IR-B2.

**C4. Multi-location and unknown-location jobs are dropped silently and marked seen for good.**
*   **Fix:** add the rule "an uncertain decision goes to near-miss, never a silent drop" next to
    G2.
*   Treat "N Locations", empty or unknown location text as *unknown*.
*   Match the title first, then call `fetch_details` only on accept or near-miss.
*   If that call fails, the job goes to near-miss.
*   This also replaces the sitemap special case in the runner.
*   **Sources:** DE-B2, ZO-M2, IC-M3, IR-M5, IZ-1, IZ-5, ZO-N3.

### 🟡 Major

**Interfaces and the doc contradicting itself**

*   **C5. One adapter and matcher contract everywhere.**
    *   Adapters: `fetch(company, http, roles) -> FetchResult(jobs)` and
        `fetch_details(job, http) -> Details`.
    *   Matcher: `match(title, get_description, roles) -> Decision`, with the location check in
        the runner.
    *   Define `Details`, `FetchResult` and `RunSummary` in `models.py`, and how a "dropped" job
        is stored.
    *   Update sections 1, 3, 4 and 6.
    *   **Sources:** ZO-M1, Comp #3, ST-N6, SY-N9, IR-M1, IR-N2, CB-M1, CB-M4.
*   **C6. The push target and push body.**
    *   The Overview and section 3 should say "public job page", to match the author decision.
    *   Use one body format: `rule: <name> (<score>)` everywhere.
    *   **Sources:** Comp #2, Comp #13, ST-M4, SY-M1, SY-M8, DE-M9.
*   **C7. Rule names and the "both" decision.**
    *   Refer to rules by name everywhere (`exclude`, `exclude-override`, `synonym`, `fuzzy`,
        `generic+stack`), and fix the `roles.yaml` comments.
    *   Say what the brief's original order was, why it failed, and what the two fixes are.
    *   **Sources:** Comp #1, Comp #10, ST-M3, SY-M5, SY-M6.
*   **C8. A score and rule table for every outcome.** Cover rounding, the synonym tie-break, and
    the rule name for step-6 near-misses and plain rejects.
    *   **Sources:** IR-M3.
*   **C9. Feature-spec gaps.**
    *   Add a short table of the 5 starting companies, their provider and whether each is
        verified.
    *   Add an "Expected (brief)" column to the trace table.
    *   Fix the stale Q7.
    *   Fix the "Inputs fixed before coding" overclaim, and say how Q11 and Q12 are handled.
    *   **Sources:** Comp #4, Comp #5, Comp #8, Comp #9, SY9-M1, IR-N14.

**Silent-miss and reliability paths**

*   **C10. Save `seen.json` after each successful push** (an atomic local write, not a commit).
    *   Save state and the report in a `try/finally`.
    *   Give the watcher step a `timeout-minutes` below the job's.
    *   Add a "crash after send" test.
    *   **Sources:** IC-M1, DE-M3, CB-M11, IZ-8.
*   **C11. Truncation and page caps become a `FetchError`**
    (`"truncated at 2000; narrow workday_search_terms"`). This reuses the 3-failure alert, needs
    no new alert state, and keeps "never partial" true.
    *   **Sources:** ZO-M3, IC-N9, DE-M5, IZ-6, IR-N5.
*   **C12. A baseline that finds 0 jobs raises the "zero" alert.** This catches a valid but wrong
    config, which is likely for Chevron and Mastercard.
    *   **Sources:** DE-M4, IZ-7.
*   **C13. An exclude hit that is also a full synonym hit goes to near-miss**, never a silent
    reject. Add a test row.
    *   **Sources:** DE-M7, IZ-10.
*   **C14. Alert and digest delivery.**
    *   Set `alerted`, and reset the weekly counters, only after ntfy returns 2xx.
    *   Define what increments each weekly counter, add `companies_checked`, and give the digest
        format.
    *   Add tests for "recovered" and for a missing `last_digest_at`.
    *   **Sources:** DE-N2, IR-M6, IR-M7, CB-M12.
*   **C15. Fingerprint and search terms.** Apply D3, and document how `workday_search_terms` and
    the synonyms depend on each other in G5 and CUJ 4.
    *   **Sources:** DE-M6, IZ-2, IC-N10.
*   **C16. Commit churn.** Apply D5, and store `last_attempt` as a date. This also removes DE-N1.
    *   **Sources:** ZO-M4, IC-N7, DE-N5, DE-N1, IZ-9.
*   **C17. A Risks & Mitigations section.** One short table that points to Q numbers and holds the
    accepted outcomes:
    *   watcher death (D2);
    *   shrinking but non-zero lists;
    *   the Workday rule-5 gap;
    *   duplicates;
    *   the honest User-Agent being blocked by Workday (Q14);
    *   the privacy of a public repo.
    *   **Sources:** ST-M1, DE-M1, IZ-11, IZ-12, IC-N11.
*   **C18. Calibrate the goals.**
    *   G1: measure from the job appearing on the endpoint (one interval plus run time, a target
        per Q2), and use cron minutes off the hour (`7,22,37,52`).
    *   G3: add the re-baseline exception, and change "never lost" to "accepted by ntfy".
    *   Overview: replace "never silent" with the two actual alert triggers.
    *   **Sources:** Comp #6, SY-M2, SY-M3, SY-M4, DE-M8, DE-N3.

**Implementation plan**

*   **C19. Make each build step testable on its own.**
    *   Step 1 includes the config files and conftest.
    *   The registry lists only the modules built so far.
    *   Step 2 uses hand-built fixtures, which step 3 replaces.
    *   **Sources:** IR-M8, CB-M8.
*   **C20. Test infrastructure.**
    *   `Http(transport, sleep, clock, dump_dir)`; `--dump` through httpx `event_hooks`.
    *   `mock_http` takes ordered responses per route, so paging POSTs can be told apart.
    *   Workday fixtures hold exactly 20 jobs per page.
    *   Fixture paths given in full.
    *   Remove "Jibe detail".
    *   **Sources:** CB-M9, CB-M10, IR-N4, IR-N9, SY9-M3, SY9-M4.
*   **C21. Workday adapter.**
    *   id = `workday:` + the req token, with the path kept in `native`.
    *   Read `total` from the first page only.
    *   Fix the state example.
    *   (The req-token shape and the page-2 `total` behaviour are unverified.)
    *   **Sources:** CB-M2, CB-M3, IR-N3.
*   **C22. Normalize config phrases with the abbreviation map** (synonyms, exclude, generic,
    allow-list, stack keywords).
    *   **Sources:** CB-M7, IR-N12.
*   **C23. Fallbacks for unconfirmed fields** (the Workday description field matters most), and
    what `check-company` does for the sitemap and Playwright fallbacks and for Phenom selector
    discovery.
    *   **Sources:** IR-M9, IR-M10.
*   **C24. Re-baseline semantics.** Merge with existing entries, store `decision: "baseline"`, and
    set the fingerprint.
    *   **Sources:** IR-M11.
*   **C25. Workflow safety and dispatch.**
    *   Apply D4.
    *   Pass dispatch inputs through `env:` and an argument array, never as `${{ }}` inside
        `run:`.
    *   Skip the commit for non-`run` commands.
    *   Set the bot email.
    *   **Sources:** Comp #7, IZ-3, CB-M13, CB-M14, CB-N6.
*   **C26. HTTP retry and robots.txt semantics.**
    *   4 attempts in total, fixing the test's off-by-one.
    *   Retry only on timeout, ConnectError, RemoteProtocolError, 429 and 5xx.
    *   If Retry-After is over 60 s or can't be parsed, use the backoff.
    *   For robots.txt, use `.parse()` on the fetched text and follow RFC 9309 (4xx allow, 5xx
        disallow).
    *   **Sources:** IR-M4, CB-N1, CB-N2.
*   **C27. File 42 becomes "Modify"** (it records the step 3 results). Decide where
    `design_draft.md` and `concepts_brief.md` live.
    *   **Sources:** ZO-N5, SY9-M5, IR-N11, CB-M15.
*   **C28. E2E pass criteria.** "The first 5 titles appear on the public careers page".
    "Every push arrives within 2x the interval of `first_seen`". "Healthy" means
    `consecutive_failures == 0`.
    *   **Sources:** SY9-M6, SY9-N16.
*   **C29. Oracle paging uses `items[0].TotalJobsCount`, not `hasMore`** (unverified). This
    applies only if D1 means "build".
    *   **Sources:** CB-M5.

### 🟢 Nit

*   **C30. Structure.**
    *   Promote Additional Resources and Future Improvements to H2.
    *   Align section names with the standard.
    *   Use real Markdown links.
    *   Use one career-ops name, with "formerly" on first use.
    *   Remove extra horizontal rules.
    *   Re-wrap long lines.
    *   **Sources:** ST-M2 (raised as major, structural only), ST-N5, ST-N7, ST-N8, ST-N11,
        ST-N12, SY-N6.
*   **C31. Wording: subjective, informal or unsupported phrases.**
    *   **Sources:** SY-N1 to N5, SY-N7, SY-N8, SY-N10 to N16, the SY minor-wording items, SY9-N7
        to N15, ST-N9, ST-N10.
*   **C32. Altitude.** Cut code-level literals (the Phenom body, state helper method lists,
    regexes) and mark endpoint rows "unverified (career-ops)".
    *   **Sources:** ZO-N1, ZO-N2, IZ-20.
*   **C33. Small technical details.**
    *   Dataclass defaults and `replace`; Workday `native` contents.
    *   Exact version pins and `yaml.safe_load`.
    *   The Playwright grep pattern.
    *   `fetch-depth`.
    *   User-Agent and repo URL from `GITHUB_REPOSITORY`.
    *   Sitemap namespace, `.xml.gz`, and `html.parser` for ld+json.
    *   The Phenom jobs path, and Greenhouse embed and EU URLs.
    *   `pytest.ini` with `pythonpath = .`.
    *   Redundant config entries.
    *   `run --company` on a disabled entry.
    *   Logging and the logger name.
    *   No detail calls for grouped pushes.
    *   The `sde` regex and the `RunSummary` fields.
    *   **Sources:** IR-N1, IR-N6, IR-N7, IR-N8, IR-N10, IR-N13, CB-N3 to N14, DE-N7, ZO-N4.

## 3. Verification done during this review

| Check | Result |
|---|---|
| `token_set_ratio` on subset titles (rapidfuzz, installed in a scratch folder) | 100.0 for cloud engineer, engineer, developer and engineer platform. Confirms C1. |
| "software engineer" vs "data engineer" | 76.2. Confirms that file 33's expectation is wrong. |
| "big data developer" vs "big data engineer" | 74.3. Confirms the drafting decision to add it as a synonym. |
| CB-M6 hand scores ("developer" 81.8, "engineer platform" 87.2) | Wrong: both are actually 100.0, which makes C1 worse. |
| `git add` with a pathspec that matches nothing | Fails and stages nothing. Confirms C2. |

Not verified by anyone: every live endpoint (Q3-Q7, Q14-Q16), Workday page-2 `total`, the Oracle
`TotalJobsCount`, the Phenom jobs path, ntfy cache and scheduled-message behaviour, and whether
bot commits count as repo activity (Q17).

## 4. Proposed fixes deliberately dropped (Stage 8 triage)

| Finding | Why it was dropped |
|---|---|
| IC-M2: re-judge jobs when `roles.yaml` changes | Breaks "judged once", needs extra state, and the near-miss row already links the job. Moved to Future Improvements. |
| IC-N8: push results from partial fetches | Contradicts "never partial", which is what makes the zero check meaningful. |
| IC-M4: skip invalid entries and keep running | Conflicts with the deliberate fail-loud config rule. `test.yml` and GitHub's failure emails already cover it. |
| IC-M6: daily full Workday crawl | YAGNI. Alternative F already says when to revisit. |
| IC-N10: use `posted_at` during re-baseline | Mostly made unnecessary by D3. |
| IC-N11: alert on a drop below 20% of the median | Needs count history. Recorded as an accepted risk in C17. |
| IC-N12: reconcile duplicates from the ntfy cache | Duplicates are an accepted cost (author decision). |
| IC-N13: `needs-playwright` command | No company uses Playwright. The grep fix (C33) is enough. |
| DE-N4: action buttons on grouped pushes | ntfy allows 3 buttons, and the 20-line cap already exists. |
| DE-N6: separate `state` branch | Checkout and rebase machinery for history no one reads. D5 removes most of the churn. |
| DE-M6: load-time search-term warning | Q15 matching is unknown, so the warning could not be accurate. Document the coupling instead (C15). |
| DE-M3: per-company wall-clock budget | The step-level timeout (C10) covers it. |

## 5. Traceability matrix

| Raw finding | Action |
|---|---|
| ZO-M1 | C5 |
| ZO-M2 | C4 |
| ZO-M3 | C11 |
| ZO-M4 | C16, D5 |
| ZO-M5 | D1 |
| ZO-N1, ZO-N2 | C32 |
| ZO-N3 | C4 |
| ZO-N4 | C33 |
| ZO-N5 | C27 |
| IC-M1 | C10 |
| IC-M2 | dropped |
| IC-M3 | C4 |
| IC-M4 | dropped |
| IC-M5 | D2, C17 |
| IC-M6 | dropped |
| IC-N7 | C16 |
| IC-N8 | dropped |
| IC-N9 | C11 |
| IC-N10 | dropped, C15 |
| IC-N11 | C17 |
| IC-N12, IC-N13 | dropped |
| Comp #1 | C7 |
| Comp #2 | C6 |
| Comp #3 | C5 |
| Comp #4, #5 | C9 |
| Comp #6 | C18 |
| Comp #7 | D4, C25 |
| Comp #8, #9 | C9 |
| Comp #10 | C7 |
| Comp #11, #12, #14, #15, #16 | C31 |
| Comp #13 | C6 |
| ST-M1 | C17 |
| ST-M2 | C30 |
| ST-M3 | C7 |
| ST-M4 | C6 |
| ST-N5, ST-N7, ST-N8, ST-N11, ST-N12 | C30 |
| ST-N6 | C5 |
| ST-N9, ST-N10 | C31 |
| SY-M1 | C6 |
| SY-M2, SY-M3, SY-M4 | C18 |
| SY-M5, SY-M6 | C7 |
| SY-M7 | C9 |
| SY-M8 | C6 |
| SY-N1 to N16 (except N6, N9) | C31 |
| SY-N6 | C30 |
| SY-N9 | C5 |
| DE-B1 | C1 |
| DE-B2 | C4 |
| DE-M1 | C17 |
| DE-M2 | D2, C17 |
| DE-M3 | C10 |
| DE-M4 | C12 |
| DE-M5 | C11 |
| DE-M6 | C15, D3 |
| DE-M7 | C13 |
| DE-M8 | C18 |
| DE-M9 | C6 |
| DE-N1 | C16 |
| DE-N2 | C14 |
| DE-N3 | C18 |
| DE-N4, DE-N6 | dropped |
| DE-N5 | C16 |
| DE-N7 | C33 |
| IZ-1 | C4, C13 |
| IZ-2 | D3, C15 |
| IZ-3 | D4, C25 |
| IZ-4 | C1 |
| IZ-5 | C4 |
| IZ-6 | C11 |
| IZ-7 | C12 |
| IZ-8 | C10 |
| IZ-9 | C16, D5 |
| IZ-10 | C13 |
| IZ-11 | D2 |
| IZ-12 | C17 |
| IZ-13 | C14, C18 |
| IZ-14 to IZ-18 | section 4 |
| IZ-19 | D1 |
| IZ-20 | C32 |
| SY9-M1 | C9 |
| SY9-M2 | C25 |
| SY9-M3, SY9-M4 | C20 |
| SY9-M5 | C27 |
| SY9-M6 | C28 |
| SY9-N7 to N15 | C31 |
| SY9-N16 | C28 |
| IR-B1 | C1 |
| IR-B2 | C3 |
| IR-M1 | C5 |
| IR-M2 | C1 |
| IR-M3 | C8 |
| IR-M4 | C26 |
| IR-M5 | C4 |
| IR-M6, IR-M7 | C14 |
| IR-M8 | C19 |
| IR-M9, IR-M10 | C23 |
| IR-M11 | C24 |
| IR-N1, IR-N6, IR-N7, IR-N8, IR-N10, IR-N13 | C33 |
| IR-N2 | C5 |
| IR-N3 | C21 |
| IR-N4, IR-N9 | C20 |
| IR-N5 | C11 |
| IR-N11 | C27 |
| IR-N12 | C22 |
| IR-N14 | C9 |
| CB-B1 | C2 |
| CB-M1, CB-M4 | C5 |
| CB-M2, CB-M3 | C21 |
| CB-M5 | C29 |
| CB-M6 | C1 |
| CB-M7 | C22 |
| CB-M8 | C19 |
| CB-M9, CB-M10 | C20 |
| CB-M11 | C10 |
| CB-M12 | C14 |
| CB-M13, CB-M14 | C25 |
| CB-M15 | C27 |
| CB-N1, CB-N2 | C26 |
| CB-N3 to N5, CB-N7, CB-N9 to N14 | C33 |
| CB-N6 | C25 |
| CB-N8 | D6 |
