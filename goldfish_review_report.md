# Goldfish Annotated Review Report
**Status: resolved** (2026-11-28). Applied every PROPOSE FIX item (issues 1-31, the fix parts of 30, 32 and 33). The CONTEST parts of 30 and 32 and the DECLINE parts of 33 were not applied. D1-D6 are still open and need your answers; where a fix depends on one, the doc now names the decision and says what changes for each option. Issue 29 (the Oracle paging fix) was applied to the section 4 table and file 14-23 text even though D1 is undecided, because those rows are the design whichever way D1 goes. Corrected totals: 30 PROPOSE FIX in full plus 3 partial (30, 32, 33), 6 ESCALATE, 2 CONTEST (parts of 30 and 32), 1 DECLINE (part of 33).

**Target:** `docs/designs/career-page-watcher.md` (full file, lines 1-1182)
**Findings source:** `consolidated_review_report.md` (C1-C33 and D1-D6), with the 5 stage reports
behind it.

Totals:
*   PROPOSE FIX: 28
*   ESCALATE: 6 (D1-D6)
*   CONTEST: 2 (part of C30, and part of C32)
*   DECLINE: 1 (C33 sub-items)

Several fixes depend on one of the D decisions. Each one names the decision it waits on and
describes the edit for each option.

## Escalated: author decisions (no edits until you decide)

### [Issue D1] [`egm-zoom-out`, `egm-inventive-catalyst`] - Severity: Major
*   **Affected Scope:** [Lines 331-384](docs/designs/career-page-watcher.md#L331-L384)
    (Technical Plan, section 4) and [Lines 922-964](docs/designs/career-page-watcher.md#L922-L964)
    (files 14-23)
*   **Discrepancy Description:** The plan builds the SmartRecruiters, Darwinbox, Keka, Oracle and
    SuccessFactors adapters, although no starting company uses them.
*   **Rationale:** They are tested only against hand-built fixtures. Stage 8 points out that the
    brief's "do not drop as YAGNI" covers Hard requirements 1-7 only. "Also design for" sits in
    the Fetching section.
*   ***AI Suggestion:*** ESCALATE
*   ***Justification:*** Only you know what you meant by "design for". It can be read either way.
*   ***Proposed Edit:*** (a) Defer: keep the section 4 rows and the `check-company` patterns,
    remove those five modules from files 14-23 and from the fixtures, add them to Future
    Improvements, and drop C29. (b) Build: record "author decision: build now" in section 4 and
    apply C29.

### [Issue D2] [`egm-inventive-catalyst`, `egm-design`] - Severity: Major
*   **Affected Scope:** [Lines 50-83](docs/designs/career-page-watcher.md#L50-L83) (Goals G2 and
    G8), Non-Goals (ntfy only)
*   **Discrepancy Description:** Nothing detects the watcher itself not running.
*   **Rationale:** Per-company health runs inside the run itself. If runs stop because the
    schedule is disabled, setup fails or runs time out, only a missing weekly digest shows it.
*   ***AI Suggestion:*** ESCALATE
*   ***Justification:*** Option (b) conflicts with your ntfy-only scope, so this is a trade-off for
    you to make.
*   ***Proposed Edit:*** (a) Accepted risk: add a C17 row saying GitHub emails on failed runs and
    warns before disabling a schedule, and the digest is the backstop. Detection takes hours if
    runs fail, and up to 7 days if runs never start. (b) Heartbeat: each run pings an external
    check service, and the ntfy-only non-goal gets an exception.

### [Issue D3] [`egm-zoom-out` (stage 8), `egm-design`] - Severity: Major
*   **Affected Scope:** [Lines 461-512](docs/designs/career-page-watcher.md#L461-L512) (section 7
    baseline), Q9, file 6 `fingerprint`
*   **Discrepancy Description:** `workday_search_terms` are part of the fingerprint. Adding a term
    re-baselines every Workday company and silences real new jobs in that run.
*   **Rationale:** The old jobs that a new term brings in are live matches you have never been
    told about.
*   ***AI Suggestion:*** ESCALATE
*   ***Justification:*** Q9 is still waiting for your confirmation. This choice reverses what the
    draft proposed there.
*   ***Proposed Edit:*** (a) The fingerprint becomes `provider|careers_url` only. Newly visible
    jobs are judged and pushed, grouped above 5. Close the Workday half of Q9. (b) Keep it as it
    is, and state the silencing as an accepted risk in C17.

### [Issue D4] [`egm-comprehension`, `egm-zoom-out` (stage 8), `egm-codebase-details`] - Severity: Major
*   **Affected Scope:** [Lines 555-577](docs/designs/career-page-watcher.md#L555-L577) (section
    11), file 30, file 40, build step 3, CUJ 5
*   **Discrepancy Description:** `check-company`, `notify-test` and `test-match` cannot run from
    `workflow_dispatch`, yet the plan and the README rely on it.
*   **Rationale:** Your requirement 1 says "nothing runs on my laptop".
*   ***AI Suggestion:*** ESCALATE
*   ***Justification:*** This decides whether the diagnosis commands are an exception to
    requirement 1.
*   ***Proposed Edit:*** (a) Add `command` (choice: run, notify-test, check-company, test-match)
    and `arg` inputs to `watch.yml`, upload `--dump` output as an artifact, and commit only for
    `run`. (b) State that the diagnosis commands run locally as an accepted exception, and add a
    local setup section to the README plan.

### [Issue D5] [`egm-zoom-out`, `egm-inventive-catalyst`, `egm-design`] - Severity: Major
*   **Affected Scope:** [Lines 461-512](docs/designs/career-page-watcher.md#L461-L512) (section
    7), file 25, section 11
*   **Discrepancy Description:** `last_seen` and `last_attempt` change on every run, which causes
    about 96 commits a day with large diffs to `seen.json`.
*   **Rationale:** The churn exists only for 60-day pruning.
*   ***AI Suggestion:*** ESCALATE
*   ***Justification:*** Both options work. You choose between file growth and pruning logic.
*   ***Proposed Edit:*** (a) Drop `last_seen`, `touch` and pruning, and store `last_attempt` as a
    date. That gives about 1 commit a day. (b) Keep pruning, but store `last_seen` and
    `last_attempt` as dates, and do not prune while `alerted == "zero"`.

### [Issue D6] [`egm-codebase-details`] - Severity: Major
*   **Affected Scope:** [Lines 104-111](docs/designs/career-page-watcher.md#L104-L111) (Q1), file
    30 cron line
*   **Discrepancy Description:** Q1 (public or private repo) is still open. CB-N8 adds that the
    60-day schedule auto-disable applies only to public repos.
*   **Rationale:** Q1 sets the cron interval, cost and privacy, and decides whether Q17 matters at
    all.
*   ***AI Suggestion:*** ESCALATE
*   ***Justification:*** This is a fact about your repo, and only you can supply it.
*   ***Proposed Edit:*** Set the cron to `7,22,37,52 * * * *` (public) or `7,37 * * * *`
    (private). Update Q1, and mark Q17 "not applicable" if the repo is private.

## Prioritized Findings & AI Suggestions

### [Issue 1] [`egm-design`, `egm-implementation-readiness`] - Severity: Blocker
*   **Affected Scope:** [Lines 404-458](docs/designs/career-page-watcher.md#L404-L458) (section 6,
    step 4), file 8, file 33
*   **Discrepancy Description:** C1. Fuzzy matching accepts any title whose words are a subset of
    a synonym.
*   **Rationale:** Verified with rapidfuzz: "cloud engineer", "engineer", "developer" and
    "engineer platform" each score 100.0. That floods the phone and makes generic+stack
    unreachable.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The drafting trace missed this. `token_set_ratio` is symmetric, and the
    guard checks only one direction.
*   ***Proposed Edit:***
    *   Location: section 6, step 4, and file 8 `match`.
    *   Change:
        *   Accept only if the score is at least `threshold` AND the set of title words, minus
            `allow_extra_words`, equals the set of synonym words.
        *   Add trace and test rows: Cloud Engineer → near_miss (fuzzy 100, missing synonym
            word); Lead Engineer → near_miss or generic+stack; Developer → generic;
            Platform Engineer → generic; Data Architect → near_miss; Analytics Manager →
            near_miss.
        *   Re-trace the brief's 11 rows. They do not change: "Engineer II, Data Platform" still
            has an equal word set.
        *   In file 33, "Software Engineer with 2 keywords" → near_miss (fuzzy 76).

### [Issue 2] [`egm-codebase-details`] - Severity: Blocker
*   **Affected Scope:** [Lines 1006-1029](docs/designs/career-page-watcher.md#L1006-L1029) (file
    27, step 8) and [Lines 1043-1059](docs/designs/career-page-watcher.md#L1043-L1059) (file 30,
    step 6)
*   **Discrepancy Description:** C2. If `reports/` does not exist, `git add state reports` stages
    nothing, so state is never committed.
*   **Rationale:** Baseline runs write no near-misses. The result is a re-baseline every run, and
    no job is ever pushed.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** git fails on a pathspec that matches nothing. Verified.
*   ***Proposed Edit:*** In runner step 8, when not `dry_run`, always create
    `reports/near_misses.md` with its header if it is missing. Add the test_run case "first run
    writes reports/near_misses.md and state/*.json".

### [Issue 3] [`egm-implementation-readiness`] - Severity: Blocker
*   **Affected Scope:** [Lines 1030-1036](docs/designs/career-page-watcher.md#L1030-L1036) (file
    28) and [Lines 806-819](docs/designs/career-page-watcher.md#L806-L819) (file 6)
*   **Discrepancy Description:** C3. Mastercard has no `careers_url`, so validation fails every
    run.
*   **Rationale:** A bad config fails the whole run by design.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid.
*   ***Proposed Edit:*** In file 6, skip the `provider` and `careers_url` checks for
    `enabled: false` entries, but still require `name`. In file 28, Mastercard keeps
    `front_end` only, plus `enabled: false`. Add a test_config case. This keeps your brief's
    "VERIFY" entries as written, with no invented placeholder URL.

### [Issue 4] [`egm-design`, `egm-zoom-out`, `egm-inventive-catalyst`, `egm-implementation-readiness`] - Severity: Blocker
*   **Affected Scope:** [Lines 404-415](docs/designs/career-page-watcher.md#L404-L415) (section 6,
    step 0), file 11, file 27 step 4, G2
*   **Discrepancy Description:** C4. Multi-location and unknown-location jobs are dropped silently
    and marked seen for good.
*   **Rationale:** This is a silent-miss path in the main provider, Workday.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Valid. It contradicts G2.
*   ***Proposed Edit:***
    *   Add to G2: "A job that could be a match is never discarded silently. If the decision is
        uncertain, it goes to near-miss."
    *   In section 6 step 0 and the runner, sort locations into three groups. Known and inside
        the list: continue. Known and outside: drop. Unknown ("N Locations", empty, or no
        country): match the title first; on accept or near-miss call `fetch_details` for the
        real location; if that fails, near-miss with rule `location-unknown`.
    *   Remove the sitemap special case in the runner. Sitemap jobs have unknown location, so
        they take the same path.

### [Issue 5] [`egm-zoom-out`, `egm-comprehension`, `egm-structural`, `egm-style`, `egm-implementation-readiness`, `egm-codebase-details`] - Severity: Major
*   **Affected Scope:** Sections 1, 3, 4 and 6; files 5, 8, 9, 11 and 27
*   **Discrepancy Description:** C5. The adapter and matcher contracts are defined several ways.
    `Details`, `FetchResult` and `RunSummary` are undefined.
*   **Rationale:** An implementer cannot tell which contract is real.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** These are drafting inconsistencies.
*   ***Proposed Edit:***
    *   Define one contract: `fetch(company, http, roles) -> list[Job]` (truncation raises, per
        Issue 7, so no flag is needed) and optional `fetch_details(job, http) -> Details(description, posted_at, location)`.
    *   Define `match(title, get_description, roles) -> Decision(result, rule, score, normalized)`.
    *   The runner owns the location check, and stores `"dropped"` in `seen` as a separate value,
        not as a `Decision.result`.
    *   Define `Details` and `RunSummary` in file 5.
    *   Update sections 1, 3, 4 and 6 to match.

### [Issue 6] [`egm-comprehension`, `egm-structural`, `egm-style`, `egm-design`] - Severity: Major
*   **Affected Scope:** [Lines 9-26](docs/designs/career-page-watcher.md#L9-L26) (Overview), section
    3 `url`, CUJ 1, section 8
*   **Discrepancy Description:** C6. The Overview says "apply page", but the author chose the job
    page. The push body format also differs between CUJ 1 and section 8.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** Your reconciliation decision 6 settles which is right.
*   ***Proposed Edit:*** Overview: "Tapping the push opens the job's public page on the hiring
    system." Section 3: `url: public job page`. CUJ 1 body: "rule: synonym (100)".

### [Issue 7] [`egm-zoom-out`, `egm-inventive-catalyst`, `egm-design`, `egm-implementation-readiness`] - Severity: Major
*   **Affected Scope:** Section 4 notes, file 11, file 12
*   **Discrepancy Description:** C11. Workday truncation counts as success and sends no alert. Page
    caps are also undefined.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** This contradicts "a partial list is never returned".
*   ***Proposed Edit:*** A pass with `total >= 2000`, or a hit on any page cap, raises
    `FetchError("truncated at <n>; narrow workday_search_terms")`. Remove `truncated` from the
    health schema. Add a test.

### [Issue 8] [`egm-design`] - Severity: Major
*   **Affected Scope:** Section 7 `alerted` rules, CUJ 2
*   **Discrepancy Description:** C12. A baseline that returns 0 jobs is never alerted.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:*** The zero alert fires when the count is 0 and either the last count was
    above 0 or the company has never had a fetch with more than 0 jobs. Update CUJ 2 to say so,
    and add a test.

### [Issue 9] [`egm-design`] - Severity: Major
*   **Affected Scope:** Section 6, step 2
*   **Discrepancy Description:** C13. Exclude-first silently rejects real data-engineer titles,
    for example "Data Engineer - Sales Analytics".
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:*** In step 2, an exclude hit whose title also contains a whole synonym goes
    to near_miss (rule `exclude+synonym`). Add a trace row and a test.

### [Issue 10] [`egm-inventive-catalyst`, `egm-design`, `egm-codebase-details`] - Severity: Major
*   **Affected Scope:** Section 1, file 27 steps 6-8, file 30, section 11
*   **Discrepancy Description:** C10. State is saved only at the end, so a crash or timeout causes
    repeated pushes.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:*** Save `seen.json` atomically after each successful push. Note: this is a
    local file write, not a commit. Steps 6-8 run inside a `try/finally` that saves state and the
    report. The watcher step gets `timeout-minutes: 8` inside the 10-minute job. Add the
    "exception after push" test.

### [Issue 11] [`egm-design`, `egm-implementation-readiness`, `egm-codebase-details`] - Severity: Major
*   **Affected Scope:** Sections 7 and 8, files 25 and 27
*   **Discrepancy Description:** C14. Alert and digest delivery on failure is undefined, and the
    weekly counters are undefined.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:***
    *   Set `alerted`, and reset the counters, only when `send` returns True.
    *   Counters:
        *   `runs` counts each non-dry run.
        *   `companies_checked` counts each attempted fetch.
        *   `jobs_seen` counts new jobs (baselines excluded).
        *   `matches` counts accepted jobs.
        *   `near_misses` counts near-miss rows.
        *   `failures` counts failed company fetches.
    *   Give the digest message as one line per counter.
    *   Add tests for "recovered", for a missing `last_digest_at`, and for a failed alert push.

### [Issue 12] [`egm-structural`, `egm-design`, `egm-zoom-out` (stage 8)] - Severity: Major
*   **Affected Scope:** New section after Alternatives Considered
*   **Discrepancy Description:** C17. There is no Risks & Mitigations section.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:*** Add a `## Risks & Mitigations` table with columns risk, mitigation or
    "accepted", detection, and Q number. Rows:
    *   watcher death (D2);
    *   GitHub schedule delay (Q2);
    *   private-repo cost (Q1);
    *   public-repo privacy (Q1);
    *   Workday blocking the honest User-Agent (Q14);
    *   ntfy limits and phone offline beyond the cache (Q12);
    *   a list that shrinks but stays above 0;
    *   the Workday generic-title gap (Alt F);
    *   duplicates after a crash (G3);
    *   re-baseline silencing (Q9, depending on D3).

### [Issue 13] [`egm-comprehension`, `egm-style`, `egm-design`] - Severity: Major
*   **Affected Scope:** G1, G3, Overview line 25
*   **Discrepancy Description:** C18. G1 measures from the wrong point. G3's "never lost"
    overclaims. "Never silent" overclaims.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:***
    *   G1: "pushed within one schedule interval plus run time of the job appearing on the
        hiring system's endpoint. This is a target, because GitHub can start runs late (Q2).
        Cron minutes are off the hour."
    *   G3: "accepted by ntfy". Exception: a re-baseline (per D3). Each job is "sent once, alone
        or in a grouped push".
    *   Overview: name the two alert triggers instead of "never silent".

### [Issue 14] [`egm-comprehension`, `egm-structural`, `egm-style`] - Severity: Major
*   **Affected Scope:** Q8, line 300, section 6 lines 404-458, Alternative C
*   **Discrepancy Description:** C7. Rule numbers are mixed, and "the 'both' decision" and "the
    rule-order conflict" are never explained.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:*** Refer to rules by name everywhere. Fix the `roles.yaml` comments. Add two
    sentences at the top of section 6: the brief's order, why `token_set_ratio` broke it, and the
    two fixes. Rename the Alternative C heading to state the problem.

### [Issue 15] [`egm-implementation-readiness`] - Severity: Major
*   **Affected Scope:** Section 6 and file 8
*   **Discrepancy Description:** C8. No score or rule name is defined for most outcomes, and there
    is no rounding rule or tie-break.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:*** Add an outcome table.

| Outcome | Rule name | Score |
|---|---|---|
| Synonym match | `synonym` | 100 |
| Fuzzy match | `fuzzy` | `round(score)`, best synonym; tie goes to the first synonym in list order |
| Exclude | `exclude` | 0 |
| Exclude override | `exclude-override` | count of stack keywords |
| Generic title | `generic+stack` | count of stack keywords |
| Step-6 near-miss | `fuzzy` | its score |
| Reject with no rule | `none` | 0 |

### [Issue 16] [`egm-comprehension`, `egm-style`, `egm-implementation-readiness`] - Severity: Major
*   **Affected Scope:** Overview, Q7, section 6 trace table, "Inputs fixed before coding"
*   **Discrepancy Description:** C9. Gaps in the feature spec.
    *   No table of starting companies.
    *   No "Expected (brief)" column.
    *   Q7 is stale.
    *   "Only value that depends on an open question" overclaims.
    *   Q11 and Q12 are handled implicitly.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:***
    *   Add a "Starting companies" table after the Overview: company, provider,
        careers_url status (confirmed or VERIFY).
    *   Add an "Expected (brief)" column to the trace table.
    *   Rewrite Q7 as "read from career-ops on 2026-11-27; not tested live".
    *   Rewrite the inputs paragraph to list the two results that stop the build (Q14, Jibe).
    *   State that Q11 means 7 days from the first run, and that Q12 is handled by the 429 retry.

### [Issue 17] [`egm-design`, `egm-zoom-out` (stage 8)] - Severity: Major
*   **Affected Scope:** G5, CUJ 4, section 2
*   **Discrepancy Description:** C15. Workday search terms and synonyms are coupled, but nothing
    documents it.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The documentation part is independent of D3. The fingerprint part
    follows D3.
*   ***Proposed Edit:*** In G5 and CUJ 4, say that a new synonym reaches Workday only if a search
    term covers it. Add `spark` and `snowflake` to the default `workday_search_terms`.

### [Issue 18] [`egm-zoom-out`, `egm-inventive-catalyst`, `egm-design`] - Severity: Major
*   **Affected Scope:** Section 7, file 25
*   **Discrepancy Description:** C16. Per-run commit churn.
*   ***AI Suggestion:*** PROPOSE FIX (the edit follows D5)
*   ***Proposed Edit:*** Whichever option D5 picks, store `last_attempt` as a date.

### [Issue 19] [`egm-implementation-readiness`, `egm-codebase-details`] - Severity: Major
*   **Affected Scope:** [Lines 744-758](docs/designs/career-page-watcher.md#L744-L758) (Build
    order)
*   **Discrepancy Description:** C19. The build steps cannot each be tested on their own.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:***
    *   Step 1 adds files 2, 28, 29 and 32.
    *   The registry (file 9) is created in step 1 holding only the modules that exist, and each
        later step adds its entries.
    *   Step 2 uses hand-built fixtures, which step 3 replaces with `--dump` captures.

### [Issue 20] [`egm-codebase-details`, `egm-implementation-readiness`, `egm-style`] - Severity: Major
*   **Affected Scope:** Files 7, 32, 34 and 35
*   **Discrepancy Description:** C20. The test infrastructure cannot be built as described.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:***
    *   File 7: `Http(transport=None, sleep=time.sleep, clock=time.monotonic, dump_dir=None)`;
        `--dump` uses an httpx response event hook, with the file extension chosen from
        Content-Type.
    *   File 32: `mock_http` takes an ordered list of responses per route.
    *   File 35: Workday pages have exactly 20 jobs; list full fixture paths.
    *   File 34: remove "Jibe detail".

### [Issue 21] [`egm-codebase-details`] - Severity: Major
*   **Affected Scope:** File 11 and the section 7 example
*   **Discrepancy Description:** C21. The Workday id embeds the title and place slug. `total` may
    be 0 on later pages.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:***
    *   id = `workday:` + the text after the last `_` in the final `externalPath` segment. If
        that does not parse, use the whole `externalPath`. Mark this unverified, to be checked in
        build step 3.
    *   Keep `externalPath` in `native`.
    *   Read `total` from the `offset=0` page only.
    *   Add a fixture where page 2 has `total: 0`.

### [Issue 22] [`egm-codebase-details`, `egm-implementation-readiness`] - Severity: Major
*   **Affected Scope:** File 6, file 8
*   **Discrepancy Description:** C22. Config phrases do not go through the abbreviation map, so
    the synonym "data engineering" can never match.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:*** Normalize every config phrase with `normalize_text` plus the abbreviation
    map, without removing level tokens.

### [Issue 23] [`egm-implementation-readiness`] - Severity: Major
*   **Affected Scope:** Files 10-13 and file 24
*   **Discrepancy Description:** C23. Fields marked "confirm in step 3" have no fallback, and the
    `check-company` fallbacks are underspecified.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:***
    *   An unconfirmed field defaults to `None`. A missing Workday description makes
        exclude-override and generic+stack see 0 keywords. That does not block the build, but
        build step 3 records it in Q6.
    *   `check-company`: for sitemap, report the count of `<loc>` URLs and ask for
        `url_pattern`. For Playwright, report "needs selectors".
    *   For Phenom, read `lang`, `country` and `urlPrefix` from the page's `phApp` JSON. Mark
        this unverified.

### [Issue 24] [`egm-implementation-readiness`] - Severity: Major
*   **Affected Scope:** Section 7, file 25 `Seen.baseline`
*   **Discrepancy Description:** C24. Re-baseline is underspecified.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:*** A baseline merges with existing entries: new ids get
    `decision: "baseline"` and `rule: null`. Then it sets `fingerprint` and `baseline_done`.

### [Issue 25] [`egm-codebase-details`] - Severity: Major
*   **Affected Scope:** File 30
*   **Discrepancy Description:** C25 (safety part). Dispatch inputs are pasted into `run:` as
    `${{ }}`, which allows script injection.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** The safety fix is independent of D4.
*   ***Proposed Edit:*** Pass inputs through `env:` and build an argument array. Set the bot email
    `41898282+github-actions[bot]@users.noreply.github.com`.

### [Issue 26] [`egm-implementation-readiness`, `egm-codebase-details`] - Severity: Major
*   **Affected Scope:** Section 9, file 7, file 36
*   **Discrepancy Description:** C26. The retry count is off by one, and the retry and robots.txt
    semantics are undefined.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:***
    *   "4 attempts in total".
    *   Retry on `TimeoutException`, `ConnectError`, `RemoteProtocolError`, 429 and 5xx.
    *   If `Retry-After` is not an integer, or is over 60 s, use the backoff.
    *   robots.txt: fetch it with the same client and pass the text to `.parse()`. Follow
        RFC 9309: 4xx means allow, 5xx or an unreachable server means disallow. The UA token is
        `career-page-watcher`.
    *   Tests: "4 timeouts → FetchError" and "3 timeouts then 200 → success".

### [Issue 27] [`egm-zoom-out`, `egm-style`, `egm-implementation-readiness`, `egm-codebase-details`] - Severity: Major
*   **Affected Scope:** [Lines 1155-1158](docs/designs/career-page-watcher.md#L1155-L1158)
*   **Discrepancy Description:** C27. File 42 lists this doc as "Create". The two drafting files
    are left loose at the repo root.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:***
    *   File 42 → `docs/designs/career-page-watcher.md (Modify)`: "record build step 3 results
        and the answers to Q3-Q6, Q10 and Q14-Q16".
    *   Move `concepts_brief.md` to `docs/designs/career-page-watcher.brief.md` and link it from
        Additional Resources.
    *   Delete `design_draft.md`, which duplicates the target.

### [Issue 28] [`egm-style`] - Severity: Major
*   **Affected Scope:** [Lines 1163-1182](docs/designs/career-page-watcher.md#L1163-L1182)
    (Verification Plan)
*   **Discrepancy Description:** C28. The E2E pass conditions are subjective.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Proposed Edit:*** These replace the current text:
    *   "the first 5 titles appear on the company's public careers page";
    *   "every push arrives within 2x the cron interval of `first_seen`; record the maximum
        against Q2";
    *   "every enabled company has `consecutive_failures == 0`";
    *   "with the fields from section 8".

### [Issue 29] [`egm-codebase-details`] - Severity: Major
*   **Affected Scope:** Section 4 oraclecloud row, files 14-23
*   **Discrepancy Description:** C29. Oracle paging uses `hasMore`. The stop condition should
    probably be `items[0].TotalJobsCount`, but that is unverified.
*   ***AI Suggestion:*** PROPOSE FIX (only if D1 = build)
*   ***Proposed Edit:*** Page until `offset >= items[0].TotalJobsCount` or `requisitionList` is
    empty. Confirm against career-ops' `oraclecloud.mjs` before coding.

### [Issue 30] [`egm-structural`, `egm-style`] - Severity: Nit
*   **Affected Scope:** Lines 702, 720, the headings at 27 and 225, links, repo naming
*   **Discrepancy Description:** C30. Structural tidy-ups.
*   ***AI Suggestion:*** PROPOSE FIX (partial) and CONTEST (headings)
*   ***Justification:***
    *   "The Problem" and "Technical Plan (Architecture)" are the heading names in the egm-draft
        template the doc was built from (`skills/egm-draft/references/design_doc.md` in the egm
        plugin, which the reviewer could read). Renaming them would make the doc diverge from
        the template, so that part is contested.
    *   The other items are valid.
*   ***Proposed Edit:***
    *   Promote Additional Resources and Future Improvements to `##`.
    *   Make the brief and the Greenhouse docs into Markdown links.
    *   Use "career-ops (career-ops-hq/career-ops, formerly santifer/career-ops)" on first use
        and "career-ops" after that.
    *   Remove the horizontal rules at 681, 700 and 730, and re-wrap lines 213, 419 and 430.

### [Issue 31] [`egm-style`, `egm-comprehension`, `egm-structural`] - Severity: Nit
*   **Affected Scope:** Throughout (the SY-N, SY9-N, Comp #11/12/14/15/16 and ST-N9/N10 items)
*   **Discrepancy Description:** C31. Subjective, informal or unsupported wording; undefined terms
    (RMK, CSB, CXS, VERIFY, "DE description"); "step 3" used in three senses; "accepted by the
    author" read as the wrong meaning in E and F.
*   ***AI Suggestion:*** PROPOSE FIX
*   ***Justification:*** These are cheap and remove ambiguity. They are applied as the reviewers
    suggested.
*   ***Proposed Edit:*** Apply the reviewers' rewrites in place. Define the acronyms on first use.
    Write "build step 3" everywhere. In E and F, say "Rejected by the author (2026-11-28) on the
    drafter's recommendation".

### [Issue 32] [`egm-zoom-out`] - Severity: Nit
*   **Affected Scope:** Files 7, 8, 13 and 25 (code-level literals), and the section 4 table
*   **Discrepancy Description:** C32. Code-level detail in the plan, and false precision on
    unverified endpoints.
*   ***AI Suggestion:*** CONTEST (the literals) and PROPOSE FIX (the "unverified" marking)
*   ***Justification:*** The literals sit in the DetailedRange. The egm-draft skill requires that
    section to be detailed enough to implement "without having to make any impactful
    decisions", and schemas and pseudocode are allowed there. The Stage 9 reviewers asked for
    more of this detail, not less (IR-M3, IR-M10, CB-M10). Removing the Phenom body or the
    helper lists would reopen those findings.
*   ***Proposed Edit:*** Add a "Source" note to the section 4 table: "All rows: read from
    career-ops code, not tested live (unverified)."

### [Issue 33] [`egm-codebase-details`, `egm-implementation-readiness`, `egm-design`, `egm-zoom-out`] - Severity: Nit
*   **Affected Scope:** Various files (C33)
*   **Discrepancy Description:** Small technical details.
*   ***AI Suggestion:*** PROPOSE FIX for the items that would otherwise make the code wrong.
    DECLINE the rest.
*   ***Justification:*** The fixes are cheap and some prevent real bugs. The declined items are
    cosmetic, or are trivial choices to make at coding time.
*   ***Proposed Edit:***
    *   **Fix:**
        *   `field(default_factory=dict)`, and `dataclasses.replace` for frozen `Job`.
        *   Exact pins in `requirements.txt`, so rapidfuzz scores do not move.
        *   `yaml.safe_load`.
        *   Playwright grep `^\s*-?\s*provider:\s*playwright`.
        *   User-Agent and repo URL from `GITHUB_REPOSITORY`.
        *   Sitemap XML namespace.
        *   `pytest.ini` with `pythonpath = .` (added to the file list).
        *   No detail calls for grouped pushes.
        *   `run --company` runs a disabled entry, so VERIFY companies can be tested.
        *   Logger name `watcher`.
    *   **Decline:**
        *   `fetch-depth`.
        *   `.xml.gz` sitemaps.
        *   Greenhouse embed and EU URL forms.
        *   `html.parser` instead of a regex.
        *   Redundant config entries.
        *   The `sde` regex text.
        *   `RunSummary` field list beyond Issue 5.
        *   Near-miss date format.
