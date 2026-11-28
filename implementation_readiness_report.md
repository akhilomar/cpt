# Stage 9: Implementation Readiness Report

*   **Target:** `docs/designs/career-page-watcher.md`, DetailedRange lines 732-1182
*   **Goldfish context:** `concepts_brief.md`, `design_draft.md`
*   **Reviewers:** egm-implementation-readiness and egm-codebase-details (implementation-readiness
    standard), egm-style

## egm-style

**Verdict:** no blockers, 6 majors, 10 nits.

### Major

*   **SY9-M1. Lines 736-739 overclaim "the only value that depends on an open question".**
    Other choices also wait on open questions: Q14 stop, Jibe stop, Mastercard Phenom vs Workday.
    **Fix:** "the only value fixed before coding that depends on an open question. Step 3
    settles the others, and two results stop the build..."
*   **SY9-M2. File 31: "this is where the tests run" contradicts lines 1144, 1165 and 1166.**
    Those lines run things locally. Requirement 1 limits the watcher, not development.
    "Within a minute" is untested. **Fix:** "CI is the one place tests are guaranteed to run."
*   **SY9-M3. File 34 mentions "Jibe detail responses", but file 12 has no Jibe detail call.**
    **Fix:** drop "Jibe and", or add the call.
*   **SY9-M4. File 35 fixture naming is inconsistent.**
    *   The pattern `sample-*` is broken by the names listed next to it.
    *   `pepsico-page1.json`, `page2.json` is ambiguous.
    *   "About 25 jobs per page" conflicts with Workday's 20.
    *   **Fix:** give one list with full paths.
*   **SY9-M5. File 42 lists the doc itself as "Create, at finalization".** **Fix:** drop it, or
    change it to "(Modify): record step 3 results and resolved Q3-Q6, Q10, Q14-Q16".
*   **SY9-M6. E2E steps 1 and 5 can't be checked as written.**
    *   Step 1's "titles that look real" is subjective. **Fix:** "the first 5 titles appear on the
        public careers page".
    *   Step 5 has no threshold. **Fix:** "every push within 2x the cron interval of
        `first_seen`".

### Nit

*   **SY9-N7.** "pinned" should be "minimum version" (line 765).
*   **SY9-N8.** "only when needed" is too broad: the grep also matches disabled entries
    (line 768).
*   **SY9-N9.** "`FetchError` for any failure" conflicts with the runner also catching a plain
    `Exception` (line 803).
*   **SY9-N10.** "Before splitting" is ambiguous for `sde 2` -> `sde2` (line 847).
*   **SY9-N11.** "see below" and a sentence with no subject (lines 891-897).
*   **SY9-N12.** "exactly as in" is filler (line 928).
*   **SY9-N13.** "(copied from career-ops)" is ambiguous (line 939).
*   **SY9-N14.** "honour" should be "honor" (line 945).
*   **SY9-N15.** "location ok?" is informal (line 974).
*   **SY9-N16.** "as specified" and "healthy" have no stated reference (lines 1176, 1179).

## egm-implementation-readiness

**Verdict: FAIL.** 2 blockers, 11 majors, 14 nits.

### Blocker

*   **IR-B1. The fuzzy rule accepts bare generic titles.** Same issue as DE-B1.
    *   "Engineer - Platform" (-> `engineer platform`, a subset of `data platform engineer`),
        "Senior Engineer" (-> `engineer`) and "Developer" are all accepted at score 100.
    *   That contradicts file 33's "Engineer - Platform is treated as generic".
    *   **Fix:** after removing level tokens and `allow_extra_words`, the title's words must equal
        the synonym's words. Add `engineer`, `developer` and `platform engineer` rows.
*   **IR-B2. The starting `companies.yaml` fails its own validation.**
    *   Mastercard has no `careers_url`, and validation requires one (file 6). The whole run
        then fails, and CI fails too.
    *   **Fix:** either give Mastercard a placeholder that validates
        (`provider: phenom`, `careers_url: https://careers.mastercard.com`), or skip the
        provider and URL checks for `enabled: false` entries and add a test.

### Major

*   **IR-M1. The adapter interface is defined three ways.** `Details` is not in models.py, and
    the `truncated` flag has nowhere to go. **Fix:** one signature,
    `fetch(company, http, roles) -> FetchResult(jobs, truncated=False)` and
    `fetch_details(job, http) -> Details`. Put both types in file 5 and mark section 4 as
    superseded. Same as ZO-M1, comprehension finding 3, ST-N6.
*   **IR-M2. File 33's "Software Engineer rejected with 2 keywords" contradicts fuzzy near-miss.**
    `token_set_ratio("software engineer", "data engineer")` is about 76, which is at least 75,
    so the result is near_miss. **Fix:** expect `near_miss`, or say that generic titles skip the
    fuzzy near-miss.
*   **IR-M3. Score and rule values are undefined for most outcomes.**
    *   No score is given for exclude, exclude-override or generic+stack.
    *   No rule name is given for a step-6 near-miss or a plain reject.
    *   The float-to-int rounding is not stated.
    *   There is no tie-break between synonyms with the same score.
    *   **Fix:** add a table covering these.
*   **IR-M4. The retry count contradicts its test.** "3 retries" means 4 attempts, but the test
    expects "3 timeouts -> FetchError". `Retry-After` above 60 s and HTTP-date values are not
    defined.
*   **IR-M5. The multi-location detail path is never called** (file 11 vs runner step 4). Same
    issue as DE-B2, ZO-M2, IC-M3.
*   **IR-M6. What happens when an alert or digest push fails is undefined.** **Fix:** set
    `alerted` and reset the weekly counters only when `send` returns True. Same as DE-N2.
*   **IR-M7. The weekly counters and digest format are undefined.**
    *   The plan does not say what increments each counter.
    *   It does not say whether baseline and dry runs count.
    *   `companies_checked` is missing.
*   **IR-M8. The build-order steps can't each be tested on their own.**
    *   `config.py` (step 1) validates against `PROVIDERS` (step 2), and 10 of those modules are
        built only in step 4.
    *   The real config files are not assigned to any step.
    *   The step 2 tests need fixtures that only step 3 produces.
*   **IR-M9. Fields marked "confirm in step 3" have no fallback.** The Workday description
    field matters most (exclude-override and generic+stack). For each field, give a default and
    say whether a miss blocks the build.
*   **IR-M10. The `check-company` fallbacks and Phenom selector discovery are underspecified.**
    The sitemap and Playwright fallbacks need selectors that a bare URL does not have. There is
    no extraction rule for Phenom's `lang`, `country` and `urlPrefix`.
*   **IR-M11. Re-baseline is underspecified.** The plan does not say whether old entries are
    replaced or merged, or which decision value a baseline job stores (`"baseline"`?).

### Nit

*   **IR-N1.** `selectors={}` needs `field(default_factory=dict)`. `Job` is frozen, so use
    `dataclasses.replace`.
*   **IR-N2.** Mark the section 6 signatures as superseded.
*   **IR-N3.** The state example has `workday:R123456`, but the id is `workday:` + `externalPath`.
*   **IR-N4.** The spacing test needs an injectable clock as well as an injectable sleep.
*   **IR-N5.** Page-cap behaviour is undefined: raise or return a partial list? This conflicts
    with never-partial.
*   **IR-N6.** It is unstated whether `run --company` runs a disabled entry, and how an empty
    dispatch input is handled.
*   **IR-N7.** The User-Agent and the repo URL have no source. Use `GITHUB_REPOSITORY`.
*   **IR-N8.** Logging is unspecified, but `test_notify` relies on caplog.
*   **IR-N9.** `--dump` needs an `Http(dump_dir)` argument, and a rule for .json vs .html.
*   **IR-N10.** The grouped push makes an unneeded `posted_at` detail call per job.
*   **IR-N11.** File 42 should be "Modify". Same as SY9-M5 and ZO-N5.
*   **IR-N12.** Synonyms are not normalized through the abbreviation map, so the synonym
    "data engineering" can never match.
*   **IR-N13.** These are unspecified: the `sde` collapse regex, the `RunSummary` fields, the
    near-miss date format, and the "would baseline" log text.
*   **IR-N14.** The handling of Q11 and Q12 is implicit.

### Verification run by the orchestrator (rapidfuzz, `token_set_ratio`)

| Title (normalized) | Synonym | Score |
|---|---|---|
| cloud engineer | cloud data engineer | 100.0 |
| engineer | data engineer | 100.0 |
| engineer platform | data platform engineer | 100.0 |
| developer | etl developer | 100.0 |
| software engineer | data engineer | 76.2 |
| big data developer | big data engineer | 74.3 |
| engineer data analyst | data engineer | 100.0 |

These scores confirm DE-B1/IR-B1 and IR-M2. They also confirm the drafting claim that "big data
developer" needs its own synonym: it scores 74.3, below both 88 and 75.

## egm-codebase-details

**Verdict: not ready.** 1 blocker, 15 majors, 14 nits. Repo is greenfield; library/platform
claims checked from reviewer knowledge, unconfirmed ones marked UNVERIFIED.

### Blocker
- **CB-B1 First state commit can fail forever.** `git add state reports` fails with "pathspec
  'reports' did not match" when `reports/` does not exist, staging nothing. Baseline runs write no
  near-misses, so `reports/` never appears, state is never committed, every run re-baselines, and
  no job is ever pushed. **Fix:** runner always creates `reports/near_misses.md` with its header,
  or the commit step adds `reports` only if it exists; add a test. *(Orchestrator: git does fail on
  a pathspec that matches nothing, so this holds.)*

### Major
- **CB-M1** Interface defined several ways; `Details`, `RunSummary` undefined; `"dropped"` not a
  `Decision.result` value. (= IR-M1)
- **CB-M2** Workday id: `"workday:" + externalPath` embeds place and title slug; a recruiter edit
  changes the id and re-pushes. **Fix:** id = req token after last `_` (UNVERIFIED shape), keep
  path in `native`.
- **CB-M3** Workday `total` may be 0 on pages after the first (UNVERIFIED); read it from offset 0
  only; fixture with page-2 `total: 0`.
- **CB-M4** No path for `truncated` to health. (= IR-M1)
- **CB-M5** Oracle: top-level `hasMore` is for the one-element `items`; page by
  `items[0].TotalJobsCount` (UNVERIFIED); confirm `expand`/`onlyData` from career-ops.
- **CB-M6** "Software Engineer rejected with 2 keywords" contradicts the rules (score 76.2 →
  near_miss). (= IR-M2) *(Reviewer's hand scores for "developer" 81.8 and "engineer platform" 87.2
  are wrong: the orchestrator's run gives 100.0 for both, which makes IR-B1 worse.)*
- **CB-M7** Config phrases not passed through `abbreviations`. (= IR-N12, raised to Major: breaks
  G5.)
- **CB-M8** Build order not testable per step; conftest (file 32) and config files in no step.
  (= IR-M8)
- **CB-M9** `mock_http` keyed by (method, url_prefix) cannot tell paging POSTs apart; Workday
  fixtures must be exactly 20 per page; no Jibe detail call. **Fix:** callable route or ordered
  response list.
- **CB-M10** `Http` needs `transport`, `clock`, `dump_dir` injection; `--dump` can use httpx
  `event_hooks`.
- **CB-M11** State saved only at the end. (= IC-M1, DE-M3) **Fix:** `try/finally` save; test.
- **CB-M12** `alerted` timing, `Weekly.add` call sites and definitions, missing tests for
  "recovered" and missing `last_digest_at`. (= IR-M6, IR-M7)
- **CB-M13** `notify-test`/`check-company` cannot run from `workflow_dispatch`. (= IZ-3,
  comprehension #7)
- **CB-M14** Dispatch inputs into `run:` is a script-injection pattern; pass through `env:` and
  build an args array.
- **CB-M15** File 42 mislabelled; doc is also modified by build step 3. (= SY9-M5, IR-N11)

### Nit
- **CB-N1** Retry off-by-one (= IR-M4); retry only Timeout/ConnectError/RemoteProtocolError/429/5xx.
- **CB-N2** robotparser: use `.parse()` on fetched text; set UA token; follow RFC 9309 (4xx allow,
  5xx disallow) instead of "any failure disallows" to avoid false alerts.
- **CB-N3** Use exact pins (rapidfuzz score changes would move cutoffs); state `yaml.safe_load`.
- **CB-N4** Dataclass defaults; frozen `Job` with dict field is unhashable; define Workday `native`.
- **CB-N5** Playwright grep misses `- provider: playwright`.
- **CB-N6** Bot email `41898282+github-actions[bot]@users.noreply.github.com`.
- **CB-N7** Shallow checkout vs rebase (UNVERIFIED); optional `fetch-depth`.
- **CB-N8** 60-day auto-disable applies to public repos only, so Q17 only matters if public.
- **CB-N9** UA/repo URL from `GITHUB_REPOSITORY`.
- **CB-N10** Sitemap namespace, `.xml.gz`, use `html.parser` for ld+json, validate `url_pattern`.
- **CB-N11** Phenom jobs path ambiguous (UNVERIFIED).
- **CB-N12** Greenhouse embed URLs and EU host not covered; `first_published` UNVERIFIED.
- **CB-N13** Bare `pytest` fails on `import watcher` without `pytest.ini` (`pythonpath = .`).
- **CB-N14** Redundancies: duplicate generic title, unreachable "is a level token", "remote -
  india" covered by "india", `--dump` default.

### Checked accurate (reviewer)
httpx.MockTransport; token_set_ratio subset = 100; ntfy JSON publish fields; GITHUB_* env vars;
concurrency semantics (only one pending run); setup-python pip cache; playwright install command;
per-job minute rounding; `os.replace`.
