# Career-Page Job Watcher

*   **Author:** akhilomar
*   **Status:** Implemented (2026-11-28)
*   **Date:** 2026-11-28

--------------------------------------------------------------------------------

## Overview

The watcher is a Python 3.12 program with three runtime dependencies that runs on a GitHub
Actions schedule. Each run asks the hiring system behind each tracked company's careers page
(Workday, Greenhouse, Jibe and others) for its current job list. It compares that list with the
jobs it saw on earlier runs and checks each new job against the author's target role (Data
Engineer, India). For every match it sends a high-priority push to the author's phone through
ntfy.sh. Tapping the push opens the job's public page on the hiring system.

The list of companies and the role keywords are plain YAML files. The author can edit them from
the GitHub web or mobile UI. State (the jobs already seen, and how well each company fetch is
doing) is stored as JSON files, and the workflow commits them back to the repository after each
run. Nothing runs on the author's laptop.

The main design concern is not finding jobs. It is noticing when the watcher has **stopped**
finding them. Every company has a health record. A low-priority alert is sent when a company's
fetch fails 3 runs in a row, or when it returns 0 jobs (after returning more, or on its very
first fetch). Breakages that leave a non-zero but shrunken list are not detected; see Risks &
Mitigations.

### Starting companies

| Company | Provider | `careers_url` status |
|---|---|---|
| Adobe | workday | confirmed (`adobe.wd5.myworkdayjobs.com/external_experienced`) |
| Airbnb | greenhouse | confirmed (`boards.greenhouse.io/airbnb`); the feed is global, filtered to India locally |
| PepsiCo | jibe | platform confirmed (`pepsico.jibeapply.com`); JSON endpoint to verify (Q3) |
| Chevron | workday | host known (`chevron.wd5.myworkdayjobs.com`); site name to verify (Q4) |
| Mastercard | unknown: workday or phenom | to verify (Q5); only the Phenom front end is known |

"To verify" items are marked `# VERIFY` in the brief and in `config/companies.yaml`, and they are
resolved in build step 3 by running `check-company`.

## The Problem

1.  **LinkedIn is late.** A job usually appears on the company's own hiring system hours to days
    before it shows up on LinkedIn. The author's goal is to apply before the job reaches
    LinkedIn. Checking the tracked careers sites by hand several times a day is not sustainable.
2.  **Careers sites hide the real source.** Many company careers pages are marketing front ends
    (Radancy/TalentBrew, Phenom, WordPress) placed over the actual hiring system. Scraping the
    front end is slow and breaks when the page layout changes. The hiring system underneath often
    has a public JSON endpoint that is cheaper and more stable, but it has to be found first.
3.  **The previous tool missed jobs silently.** The author used career-ops before
    (career-ops-hq/career-ops, formerly santifer/career-ops; called "career-ops" below). Its
    main failure was that a company fetch could break and return nothing. Nothing
    distinguished "no new jobs" from "the fetcher is broken", so jobs were missed without any
    signal.
4.  **Job titles are inconsistent.** The same role appears as "Sr. Data Engg - Platform",
    "Associate Manager - Data Engineering", "ETL Developer" or "Engineer II, Data Platform".
    Other titles look close but are different jobs ("Data Analyst", "Data Entry Operator"). Plain
    keyword search either misses real matches or floods the phone with wrong ones.

**Proposed solution:** one adapter per hiring system that calls its JSON endpoint directly, with
an ordered fallback for sites that have none. A rule-based title matcher whose rules live in
YAML, which records which rule fired. Per-company health tracking that turns silent failures
into alerts. All of it runs on a GitHub Actions schedule, with state committed to the repo.

## Goals

*   **G1 - Fast notification.** A matching job is pushed within one schedule interval plus run
    time of the job first appearing on the hiring system's endpoint: about 15-20 minutes on a
    public repo, about 30-35 minutes on a private repo. Manual runs from `workflow_dispatch` are
    also possible. GitHub can start scheduled runs late (Q2), so this is a target, not a
    guarantee. Cron minutes are set off the top of the hour to reduce that delay.
*   **G2 - No silent misses.** Every enabled company ends each run in one of two states: the
    fetch succeeded, or the failure is counted in `state/health.json`. A low-priority alert is
    sent when a company fails 3 runs in a row, or returns 0 jobs (after earlier returning more,
    or on its first fetch). **A job that could be a match is never discarded silently:** when a
    decision is uncertain (unknown location, an exclude term next to a synonym, a fuzzy score in
    the review band), the job goes to near-misses. Only a confident reject or a confident
    out-of-list location is silent.
*   **G3 - A failed push is retried.** A job is marked seen only after ntfy accepts its push
    (HTTP 2xx), so a failed push is retried on the next run. "Accepted by ntfy" is the
    guarantee; a phone that is offline longer than ntfy.sh keeps messages can still miss one
    (Q12). The accepted cost (author decision, 2026-11-27): if a run dies after sending but
    before its state is saved, the next run pushes the same job again. Exception: a re-baseline
    (section 7) marks every current job seen without pushing. In a run that completes, each new
    matching job is sent once, either as its own push or as one line in a grouped push (when a
    company has more than 5 new matches in one run).
*   **G4 - Quiet first run.** The first successful fetch for a newly added company marks all its
    current jobs as seen and sends no job pushes.
*   **G5 - Config-only changes.** Adding a company takes about 3 YAML lines in
    `config/companies.yaml`. Changing role keywords means editing `config/roles.yaml`. Neither
    needs a code change, and both can be done from the GitHub mobile app. One coupling: Workday
    is searched only with `workday_search_terms`, so a new synonym reaches Workday companies only
    if one of those terms also matches it.
*   **G6 - Matching that can be tuned.** Every decision records the rule that fired and its
    score. All titles in the brief's test table produce the expected decision. Titles that are
    close but not accepted go to `reports/near_misses.md` instead of the phone, so keywords can
    be tuned from real data.
*   **G7 - Easy diagnosis.** `test-match`, `check-company`, `run --dry-run` and `notify-test` let
    the author check a title, a company or the push channel without waiting for the schedule.
*   **G8 - Weekly visibility.** One weekly digest push reports companies checked, jobs seen,
    matches and failures. A quiet week then reads as "it ran and found nothing", not "it may be
    dead".
*   **G9 - Low footprint.** The only runtime dependencies are httpx, pyyaml and rapidfuzz. HTML is
    parsed with the standard library (SuccessFactors tiles, JSON-LD, `check-company`), so no
    HTML parser package is added. Playwright is installed only for a company that uses it.
    Tests use recorded responses and never touch the network.

## Non-Goals

*   **Applying to jobs.** The watcher notifies only. It does not fill forms or submit
    applications.
*   **Scraping LinkedIn, Naukri or other job boards.** Only each company's own hiring system is
    in scope.
*   **Logged-in or captcha-protected portals.** If a site needs a login or blocks automated
    traffic (bot walls, captchas), the watcher reports the company as failing. It does not try to
    get around the block.
*   **Ranking or scoring job quality.** The matcher decides accept, near-miss or reject. It does
    not rank matches, and it does not use an LLM.
*   **Backfilling old jobs.** Jobs that already exist when a company is added are recorded as
    seen and never pushed.
*   **Notification channels other than ntfy.sh.** No email, Slack or Telegram.
*   **More than one user.** One person, one target role, one ntfy topic.
*   **The GitHub Pages dashboard.** The design leaves room for a published `jobs.json` that a
    later dashboard can read, but the dashboard is not built now.
*   **Running outside GitHub Actions.** The CLI runs locally for diagnosis, but scheduled
    operation depends only on GitHub Actions.

## Open Questions

**Build results (2026-11-28, build step 3).** Answered: Q3 (Jibe `GET /api/jobs?page=&limit=`
works for PepsiCo: 2,742 jobs), Q4 (Chevron's Workday site is `jobs`), Q5 (Mastercard is on
Workday at `mastercard.wd1.myworkdayjobs.com/CorporateCareers`; its Phenom site works too), Q16
(Jibe has `posted_date` and an inline `description`). Greenhouse `first_published` is present.
**Q14 is the open blocker:** every Workday tenant (Adobe, Chevron, Mastercard) answers HTTP 429
to the watcher's httpx client, while one curl request with the same honest User-Agent got 200.
The watcher does not try to get around it. Author decision (2026-11-28): when Workday cannot be
read, read the company's official career site, where the postings are the same. Adobe and
Mastercard use their Phenom sites, and Chevron uses its sitemap plus each job page's JSON-LD
(`provider: sitemap`, `url_pattern: /job/`). This is a config choice, not an automatic runtime
fallback (Alternative E): switching sources changes job ids, so it is done once, before the
company's baseline. Author decisions taken for the build ("accept all risk"): D1 defer, D2
accepted risk, D3 keep search terms in the fingerprint, D4 dispatch `command` input, D5 drop
pruning and `last_seen`, D6 private schedule until told otherwise.

*   **Q1 - Public or private repo?** This choice sets the schedule (15 or 30 minutes). It also
    decides two risks. (a) Cost: on a private repo, 30-minute runs come to about 1,440 runs a
    month. Each run is billed as at least one minute, and Playwright installs make runs longer,
    so usage may exceed the free 2,000 minutes a month. The real per-run time is unknown until
    measured. (b) Privacy: on a public repo, `config/companies.yaml` and `state/seen.json` show
    anyone which companies the author is applying to.
*   **Q2 - GitHub schedule delay.** GitHub does not promise to start scheduled runs on time, and
    delays happen under load. How large the delay is for this repo is unknown. It decides whether
    G1 holds.
*   **Q3 - PepsiCo Jibe JSON endpoint.** The brief says "likely `/api/jobs?keywords=&country=`"
    under `pepsico.jibeapply.com`. Unverified: the path, the parameters, the paging scheme and the
    response fields.
*   **Q4 - Chevron Workday site name.** The host is `chevron.wd5.myworkdayjobs.com`. The
    experienced-hire site name is unknown ("University" is the campus site).
*   **Q5 - Mastercard hiring system.** Unverified whether it is Workday at all. If it is, the
    host, tenant and site are unknown. If not, the fallback is the job JSON embedded in the Phenom
    front end, and that JSON's structure is also unverified.
*   **Q6 - Workday detail endpoint fields.** career-ops reads a real posting date from
    `jobPostingInfo.startDate` in the detail document (it measured 11 of 11 tenants returning a
    bare `YYYY-MM-DD`). Not checked live for Adobe, Chevron or Mastercard. The name of the
    description field in that document is not confirmed. The Technical Plan limits detail calls
    to at most one per new job that needs a description, a date or a location, and none for jobs
    in a grouped push.
*   **Q7 - Endpoints for the other named systems.** SmartRecruiters, Darwinbox, Keka, Oracle
    Recruiting Cloud and SuccessFactors: endpoints, paging and URL patterns were read from
    career-ops `providers/` on 2026-11-27 (section 4) but not tested live. Whether these
    adapters are built now or deferred is author decision D1 (see `goldfish_review_report.md`).
*   **Q8 - Thresholds the brief leaves open.** The plan proposes defaults that the author has
    not confirmed: N = 3 stack keywords for the `generic+stack` rule, M = 3 stack keywords for
    the `exclude-override` rule, and an empty initial fuzzy allow-list. A hand trace of the test
    table with these values gives the expected decision for every row (Technical Plan, section 6).
*   **Q9 - Re-baseline on config change.** The plan re-baselines a company quietly when its
    provider, URL or Workday search terms change, so newly visible old jobs are not pushed. The
    cost: a real new job posted in the same run as the edit is also silenced. Pending author
    decision D3: whether Workday search terms stay in the fingerprint.
*   **Q10 - Location edge cases.** How to treat "Remote" with no country, multi-location postings
    ("Bengaluru; Singapore"), and Workday's "2 Locations" summary text that hides the real
    locations.
*   **Q11 - Weekly digest timing.** Day and time (in IST) for the digest, and whether a run that
    the schedule skipped counts as a failure in it. Until answered: the digest is sent on the
    first run 7 or more days after the previous digest (or after the first run), and skipped
    runs are not counted.
*   **Q12 - ntfy.sh limits.** The public ntfy.sh server's message rate limits and message
    retention are not verified. A burst on a first run after a bug, or many grouped pushes, could
    hit them. Until answered: a 429 from ntfy is handled by the normal HTTP retry (section 9), and
    a push that still fails stays unseen and is retried next run.
*   **Q13 - robots.txt scope.** The brief requires respecting robots.txt for HTML scraping. Does it
    also apply to the public JSON endpoints of hiring systems (boards-api.greenhouse.io,
    `/wday/cxs/`)? The plan currently checks robots.txt for HTML pages only.
*   **Q14 - Honest User-Agent and Workday's firewall.** career-ops sends a browser-like
    User-Agent to Workday, and its code notes that Workday's CXS API (the public JSON job-search
    API under `/wday/cxs/`) sits behind a firewall that
    rate-limits in bursts. Unverified whether Workday blocks an honest User-Agent such as
    `career-page-watcher/1.0`. If it does, the brief's "honest User-Agent" rule and "call
    Workday" conflict, and the author must choose.
*   **Q15 - Workday `searchText` with several words.** Unverified whether
    `searchText: "data engineer"` matches titles with both words, either word, or the exact
    phrase. The plan sends one query per search term to avoid depending on it.
*   **Q16 - Jibe posted date.** career-ops' Jibe module reads `title`, `slug`, `req_id`,
    `full_location`, `city` and `country` from each job, and pages with `page` plus optional
    `limit` (up to 100). It reads no posted-date field. Unknown whether the PepsiCo response has
    one.
*   **Q17 - Does a bot commit count as repository activity?** The brief relies on the state commit
    to stop GitHub from disabling the schedule after 60 days. Unverified that commits pushed with
    the workflow's `GITHUB_TOKEN` count as activity for that rule. The 60-day disable applies to
    public repos, so this only matters if Q1 is answered "public" (author decision D6).
*   **Q18 - ntfy JSON publishing.** The plan publishes by POSTing JSON (`topic`, `title`,
    `message`, `click`, `priority`, `tags`) to `https://ntfy.sh/`, so non-ASCII job titles do not
    have to fit in HTTP headers. `notify-test` must confirm this works before the first scheduled
    run.

## Critical User Journeys (CUJs)

### CUJ 1: A new matching job reaches the phone

*   **Given**: Adobe is enabled in `config/companies.yaml` and its baseline run has finished.
    `NTFY_TOPIC` is set as a repository secret, and the phone is subscribed to that topic.
*   **When**: Adobe posts "Senior Data Engineer" in Bengaluru, and the next scheduled run fetches
    Adobe's Workday board.
*   **Then**: One high-priority push arrives. Title "Senior Data Engineer - Adobe"; body with
    location, posted date and "rule: synonym (100)"; tapping it opens the Workday job page. `state/seen.json` has the job, and the commit is on `main`. Later runs do not push it
    again.

### CUJ 2: Adding a company from the GitHub mobile app

*   **Given**: The author finds a new company whose jobs are on Greenhouse.
*   **When**: The author adds three lines (`name`, `provider`, `careers_url`) to
    `config/companies.yaml` in the GitHub mobile editor and commits.
*   **Then**: The next run fetches the board, records every current job as seen, and sends no job
    pushes. From the run after that, new matching jobs are pushed. If the entry is wrong (bad
    token, wrong provider), the run logs the error, and after 3 failed runs a low-priority
    "health" alert names the company. If the entry is valid but wrong in a way that returns 0
    jobs (for example a wrong Workday site name), the baseline run sends a low-priority
    "returned 0 jobs" alert.

### CUJ 3: A careers site changes and the fetch breaks

*   **Given**: Chevron returned 40 jobs on the last run.
*   **When**: Chevron moves to a new Workday site name, and the old endpoint returns either an
    error or an empty list.
*   **Then**: On an error, `consecutive_failures` rises each run, and the 3rd failure sends one
    low-priority alert. On an empty list, the first run with 0 jobs sends one low-priority alert
    right away. Other companies are fetched and pushed as normal in both cases. Chevron's seen
    jobs are not deleted.

### CUJ 4: Tuning keywords from near-misses

*   **Given**: The watcher has run for a week.
*   **When**: The author opens `reports/near_misses.md` on GitHub.
*   **Then**: Each near-miss row shows date, company, title, location, the rule that came closest,
    its score, and the link. The author adds a synonym to `config/roles.yaml`, then runs
    `python -m watcher test-match "<title>"` (or a `workflow_dispatch` dry run) to see the new
    decision. The edit affects future jobs only: the job in the report was already judged and is
    not re-judged, so the author applies to it from the report's link. For Workday companies the
    new synonym only takes effect if a `workday_search_terms` entry also matches it (G5).

### CUJ 5: Resolving a VERIFY item

*   **Given**: Mastercard's hiring system is unknown (Q5). Its entry is marked `# VERIFY`.
*   **When**: The author runs
    `python -m watcher check-company https://careers.mastercard.com/us/en/search-results`.
    Where this command runs (GitHub manual-run button or a local checkout) is author decision D4.
*   **Then**: The command prints the hiring system it found from the page (or "none found"), the
    config entry to paste, the job count, the first 5 titles and which of them would match. It
    sends no pushes and writes no state.

### CUJ 6: Weekly digest

*   **Given**: At least 7 days have passed since the last digest.
*   **When**: A scheduled run finishes.
*   **Then**: One default-priority push lists companies checked, jobs seen, new matches,
    near-misses and failures for the past 7 days. The weekly counters then reset.

## Technical Plan (Architecture)

### 1. Run flow

Every run, scheduled or manual, does the same steps. Each company is handled on its own inside
a try/except block, so one company failing cannot stop the others.

```text
 GitHub Actions (cron / workflow_dispatch, concurrency group "watcher")
   |
   v
 python -m watcher run
   |
   |-- load config/companies.yaml, config/roles.yaml   (fail the run if invalid)
   |-- load state/seen.json, state/health.json, state/weekly.json
   |
   |-- for each enabled company (one at a time):
   |      adapter = PROVIDERS[company.provider]
   |      jobs    = adapter.fetch(company, http, roles)  -> list[Job]  (all pages, or raise)
   |      on error:  health.failure(company)  -> maybe alert;  next company
   |      health.success(company, len(jobs))  -> maybe "0 jobs" alert
   |      if company needs baseline: mark all jobs seen, no pushes; next company
   |      new = jobs not in seen[company]
   |      for each new job:
   |          location known and outside include list -> "dropped" (silent)
   |          match(title, get_description, roles)    -> accept | near_miss | reject
   |          location unknown and accept/near_miss   -> fetch_details for the location;
   |                                                     outside -> dropped, unresolved -> near_miss
   |      accepted   -> outbox
   |      near_miss  -> reports/near_misses.md
   |      every new job (any decision) -> seen, EXCEPT accepted jobs not yet pushed
   |
   |-- try:
   |      send outbox: per company, 1-5 jobs = one push each; >5 = one grouped push
   |         mark each accepted job seen only after ntfy answers 2xx, and save seen.json
   |         to disk right away (a local file write, not a commit)
   |      send health alerts and, if due, the weekly digest
   |   finally: write all state files and reports/near_misses.md
   v
 workflow step (always runs): git add state/ reports/; commit if changed; pull --rebase; push
                              (retry up to 3 times)
```

Rejected and near-miss jobs are marked seen right away, so they are judged once. A later
change to `roles.yaml` does not re-judge them. Accepted jobs are marked seen only after the push
succeeds (the "send, then commit" decision). If ntfy is down, they stay out of `seen` and are
tried again next run.

### 2. Configuration files

`config/companies.yaml`. Only `name` and `careers_url` are required for an enabled entry;
`provider` can be left out when `check-company`'s URL patterns recognise the careers_url
(Greenhouse, Lever, Ashby, Workday, Jibe), and is required for official career sites. Every entry
needs `name`; a disabled entry needs only `name`, so `# VERIFY` entries can sit in the file before their
provider and URL are known. Everything else has a default.

```yaml
companies:
  - name: Adobe                        # display name, also the state key; must be unique
    provider: workday                  # one of the adapter names in section 4
    careers_url: https://adobe.wd5.myworkdayjobs.com/external_experienced
    front_end: https://careers.adobe.com/us/en/search-results   # optional, for humans and check-company
    enabled: true                      # optional, default true
    selectors: {}                      # optional, only for the playwright / sitemap fallbacks
```

`config/roles.yaml`:

```yaml
abbreviations: {sr: senior, jr: junior, engg: engineer, eng: engineer, engineering: engineer, mgr: manager}
level_tokens: [senior, junior, lead, staff, principal, associate, manager, director, architect,
               i, ii, iii, iv, "1", "2", "3", l3, l4, l5, sde, sde1, sde2, sde3]
synonyms: [data engineer, big data engineer, big data developer, etl developer, data platform engineer,
           analytics engineer, data pipeline engineer, data integration engineer, spark engineer,
           databricks engineer, snowflake engineer, cloud data engineer, azure data engineer,
           aws data engineer, gcp data engineer]
exclude: [data scientist, data entry, intern, internship, sales, data analyst]
fuzzy: {threshold: 88, review_threshold: 75, allow_extra_words: []}
generic_titles: [software engineer, engineer, platform engineer, backend engineer,
                 developer, software developer]
stack_keywords: [spark, pyspark, airflow, kafka, dbt, snowflake, databricks, bigquery, synapse,
                 adf, etl, data pipeline]
generic_min_keywords: 3          # N for the generic+stack rule (Q8)
exclude_override_min_keywords: 3 # M for the exclude-override rule (Q8)
locations: [india, bengaluru, bangalore, hyderabad, pune, gurugram, gurgaon, noida, mumbai,
            navi mumbai, chennai, remote - india]
workday_search_terms: [data, etl, analytics, spark, snowflake]
search_country: India   # Jibe and Phenom are asked for this country only (verified: same job counts)
```

Every phrase in this file (synonyms, exclude, generic titles, allow-list, stack keywords) is
normalized the same way as titles, including the abbreviation map, so a synonym written as
"data engineering" matches titles normalized to "data engineer". Level tokens are not removed
from config phrases.

"big data developer" is added to the brief's synonym list. Without it, "Big Data Developer"
scores below 88 against "big data engineer", and the brief's test table expects "yes".

Both files are loaded with `yaml.safe_load` and checked: unknown provider, duplicate company
name, missing required key, or a threshold outside 0-100. A bad file fails the whole run with a
message in the Actions log naming the file, the entry and the failing key. It does not run with
half a config. This is the one case where one bad entry stops every company, and it is
deliberate: a config typo fails visibly instead of silently skipping a company. GitHub emails the
repo owner when a workflow run fails, and `test.yml` fails on the same push.

### 3. The Job record

```text
Job(
  id:          str            # "<provider>:<native id>", e.g. "greenhouse:4012345"
  company:     str
  title:       str
  location:    str            # all listed places joined with "; "
  url:         str            # public job page on the hiring system
  posted_at:   date | None    # from the provider when it has one
  description: str | None     # only when the list response already includes it
  location_known: bool        # False for "N Locations", empty text, or a URL-only job
)
```

Adapters return `description` only when the list response includes it. Otherwise the runner
asks for it through the adapter's `fetch_details`, and only in the cases described in section 6.

### 4. Adapters

This is the one adapter contract; files 5 and 9 of the implementation plan define the same
signatures:

*   `fetch(company, http, roles) -> list[Job]`, required. `roles` is passed so Workday can read
    `workday_search_terms`.
*   `fetch_details(job, http) -> Details(description, posted_at, location)`, optional. Any field
    can be `None`.

An adapter either returns the full job list or raises `FetchError`. **A partial list is never
returned.** If page 7 of 9 fails, or a page cap or the Workday 2,000-row limit is hit, the whole
company counts as failed for this run. A partial list would look like jobs disappeared, and the
"0 jobs" check could not tell the difference.

"Source" below says where each detail comes from. "Brief" means the author's brief. "career-ops"
means read from career-ops `providers/` on 2026-11-27 (MIT). **All rows are unverified:** none
were tested live during drafting. `check-company` tests them in build step 3.

| Provider | Request | Paging | Native id / URL | posted_at | Source |
|---|---|---|---|---|---|
| greenhouse | `GET boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true` | none (one response) | `id` / `absolute_url` | `updated_at` or `first_published` if present (field to confirm) | brief + career-ops |
| lever | `GET api.lever.co/v0/postings/{company}?mode=json` | none | `id` / `hostedUrl` | `createdAt` (epoch ms, to confirm) | brief + career-ops |
| ashby | `GET api.ashbyhq.com/posting-api/job-board/{org}?includeCompensation=false` | none | `id` / `jobUrl` | `publishedAt` | brief + career-ops |
| workday | `POST {host}/wday/cxs/{tenant}/{site}/jobs` with JSON `{appliedFacets:{}, limit:20, offset, searchText}` | `offset` += 20 until the `total` read from the first page; 250 ms between pages; one pass per `workday_search_terms` entry, merged by id | req token (text after the last `_` in `externalPath`) / `{host}/{site}{externalPath}` | detail `GET {host}/wday/cxs/{tenant}/{site}{externalPath}` -> `jobPostingInfo.startDate`, fetched only for accepted single pushes; else first-seen time | brief + career-ops |
| jibe | `GET {board}/api/jobs?page=N&limit=100` | `page` until `totalCount` | `slug` or `req_id` / `{board}/jobs/{slug}` | unknown (Q16) | career-ops |
| smartrecruiters | `GET api.smartrecruiters.com/v1/companies/{slug}/postings?limit=100&offset=N&status=PUBLIC` | `offset` | `id` / `jobs.smartrecruiters.com/{slug}/{id}` | `releasedDate` | career-ops |
| darwinbox | `POST {origin}/ms/candidateapi/job/alljobs?companyId={id}` body `{companyId, page, sort_option:"new", limit}` | `page` until `job_counts` | row id / `{origin}/ms/candidatev2/{id}/careers/jobDetails/{seg}` | `posted_on` (epoch seconds) | career-ops |
| keka | `GET {tenant}.keka.com/careers` to read the board UUID, then `GET /careers/api/embedjobs/default/active/{uuid}` | none (one array) | `id` | `publishedOn` | career-ops |
| oraclecloud | `GET {host}/hcmRestApi/resources/latest/recruitingCEJobRequisitions?finder=findReqs;siteNumber={site},limit=N,offset=N,sortBy=POSTING_DATES_DESC&limit=N&offset=N` | `offset` until `items[0].TotalJobsCount` or an empty `requisitionList` (not `hasMore`, which describes the one-item outer list) | `Id` / `{host}/hcmUI/CandidateExperience/{lang}/sites/{site}/job/{Id}` | `PostedDate` | career-ops |
| successfactors | RMK (Recruiting Marketing, the older career-site engine): `GET {origin}/tile-search-results/?startrow=N` (HTML fragment). CSB (Career Site Builder, the newer one): `POST {origin}/services/recruiting/v1/jobs` `{keywords, locale, location:"", pageNumber, sortBy:"recent"}` | startrow by tiles returned / pageNumber | job id from tile / `{origin}/job/{urlTitle}/{id}-{locale}` | none (RMK) / `unifiedStandardStart` (CSB) | career-ops |
| phenom | `POST {origin}/widgets` with `ddoKey: refineSearch`, `from`, `size: 100`, `keywords` | `from` += 100 until `totalHits` | `jobId` / `{origin}/{urlPrefix}/job/{jobId}` | `postedDate` | career-ops |
| jsonld | `GET careers_url`, read `<script type="application/ld+json">` blocks of `@type: JobPosting` | none | `identifier` or URL / `url` | `datePosted` | brief |
| sitemap | `GET {site}/sitemap.xml` (and sitemap index), keep URLs matching `selectors.url_pattern`; new URLs are fetched one by one for their JSON-LD | none | URL | `datePosted` from the page | brief |
| playwright | headless Chrome render of `careers_url` (the runner's Google Chrome, else Playwright's Chromium); `selectors.item`, `selectors.title`, `selectors.link`, `selectors.location` | `selectors.next` if set (a next-page link or a "load more" button; clicked by event so cookie banners don't block it), max 30 pages | link URL | job page JSON-LD if present | brief; built 2026-11-29 for Thoughtworks, Goldman Sachs, Bain |

Notes on this table:

*   **phenom is an addition to the brief.** The brief says Mastercard's fallback is "the job
    JSON embedded in the Phenom page". career-ops documents a public `POST /widgets` JSON
    endpoint on Phenom sites, which returns up to 100 jobs per request and reports `totalHits`.
    The plan uses that endpoint. Its `applyUrl` points at the real hiring system and can tell
    `check-company` which system Mastercard uses (Q5).
*   **Workday's 2,000-row limit.** career-ops records that some Workday tenants stop paging at
    offset 2,000 and report `total` as exactly 2,000. Searching by term keeps each pass small.
    If a pass still reports `total` of 2,000 or more, the adapter raises
    `FetchError("truncated at 2000; narrow workday_search_terms")`. That counts as a failure, so
    the existing 3-failure alert reports it. No separate alert state is needed.
*   **Workday search terms limit what the `generic+stack` rule can see.** Generic titles such as
    "Software Engineer" usually contain none of the search terms, so Workday never returns them.
    The `generic+stack` rule then works only for providers that return the full board
    (Greenhouse, Lever, Ashby and the others). Fetching every Workday job would mean many pages
    per tenant every run. The plan accepts the gap (Alternative F).
*   **Oracle** was built on 2026-11-29 for JPMorgan Chase and verified live (277 India jobs via the
    `India` location facet; details from `recruitingCEJobRequisitionDetails`).
*   **SmartRecruiters** was built on 2026-12-03 for PhonePe, together with two single-company
    adapters: **amazon** (amazon.jobs `search.json`, `country=IND`) and **atlassian** (one
    `endpoint/careers/listings` feed). The sitemap adapter gained `selectors.title_segment` for
    sites whose URL puts the title before the city (Expedia).
*   **2026-12-06:** two single-company feeds, **mynexthire** (Angel One, one `reqlist/get` POST) and
    **spire2grow** (Myntra, the public `requisition/_search` API its app reads). The sitemap adapter
    accepts any sitemap namespace (SuccessFactors uses Google's old one) and a fixed
    `selectors.location` (PayU). Workday requests are spaced 2 s apart and HTTP 429 backs off
    15/30/60 s. `seen.json` records now store `location` and a `closed` date when a job leaves the
    site, and `python -m watcher trends` writes `reports/trends.md` after every run.
*   **SuccessFactors, Darwinbox and Keka** have no starting company.
    Whether their adapters are built now (with fixtures copied from career-ops' documented
    shapes, untested against a live site) or deferred until a company needs one is author
    decision D1. The rows above stand either way, as the design for them.
*   **The jsonld, sitemap and playwright fallbacks are explicit.** A company uses one only if
    its `provider` says so. `run` never falls through from one to the next automatically,
    because a silent fall-through could hide a broken primary source. `check-company` tries them
    in the order JSON-LD, sitemap, Playwright and reports which one found jobs.

### 5. Finding the real hiring system (`check-company`)

`check-company <name or url>` is the only place that guesses a provider. A name is looked up in
`companies.yaml`. A URL is handled in three steps:

1.  If the URL itself matches a known pattern (`*.myworkdayjobs.com/...`,
    `boards.greenhouse.io/{token}`, `jobs.lever.co/{company}`, `jobs.ashbyhq.com/{org}`,
    `*.jibeapply.com`, `jobs|careers.smartrecruiters.com/{slug}`, `*.darwinbox.in|com/...`,
    `*.keka.com/careers`, `*/hcmUI/CandidateExperience/...`, `*.successfactors.*`), use it.
2.  Otherwise fetch the page (after checking robots.txt) and search the HTML, including iframe
    `src`, links, script URLs and embedded JSON, for the same patterns. Also look for Phenom
    markers (`phApp`, `/widgets`) and JSON-LD `JobPosting` blocks.
3.  Otherwise try the fallbacks in order. JSON-LD: report the `JobPosting` count. Sitemap: report
    how many `<loc>` URLs the sitemap has, and ask the author for a `selectors.url_pattern`.
    Playwright: report "needs selectors" (and whether Playwright is installed).

For a Phenom page, `lang`, `country` and `urlPrefix` are read from the page's embedded `phApp`
JSON (unverified; confirmed in build step 3). It prints the detected provider and the YAML entry
to paste. Then it runs that adapter and
prints the job count, the first 5 titles and the match decision for each. `--dump DIR` also
saves the raw responses, which become the test fixtures. It never writes state or sends pushes.

### 6. Matching

`match(title, get_description, roles) -> Decision(result, rule, score, normalized)`, where
`result` is `accept`, `near_miss` or `reject`. `get_description` is a callable, so the
description is fetched only if a rule needs it, and at most once. The location check is done by
the runner, not by `match` (below).

**Why this order.** The brief's order was synonym, then fuzzy, then exclude. rapidfuzz's
`token_set_ratio` scores 100 whenever one title's word set contains the other's, so "Lead
Engineer - Data Analyst" (normalized `engineer data analyst`) scored 100 against "data
engineer" and fuzzy accepted it before exclude could run. The author chose two fixes together
on 2026-11-27: exclude runs before synonym and fuzzy, and fuzzy accepts only when the title and
the synonym have the same words. Either fix alone fails the test table (Alternative C).

**Location (runner, before `match`).** Lowercase the location, then check if any include entry
appears as a whole phrase. Three cases:
*   Known and inside the list: continue to `match`.
*   Known and outside the list: store as `dropped`, silently.
*   Unknown (`location_known` is false: Workday "N Locations", empty text, no country, or a
    sitemap job): run `match` first. On reject, store the reject. On accept or near-miss, call
    `fetch_details` for the real location and check again. If that call fails or still gives no
    usable location, the job becomes a near-miss with rule `location-unknown`.

Rules, in order:

1.  **Normalize the title.** Lowercase. Replace punctuation with spaces. Expand abbreviations
    word by word (`engineering` -> `engineer`). Remove level tokens as whole words. Collapse
    spaces. "Associate Manager - Data Engineering" -> `data engineer`.
2.  **Exclude.** If an exclude phrase appears as whole words in the normalized title (so
    `intern` does not hit `internal`):
    *   if the title also contains a whole synonym: near-miss (rule `exclude+synonym`);
    *   else fetch the description: with at least `exclude_override_min_keywords` stack keywords,
        near-miss (rule `exclude-override`); otherwise reject (rule `exclude`).
3.  **Synonym.** If a synonym appears as whole words in the normalized title: accept (rule
    `synonym`).
4.  **Fuzzy.** For each synonym, compute `rapidfuzz.fuzz.token_set_ratio` and take the best
    (ties go to the first synonym in list order). Accept (rule `fuzzy`) only if the score is at
    least `threshold` **and** the title's word set, minus `allow_extra_words`, equals the
    synonym's word set. Otherwise, if the score is at least `review_threshold`, remember a
    near-miss (rule `fuzzy`) and continue.
5.  **Generic title.** If the normalized title's word set equals a `generic_titles` entry's word
    set, fetch the description. With at least `generic_min_keywords` stack keywords: accept (rule
    `generic+stack`).
6.  **Otherwise** near-miss if step 4 remembered one, else reject (rule `none`).

Step 5 requires equal word sets, not "starts with": `engineer enterprise data operations
analyst` starts with `engineer`, and would otherwise be accepted on a stack-heavy description
although the brief expects a near-miss.

| Outcome | Rule | Score recorded |
|---|---|---|
| Synonym hit | `synonym` | 100 |
| Fuzzy accept or fuzzy near-miss | `fuzzy` | best `token_set_ratio`, rounded to an integer |
| Exclude reject | `exclude` | 0 |
| Exclude with a synonym in the title | `exclude+synonym` | 100 |
| Exclude with a stack-heavy description | `exclude-override` | number of stack keywords found |
| Generic title accepted | `generic+stack` | number of stack keywords found |
| Unresolved location | `location-unknown` | score of the rule that matched |
| No rule matched | `none` | 0 |

Trace with these rules and defaults. Scores were checked by running rapidfuzz on 2026-11-28.
"Expected (brief)" is the brief's test table; "—" marks rows added by review.

| Title | Normalized | Expected (brief) | Decision | Rule |
|---|---|---|---|---|
| Data Entry Operator | data entry operator | no | reject | exclude |
| ETL Developer | etl developer | yes | accept | synonym |
| Analytics Engineer | analytics engineer | yes | accept | synonym |
| Data Scientist | data scientist | no | reject | exclude (test description has no stack keywords) |
| Engineer II, Data Platform | engineer data platform | yes | accept | fuzzy 100, same words |
| Big Data Developer | big data developer | yes | accept | synonym ("big data developer" added; it scores 74 against "big data engineer") |
| Architect - Data Engineer | data engineer | yes | accept | synonym |
| Associate Manager - Data Engineering | data engineer | yes | accept | synonym |
| Deputy Director Data Engineering | deputy data engineer | yes | accept | synonym |
| Lead Engineer 2 - Enterprise Data Operations Analyst | engineer enterprise data operations analyst | near-miss | near-miss | fuzzy 100, extra words |
| Lead Engineer - Data Analyst (description with 4 stack keywords) | engineer data analyst | near-miss | near-miss | exclude-override |
| Sr. Data Engg - Platform | data engineer platform | — | accept | synonym |
| Cloud Engineer | cloud engineer | — | near-miss | fuzzy 100, missing synonym word |
| Data Architect | data | — | near-miss | fuzzy 100, missing synonym words |
| Analytics Manager | analytics | — | near-miss | fuzzy 100, missing synonym word |
| Data Engineer - Sales Analytics | data engineer sales analytics | — | near-miss | exclude+synonym |
| Software Engineer (2 stack keywords) | software engineer | — | near-miss | fuzzy 80 (best synonym: "spark engineer") |
| Software Engineer (3 stack keywords) | software engineer | — | accept | generic+stack |
| Lead Engineer / Developer / Platform Engineer (fewer than 3 keywords) | engineer / developer / platform engineer | — | near-miss | fuzzy 100 |
| Lead Engineer / Developer / Platform Engineer (3+ keywords) | same | — | accept | generic+stack |

"Data Operations Analyst" does not hit the exclude list, because "data analyst" is not a
contiguous phrase in it. It reaches near-miss through the fuzzy extra-words check instead. Bare
generic titles without stack keywords land in near-misses rather than being rejected, because
they score 100 against a synonym. That adds rows to the report. It is the cost of never
dropping a possible match (G2).

Description cost: a description fetch happens only for **new** jobs whose title reached step 2
(without a synonym) or step 5, and whose location is not known to be outside the list. On a
baseline run, matching is skipped, so no descriptions are fetched. For Workday, the same detail
GET supplies description, `posted_at` and location (field names per Q6).

### 7. State files

All state is JSON, written with sorted keys and 2-space indent so commits show readable diffs.

`state/seen.json`:

```json
{
  "Adobe": {
    "fingerprint": "workday|https://adobe.wd5.myworkdayjobs.com/external_experienced|data,etl,analytics,spark,snowflake",
    "baseline_done": true,
    "jobs": {
      "workday:R123456": {"first_seen": "2026-11-27T10:15:00Z", "last_seen": "2026-11-28",
                           "title": "Senior Data Engineer", "url": "...", "decision": "accept", "rule": "synonym"}
    }
  }
}
```

`decision` is one of `accept`, `near_miss`, `reject`, `dropped` (location outside the list) or
`baseline`.

*   **Baseline.** A company needs a baseline when it has no entry, when `baseline_done` is
    false, or when its `fingerprint` (provider + careers_url + Workday search terms) no longer
    matches the config (Q9; whether search terms stay in the fingerprint is author decision D3).
    A baseline merges with existing entries: new ids are added with `decision: "baseline"` and
    `rule: null`, existing entries are kept, then `fingerprint` and `baseline_done` are set. The
    baseline completes only on a successful fetch. A failed first fetch leaves the company
    pending.
*   **Pruning.** Pending author decision D5 (drop pruning and `last_seen`, or keep them). As
    written now: a job missing from successful fetches for 60 days is removed. `last_seen` is a
    date, so it changes at most once a day. Failed fetches and runs while `alerted == "zero"`
    never update `last_seen` and never prune. A pruned job that reappears is treated as new and
    can be pushed again.
*   **Future dashboard.** `seen.json` already holds title, URL, decision and rule for every
    judged job. A later workflow can export the `accept` rows to a `jobs.json` for GitHub Pages
    without changing the run.

`state/health.json`, one entry per company:

```json
{"Adobe": {"last_success": "2026-11-28", "last_attempt": "2026-11-28", "last_job_count": 412,
           "consecutive_failures": 0, "last_error": null, "alerted": null}}
```

`last_success` and `last_attempt` are dates, so they change at most once a day.

`alerted` is `null`, `"failing"` or `"zero"`. An alert is due when a company enters a bad state:
its 3rd consecutive failure, or any successful fetch with 0 jobs (this covers both "0 after
more than 0" and a baseline that finds nothing). It is not sent
again while the company stays in that state. `alerted` is set only after ntfy accepts the alert
push. If the push fails, the next run tries it again. When the company recovers, one
low-priority "recovered" push is sent and `alerted` is cleared. Without that rule, a dead
company would alert every run. The "recovered" push is an addition to the brief.

`state/weekly.json` holds the digest counters and `last_digest_at`:

| Counter | Incremented when |
|---|---|
| `runs` | a non-dry run finishes |
| `companies_checked` | a company fetch is attempted |
| `jobs_seen` | a new job is judged (baseline jobs not counted) |
| `matches` | a job is accepted |
| `near_misses` | a near-miss row is written |
| `failures` | a company fetch fails |

The digest message is one line per counter, for example `runs: 336`. The run sends it when
`last_digest_at` is 7 or more days old. If `last_digest_at` is missing, it is set to now and no
digest is sent. The counters reset only after ntfy accepts the digest. Dry runs change no
counters. This avoids a second workflow or a second cron line.

`reports/near_misses.md` is append-only Markdown with one table row per near-miss: date
(`YYYY-MM-DD`), company, title, location, rule, score, link. Every non-dry run creates the file
with its header row if it does not exist, so `git add reports` always has something to add, even
after a baseline-only run. Each job is judged once (section 1), so a job appears at most once.

### 8. Notifications

All pushes POST JSON to `https://ntfy.sh/` (Q18) with the topic from the `NTFY_TOPIC`
environment variable. The topic is never logged; log lines say `ntfy: sent`.

| Push | title | message | click | priority | tags |
|---|---|---|---|---|---|
| New job | `<job title> - <company>` | `location:`, posted date (or "first seen <date>"), `skills:` (stack keywords found), `requirements:` (up to 240 characters after the first `requirement_headings` match), `rule: <rule> (<score>)` | job URL | 4 (high) | `briefcase` |
| Grouped (>5 for one company) | `<n> new matches - <company>` | one line per job: title, location | company `careers_url` | 4 (high) | `briefcase` |
| Health alert | `Watcher: <company> failing` / `returned 0 jobs` / `recovered` | last error or last count | Actions run URL | 2 (low) | `warning,watcher-health` |
| Weekly digest | `Watcher weekly digest` | counters from `weekly.json` | repo URL | 3 (default) | `bar_chart,watcher-digest` |
| notify-test | `Watcher test` | timestamp | repo URL | 3 | `test_tube` |

For a grouped push, the jobs in it are marked seen when that one push succeeds. No detail calls
are made for jobs in a grouped push, because the grouped message shows no date. If `NTFY_TOPIC`
is missing, `run` fails before fetching anything (except with `--dry-run`). The topic must be at
least 20 random characters: anyone who knows it can read and send messages on public ntfy.sh.

### 9. HTTP behaviour

One shared `httpx.Client`:

*   Timeout 20 s per request. Up to 4 attempts in total (backoff of 2, 4 and 8 s between them)
    on timeouts, connection errors, broken responses, 429 and 5xx. A `Retry-After` given in whole
    seconds and at most 60 s replaces the backoff; any other `Retry-After` is ignored and the
    backoff is used. Other 4xx responses fail at once.
*   At least 1 s between requests to the same host, except Workday pages, which use career-ops'
    250 ms.
*   User-Agent `career-page-watcher/1.0 (+https://github.com/<GITHUB_REPOSITORY>)`, taken from
    the `GITHUB_REPOSITORY` environment variable; without it the `(+...)` part is left out (Q14).
*   robots.txt is read once per host per run, fetched with the same client and parsed with
    `urllib.robotparser` (standard library), and only for HTML fetches: front-end pages, JSON-LD
    pages, sitemaps and Playwright (Q13). Missing or 4xx robots.txt means allowed, and a 5xx or
    unreachable robots.txt means disallowed (RFC 9309). The agent token checked is
    `career-page-watcher`. A disallowed URL counts as a fetch failure with the error "blocked by
    robots.txt", so it shows up in health instead of being skipped silently.
*   Companies run one after another, not in parallel. Run time is unmeasured; the first
    `workflow_dispatch` runs record it (see Non-Functional Requirements, Cost and run time).

### 10. CLI

| Command | What it does | Writes state? | Sends pushes? |
|---|---|---|---|
| `test-match "<title>" [--description FILE] [--location TEXT]` | prints normalized title, decision, rule, score | no | no |
| `check-company <name or url> [--dump DIR]` | section 5 | no | no |
| `run [--dry-run] [--company NAME]` | the full run in section 1; `--company` limits it to one entry and runs it even if `enabled: false`, so VERIFY entries can be tested | yes (not with `--dry-run`) | yes (not with `--dry-run`, which prints them) |
| `notify-test` | sends the test push | no | one |

Whether `test-match`, `check-company` and `notify-test` can be started from `workflow_dispatch`
or only from a local checkout is author decision D4.

### 11. GitHub Actions workflow

`.github/workflows/watch.yml`:

*   `on: schedule` with one cron line, set off the top of the hour: `7,22,37,52 * * * *` for a
    public repo or `7,37 * * * *` for a private one. The line is fixed text, so it is set once
    from the Q1 answer (author decision D6). Also `workflow_dispatch` with inputs `dry_run`
    (boolean) and `company` (string); more inputs depend on D4.
*   `concurrency: {group: watcher, cancel-in-progress: false}`, so a run waits for the one before
    it instead of overlapping. GitHub keeps only one waiting run per group: a newer one replaces
    an older one that has not started.
*   `permissions: contents: write`. Job `timeout-minutes: 10`, and the watcher step itself
    `timeout-minutes: 8`, so the commit step always has time to run.
*   Steps: checkout; setup-python 3.12 with pip cache; `pip install -r requirements.txt`; install
    Playwright and Chromium only if `config/companies.yaml` contains a `provider: playwright`
    entry (enabled or not); `python -m watcher run` with `NTFY_TOPIC` from secrets; then, if
    `state/` or `reports/` changed, commit as `github-actions[bot]` with message
    `state: run <run id>`, then `git pull --rebase` and `git push`. Retry pull and push up to 3
    times.
*   Dispatch inputs reach the shell only through `env:` variables, never as `${{ }}` inside a
    `run:` script, so a company name cannot inject shell commands.
*   If the watcher step fails or times out, the commit step still runs (`if: always()`). The
    runner saves `seen.json` after each successful push and again in a `finally` block, so
    pushes already sent are recorded and not repeated.

State timestamps are dates, so `state/` changes at most about once a day when nothing new
happens. That keeps the repo active (Q17) without about 96 bot commits a day. Config edits from
the phone are rebased onto bot commits without conflict, because the bot only writes `state/`
and `reports/`.

### 12. Tests

*   `tests/fixtures/<provider>/*.json|html`: recorded responses, captured with
    `check-company --dump` for the starting companies, and built from career-ops' documented
    shapes for providers no starting company uses.
*   Adapter tests use `httpx.MockTransport` (part of httpx, no extra dependency). Each covers
    parsing, paging, and "page 2 fails -> adapter raises".
*   `tests/test_match.py`: the full trace table (section 6), plus `intern` vs `internal`, and
    location include/exclude.
*   `tests/test_run.py`, with fake adapters and a fake ntfy: baseline sends nothing; the first
    run creates `reports/near_misses.md` and `state/*.json`; a second run pushes only new
    matches; more than 5 matches gives one grouped push; ntfy failure leaves the job unseen; an
    exception after a push still leaves that job in the saved `seen.json`; a failing company does
    not stop others; the 3rd failure alerts once; 0 jobs after more than 0 alerts once; a
    baseline with 0 jobs alerts; a failed alert push is retried next run; a fingerprint change
    re-baselines; the digest is sent after 7 days; an unknown-location job that matches becomes a
    near-miss when details fail.
*   A socket guard in `tests/conftest.py` fails any test that opens a real network connection.

## Alternatives Considered

### Alternative A: Commit state first, then send pushes

*   **Mechanism**: After matching, write the new jobs to `seen.json`, commit and push to the repo,
    and only then send the ntfy pushes.
*   **Pros**: A job can never be pushed twice.
*   **Cons**: If the run dies after the commit and before or during sending, the job is marked
    seen and its push is never sent. Each run with matches needs a commit in the middle of the
    run, plus the usual one at the end.
*   **Reason for Rejection**: Rejected by author (2026-11-27): a lost push is the silent-miss
    failure this design exists to prevent. A duplicate push costs one extra notification.

### Alternative B: Commit jobs as "pending", send, then commit as "sent"

*   **Mechanism**: Write accepted jobs as `pending` and commit. Send. Mark them `sent` and commit
    again. The next run re-sends anything still `pending`.
*   **Pros**: Nothing is lost, and the window for a duplicate is smaller than in the chosen design.
*   **Cons**: A crash after sending and before the second commit still duplicates. The design
    also needs two commits per run with matches, a third job state, and more test cases.
*   **Reason for Rejection**: Rejected by author (2026-11-27): it still allows duplicates, so it
    does not remove the failure the chosen design accepts. It only narrows it, at the cost of
    more state logic.

### Alternative C: Fix fuzzy accepting "Lead Engineer - Data Analyst" with only one change

`token_set_ratio` scores 100 for that title against "data engineer", so in the brief's order
fuzzy accepted it before exclude ran (section 6, "Why this order").


*   **Mechanism**: Either (1) move the exclude check before the synonym and fuzzy checks and keep
    `token_set_ratio` as it is, or (2) keep the brief's order and only make fuzzy reject titles
    with leftover words.
*   **Pros**: One change instead of two. Fewer real matches pushed down into near-misses.
*   **Cons**: With (1) alone, "Lead Engineer 2 - Enterprise Data Operations Analyst" still scores
    100 against "data engineer" and is accepted, because "data analyst" is not a contiguous
    phrase in it. With (2) alone, an exclude term that sits next to accepted words depends on
    fuzzy happening to fail first.
*   **Reason for Rejection**: Rejected by author (2026-11-27): the brief's test table needs both
    near-miss cases to come out as near-misses. Only the combination produces that (traced in
    Technical Plan, section 6).

### Alternative D: Build on career-ops instead of a new tool

*   **Mechanism**: Fork or depend on career-ops (MIT, 55+ provider modules, Node.js) and add the
    ntfy push and GitHub Actions schedule around it.
*   **Pros**: Most adapters already exist.
*   **Cons**: A different language (Node.js) from the brief's Python 3.12 requirement. A large
    codebase whose failure handling is the problem being solved. Its jobs went missing silently,
    and changing that means reworking its core, not adding to it.
*   **Reason for Rejection**: Rejected by author (brief, "Fetching" section: "do not depend on
    that repo"), because
    it missed jobs without any signal. The design still reads its provider modules for endpoint,
    paging and URL details, and credits them in each adapter.

### Alternative E: Fall through to the generic fallbacks automatically on every run

*   **Mechanism**: If a company's main adapter fails or returns nothing, `run` tries JSON-LD,
    then the sitemap, then Playwright, and uses the first one that returns jobs.
*   **Pros**: A company keeps producing jobs even when its main source breaks.
*   **Cons**: A broken main source is hidden, because health shows success from the fallback.
    Job ids change between sources (Workday req id vs page URL), so the switch makes every
    current job look new and pushes them all. Playwright would have to be installed on every
    run just in case.
*   **Reason for Rejection**: Rejected by the author (2026-11-28) on the drafter's
    recommendation: it trades a loud failure for a silent one plus a burst of duplicate pushes.
    `check-company` still tries the fallbacks in the order JSON-LD, sitemap, Playwright, so
    switching a company to one is a deliberate one-line config change.

### Alternative F: Fetch every Workday job, with no search terms

*   **Mechanism**: Page through each Workday tenant's whole board every run and filter locally.
*   **Pros**: The `generic+stack` rule works for Workday companies too. No risk that a search
    term misses a title. Q15 stops mattering.
*   **Cons**: Large tenants have thousands of jobs at 20 per page, so 100 or more requests per
    tenant per run, every 15 minutes. That raises the risk of Workday's burst rate limiting
    (recorded in career-ops) and lengthens runs, which costs minutes on a private repo. Some
    tenants stop paging at offset 2,000, so the full board cannot be read anyway without
    facet-splitting.
*   **Reason for Rejection**: Rejected by the author (2026-11-28) on the drafter's
    recommendation: request volume and the 2,000-row cap outweigh `generic+stack` coverage on
    Workday. Revisit if near-misses or missed jobs show generic Workday titles matter.

### Alternative G: Filter Workday to India with location facets

*   **Mechanism**: Send Workday's `appliedFacets` with the India location facet, so the server
    returns only India jobs.
*   **Pros**: Fewer pages per run, and no local location parsing for Workday.
*   **Cons**: Facet IDs are opaque and differ per tenant, so each company needs a manual lookup
    and a config value that breaks silently if the tenant renumbers its facets.
*   **Reason for Rejection**: Rejected by author (brief, "Fetching" section, Workday item: "facet
    IDs differ per tenant, don't hardcode them"). The design filters by location text locally
    instead.

## Risks & Mitigations

| Risk | Mitigation or status | How it is detected | Ref |
|---|---|---|---|
| The watcher itself stops running (schedule disabled, setup step fails, every run times out) | Pending author decision D2. Current text: accepted risk; GitHub emails on failed runs and warns before disabling a schedule; the weekly digest is the backstop | Failure email within hours if runs fail; a missing digest within 7 days if runs never start | D2, Q17 |
| GitHub starts scheduled runs late | Cron minutes off the hour; G1 is a target only | Verification step 5 measures it | Q2 |
| Private-repo Actions minutes exceed the free tier | Measure run time on the first dispatch runs; 30-minute schedule on private | Actions usage page | Q1 |
| Public repo exposes the company list and seen jobs | Author chooses visibility | — | Q1, D6 |
| Workday blocks the honest User-Agent | Build step 3 stops and asks the author | `check-company` errors | Q14 |
| ntfy.sh rate limits, or the phone is offline longer than ntfy keeps messages | 429 retry; unsent pushes stay unseen and retry next run | Not detected for the offline case | Q12 |
| A site change leaves a shrunken but non-zero job list | Accepted: only 0 jobs and fetch failures alert | Not detected | — |
| Generic Workday titles never fetched | Accepted (Alternative F) | Near-miss report shows no generic Workday rows | Alt F |
| Duplicate push after a crash between send and save | `seen.json` saved after each push; accepted cost for the remaining window | The author sees the same push twice | G3 |
| A re-baseline silences a real new job posted in the same run | Pending author decision D3 | Not detected | Q9, D3 |

## Non-Functional Requirements

*   **Secrets and privacy.** `NTFY_TOPIC` is the only secret. Anyone who knows the topic name can
    read and send messages on public ntfy.sh, so it must be at least 20 random characters, and it
    is never printed (the workflow passes it through `env:` only). On a public repo, the company
    list, near-miss report and seen jobs are public (Q1).
*   **Cost and run time.** Unknown until measured (Q1). The first `workflow_dispatch` runs record
    the job duration from the Actions UI. If a private-repo run takes more than about 1 minute
    of billed time, 30-minute runs exceed the free 2,000 minutes a month.
*   **Load on the sites.** About 5 companies x 1-10 requests per run, at least 1 s apart per host
    (250 ms for Workday pages). Descriptions are fetched only for new jobs that need one.
*   **Rollout.** The first scheduled run is a baseline for every company and sends no job pushes.
    `notify-test` and a `workflow_dispatch` dry run come first. Disabling a company is
    `enabled: false`. Stopping everything is disabling the workflow in the Actions tab.
*   **Rollback.** State files are in git. Reverting a bad state commit restores the earlier seen
    set. That can repeat pushes for jobs seen since, which is preferred over losing them.

## Additional Resources

*   [The author's brief](career-page-watcher.brief.md): verbatim, plus the decisions made in chat.
    The author kept this design's version of six points where it differs from the brief
    (2026-11-28):
    1.  The location check runs first.
    2.  Workday is searched with a separate `workday_search_terms` list.
    3.  Descriptions are fetched on demand for the exclude and generic rules.
    4.  Phenom is read through `/widgets`, not the page's embedded JSON.
    5.  There is no automatic fallback fall-through.
    6.  A push opens the public job page, not the apply URL.
*   [career-ops](https://github.com/career-ops-hq/career-ops) (formerly santifer/career-ops),
    MIT, `providers/` read on 2026-11-27: `workday.mjs`, `greenhouse.mjs`, `lever.mjs`,
    `ashby.mjs`, `jibeapply.mjs`, `smartrecruiters.mjs`, `darwinbox.mjs`, `keka.mjs`,
    `oraclecloud.mjs`, `successfactors.mjs`, `phenom.mjs`, `sitemap.mjs`.
*   [Greenhouse Job Board API](https://developers.greenhouse.io/job-board.html), as cited inside
    career-ops' `greenhouse.mjs`. Not read directly.
*   Review reports for this design: `consolidated_review_report.md` and
    `goldfish_review_report.md` at the repo root.

## Future Improvements

*   **GitHub Pages dashboard.** A second workflow exports `accept` rows from `state/seen.json`
    to `jobs.json` and publishes a static page that reads it. No change to the run is needed.
    On a private repo, Pages may need a paid plan, and on a public repo the page is public.
*   **Full Workday crawl for `generic+stack`** (Alternative F), if near-misses show that generic
    Workday titles matter.
*   **Re-judge live jobs after a `roles.yaml` change**, so a near-miss that prompted a new synonym
    is pushed. Needs a roles fingerprint and stored locations.
*   **Description-based matching for every job**, if the title rules miss too much. This costs one
    detail request per new job on providers without inline descriptions.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

### Inputs fixed before coding

*   **Cron line:** `7,37 * * * *` unless the author answers Q1 with "public" (D6). In that case
    it is `7,22,37,52 * * * *`. This is the only value fixed before coding that depends on an
    open question.
*   **Author decisions D1-D5** (in `goldfish_review_report.md`) change the file list or the state
    format. They must be answered before build step 1.
*   **Open questions settled during the build:** build step 3 settles Q3-Q6, Q10 and Q14-Q16
    with `check-company`. Two results stop the build and go back to the author: Workday blocking
    the honest User-Agent (Q14), and the Jibe endpoint not working for PepsiCo (Q3).
*   **Open questions with a default until answered:** Q8 (thresholds in `config/roles.yaml`), Q11
    (digest 7 days after the last one), Q12 (normal 429 retry), Q13 (robots.txt for HTML only).
*   **Open questions measured after launch:** Q2 (schedule delay) and Q17 (repo activity).
*   **Python package layout:** a top-level `watcher/` package run with `python -m watcher`. No
    `pyproject.toml` and no install step: GitHub Actions and local runs both work from the
    repo root.

### Build order

Each step ends with `python -m pytest -q` passing.

1.  `requirements*.txt`, `pytest.ini`, `tests/conftest.py`, `watcher/models.py`,
    `watcher/http.py`, `watcher/providers/__init__.py` (empty registry), `watcher/config.py`,
    `watcher/match.py`, `config/roles.yaml`, `config/companies.yaml`, and their tests.
    `test-match` works at the end of this step. Config validation reads provider names from the
    registry, so until step 2 the config tests use a registry patched with the four starting
    names.
2.  Adapters for the starting companies (`greenhouse`, `workday`, `jibe`, `phenom`), their
    registry entries and `watcher/discover.py`, tested with hand-built fixtures.
    `check-company` works at the end of this step.
3.  **Build step 3, resolve every VERIFY:** run `check-company` for each of the 5 starting
    companies. Fix `config/companies.yaml` (Chevron's site, Mastercard's provider), record the
    answers to Q3-Q6, Q10 and Q14-Q16 in this doc, and replace the step 2 fixtures with `--dump`
    captures. If Workday blocks the honest User-Agent (Q14), or the Jibe endpoint does not work
    for PepsiCo (Q3), stop and ask the author before continuing.
4.  The remaining adapters (the set depends on D1), from career-ops' documented shapes, with
    hand-built fixtures and registry entries.
5.  `watcher/state.py`, `watcher/notify.py`, `watcher/runner.py`, and the `run` and `notify-test`
    commands, with their tests.
6.  Workflows, README and `.gitignore`. `notify-test` (Q18), then a `workflow_dispatch` dry run,
    then the first real run (baseline).

### Target Files to Create/Modify

#### 1. `requirements.txt` (Create)

*   **Type / Scope**: Runtime dependencies.
*   **Proposed Changes**: `httpx`, `pyyaml`, `rapidfuzz`, each pinned to an exact version (`==`)
    chosen at build step 1. Exact pins matter here because the matcher depends on exact
    rapidfuzz score cutoffs. No HTML parser package: JSON-LD, sitemap and fragment parsing use
    the standard library (`json`, `re`, `html`, `xml.etree.ElementTree` with the sitemap
    namespace `http://www.sitemaps.org/schemas/sitemap/0.9`). Playwright is not listed. The
    workflow installs it only when `config/companies.yaml` contains a `provider: playwright`
    entry (file 30).

#### 2. `requirements-dev.txt` and `pytest.ini` (Create)

*   **Type / Scope**: Test dependencies and pytest configuration.
*   **Proposed Changes**: `requirements-dev.txt`: `-r requirements.txt` and `pytest` (exact pin).
    `pytest.ini`: `[pytest]` with `pythonpath = .` and `testpaths = tests`, so a bare `pytest`
    can `import watcher`.

#### 3. `watcher/__init__.py` (Create)

*   **Type / Scope**: Package marker.
*   **Proposed Changes**: `__version__ = "1.0"`, used in the User-Agent.

#### 4. `watcher/__main__.py` (Create)

*   **Type / Scope**: CLI entry point (argparse, standard library).
*   **Proposed Changes**: Four subcommands, as in Technical Plan section 10.
    *   `test-match TITLE [--description FILE] [--location TEXT]`: loads `roles.yaml` and prints
        `normalized`, `decision`, `rule`, `score`. Without `--location`, the location step is
        skipped.
    *   `check-company TARGET [--dump DIR]`: calls `discover.check(target, dump_dir)`.
    *   `run [--dry-run] [--company NAME]`: calls `runner.run(dry_run, company)`. `--company`
        also runs a disabled entry. Exit code 0 if the run finished, even when some companies
        failed (failures are in health). Exit code 1 only for config errors or a missing
        `NTFY_TOPIC` without `--dry-run`.
    *   `notify-test`: sends the test push. Exit 1 if ntfy does not answer 2xx.
    *   Logging uses the standard `logging` module with logger name `watcher`, level INFO, one
        line per event.

#### 5. `watcher/models.py` (Create)

*   **Type / Scope**: Data classes.
*   **Proposed Changes**:
    *   `Job` (frozen dataclass): fields as in Technical Plan section 3, plus
        `native: dict = field(default_factory=dict, compare=False, hash=False)`, which holds what
        the adapter needs for later detail calls (for Workday: `origin`, `tenant`, `site`,
        `externalPath`). Not saved to state. Updated copies are made with `dataclasses.replace`.
    *   `Details(description: str | None, posted_at: date | None, location: str | None)`.
    *   `Decision(result: Literal["accept","near_miss","reject"], rule: str, score: int,
        normalized: str)`. Rule names and scores as in the section 6 outcome table.
    *   `Company(name, provider=None, careers_url=None, front_end=None, enabled=True,
        selectors: dict = field(default_factory=dict))`.
    *   `RunSummary(companies_ok: int, companies_failed: int, new_jobs: int, accepted: int,
        near_misses: int, pushes_sent: int, pushes_failed: int)`, returned by `runner.run` and
        printed at the end of the run log.
    *   `FetchError(Exception)`: raised by adapters and `Http` for expected failures (HTTP,
        parse, unsupported URL, truncation), carrying a short message for `health.last_error`.
        Other exceptions are caught by the runner too (file 27).

#### 6. `watcher/config.py` (Create)

*   **Type / Scope**: YAML loading and validation.
*   **Proposed Changes**:
    *   `load_companies(path="config/companies.yaml") -> list[Company]`, using `yaml.safe_load`.
    *   `load_roles(path="config/roles.yaml") -> Roles`. `Roles` is a dataclass with the keys
        shown in Technical Plan section 2. Every phrase list is pre-normalized with
        `match.normalize_text` plus the abbreviation map (no level-token removal).
    *   Validation, raising `ConfigError` with the file name, entry and failing key: `name`
        present on every entry; on **enabled** entries only, `provider` in `providers.PROVIDERS`
        and `careers_url` starting with `https://`; `selectors.url_pattern` present for
        `provider: sitemap`; names unique (case-insensitive); thresholds integers 0-100 with
        `review_threshold <= threshold`; `*_min_keywords >= 1`; all lists of strings.
    *   `fingerprint(company, roles) -> str`: `provider|careers_url` plus
        `|` + comma-joined `workday_search_terms` for Workday companies only. (If author decision
        D3 removes the search terms, this becomes `provider|careers_url` for every company.)

#### 7. `watcher/http.py` (Create)

*   **Type / Scope**: Shared HTTP client (Technical Plan section 9).
*   **Proposed Changes**:
    *   `class Http(transport=None, sleep=time.sleep, clock=time.monotonic, dump_dir=None)`
        wrapping one `httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": UA},
        transport=transport)`. UA as in Technical Plan section 9, from `GITHUB_REPOSITORY`.
    *   `get_json(url, **kw)`, `post_json(url, body, **kw)`, `get_text(url, *, html=False, **kw)`.
        `html=True` checks robots.txt first and raises `FetchError("blocked by robots.txt")` if
        the URL is disallowed.
    *   Retry loop: at most 4 attempts in total, retrying on `httpx.TimeoutException`,
        `httpx.ConnectError`, `httpx.RemoteProtocolError`, 429 and 5xx. Waits 2, 4, 8 s; an
        integer `Retry-After` of at most 60 s replaces the wait, and any other value is ignored.
        Other non-2xx statuses raise `FetchError(f"HTTP {status} {url}")` with no retry. JSON
        decode errors raise `FetchError`.
    *   Per-host spacing: before each request, sleep until `min_interval` has passed since the
        last request to that host, measured with `clock` (1.0 s by default; callers may pass
        `min_interval=0.25`).
    *   robots.txt cache, one parser per host per run: robots.txt is fetched with this client
        and passed to `RobotFileParser.parse(text.splitlines())`. 2xx: parse it. 4xx: allow all.
        5xx or unreachable: disallow all (RFC 9309). `can_fetch("career-page-watcher", url)`.
    *   `dump_dir`: when set, an httpx response event hook calls `response.read()` and writes
        each body to `dump_dir/<n>-<host>.json` or `.html`, chosen from the Content-Type.

#### 8. `watcher/match.py` (Create)

*   **Type / Scope**: Title and location matching (Technical Plan section 6).
*   **Proposed Changes**:
    *   `normalize_text(s) -> str`: lowercase, replace every character that is not a letter,
        digit or space with a space, collapse spaces.
    *   `normalize_title(title, roles) -> str`: `normalize_text`; then `sde 2` style pairs
        collapse to `sde2` (regex `\bsde (\d)\b` -> `sde\1`), so they match `level_tokens`; then
        map each word through `roles.abbreviations`; then drop words in `roles.level_tokens`.
    *   `has_phrase(text, phrase) -> bool`: `re.search(rf"\b{re.escape(phrase)}\b", text)`.
    *   `stack_count(description, roles) -> int`: number of distinct `stack_keywords` found with
        `has_phrase` in `normalize_text(strip_html(description))`. `None` counts as 0.
    *   `location_ok(location, roles) -> bool`: `has_phrase(normalize_text(location), entry)` for
        any include entry.
    *   `match(title, get_description, roles) -> Decision`: rules 1-6 of section 6 in that order,
        with the word-set equality checks for fuzzy and generic titles, and scores as in the
        outcome table. The `get_description` result is cached, so it is called at most once. The
        location check is done by the runner, so `test-match` can skip it.
    *   `strip_html(s)`: `html.unescape`, then remove `<...>` tags with a regex. It is shared with
        adapters.

#### 9. `watcher/providers/__init__.py` (Create)

*   **Type / Scope**: Adapter registry.
*   **Proposed Changes**: `PROVIDERS: dict[str, module]` mapping provider names to their modules.
    It starts empty in build step 1, and each build step adds the modules it creates (all 14
    names in section 4 if D1 is "build"; 9 if D1 is "defer"). Each module follows the section 4
    contract: `fetch(company, http, roles) -> list[Job]`, and optionally
    `fetch_details(job, http) -> Details`.

#### 10. `watcher/providers/greenhouse.py` (Create)

*   **Type / Scope**: Adapter.
*   **Proposed Changes**: Token = first path segment of `careers_url` on `boards.greenhouse.io` or
    `job-boards.greenhouse.io`. One GET of `boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true`.
    Map each `jobs[]` item: `id`, `title`, `location.name` (plus `offices[].name` if present,
    joined with "; "), `absolute_url`, `posted_at` from `first_published`, else `updated_at`,
    else `None` (confirm in build step 3; a missing field does not block the build), and
    `description = strip_html(content)`. No `fetch_details`.

#### 11. `watcher/providers/workday.py` (Create)

*   **Type / Scope**: Adapter.
*   **Proposed Changes**:
    *   Parse `careers_url` `https://{tenant}.{wdN}.myworkdayjobs.com[/{locale}]/{site}`: tenant =
        first host label, site = last path segment, locale ignored. If it does not parse, raise
        `FetchError` (this catches Chevron's bare host until build step 3 fixes it).
    *   For each term in `roles.workday_search_terms`: POST
        `{origin}/wday/cxs/{tenant}/{site}/jobs` with
        `{"appliedFacets": {}, "limit": 20, "offset": n, "searchText": term}`,
        `min_interval=0.25`. Read `total` from the `offset=0` response only (later pages may
        report 0; unverified). Advance `offset` by 20 until `offset >= total` or the page is
        empty. If `total >= 2000`, or 100 pages are reached, raise
        `FetchError("truncated at <n>; narrow workday_search_terms")`.
    *   Native id = the text after the last `_` in the last segment of `externalPath` (the req
        token, for example `R123456`; shape unverified, checked in build step 3). If that does
        not parse, use the whole `externalPath`. `Job.id = "workday:" + native id`; passes are
        merged by this id. URL = `{origin}/{site}{externalPath}`. location = `locationsText`,
        with `location_known = False` if it matches `^\d+ Locations$` or is empty.
        `posted_at = None` (the relative `postedOn` label is ignored; `fetch_details` supplies
        the date).
    *   `fetch_details(job, http)`: GET `{origin}/wday/cxs/{tenant}/{site}{externalPath}` (from
        `job.native`). Read `jobPostingInfo.startDate` (ISO date only), the description field
        and the location fields (names confirmed in build step 3, Q6 and Q10). A field that is
        not found is `None`: a missing description means the exclude-override and generic+stack
        rules see 0 keywords. That does not block the build, but it is recorded in Q6.
    *   The runner calls `fetch_details` only for new jobs that need a description or a
        location, or for accepted jobs sent as single pushes (to get `posted_at`).

#### 12. `watcher/providers/jibe.py` (Create)

*   **Type / Scope**: Adapter.
*   **Proposed Changes**: API URL = `careers_url` with `/api` put in front of its path
    (`https://pepsico.jibeapply.com/jobs` -> `.../api/jobs`). GET with `page=1..` and
    `limit=100`. Stop when collected count >= `totalCount`, or a page is empty, or 50 pages.
    Each `jobs[].data`: id = `slug` or `req_id`, `title`, location = `full_location` or
    `city, country`, url = `{origin}/jobs/{slug}`, `posted_at` from the field found in build
    step 3 (Q16), or `None`. A 50-page cap raises `FetchError("truncated at 50 pages")`. If
    build step 3 finds the endpoint does not work for PepsiCo, stop and update this doc before
    writing more. No `fetch_details`.

#### 13. `watcher/providers/phenom.py` (Create)

*   **Type / Scope**: Adapter (used for Mastercard if build step 3 finds no Workday host).
*   **Proposed Changes**: POST `{origin}/widgets` with `{"lang": sel.lang or "en_global",
    "country": sel.country or "global", "ddoKey": "refineSearch", "pageName": "search-results",
    "siteType": "external", "jobs": true, "counts": true, "from": n, "size": 100, "keywords": "",
    "selected_fields": {}}`. Page by `from` until `refineSearch.totalHits`. Map
    `refineSearch.data.jobs[]` (path unverified, confirmed in build step 3): `jobId`, `title`,
    `location` (or `city, state, country`), `postedDate`.
    URL = `{origin}/{sel.url_prefix or "global/en"}/job/{jobId}`. `lang`, `country` and
    `url_prefix` come from the company's `selectors`. `check-company` reads them from the page's
    `phApp` JSON and prints them.

#### 14-23. Remaining adapters (Create)

`watcher/providers/lever.py`, `ashby.py`, `smartrecruiters.py`, `darwinbox.py`, `keka.py`,
`oraclecloud.py`, `successfactors.py`, `jsonld.py`, `sitemap.py`, `playwright_adapter.py`.

*   **Type / Scope**: Adapters, one per file. If author decision D1 is "defer", the
    `smartrecruiters`, `darwinbox`, `keka`, `oraclecloud` and `successfactors` entries below are
    not built and move to Future Improvements; the others are built.
*   **Proposed Changes**: Requests, paging, ids, URLs and dates as in Technical Plan section 4.
    Every page cap raises `FetchError("truncated ...")` instead of returning a partial list.
    Specifics that the table leaves open:
    *   `lever`: company = first path segment of `jobs.lever.co/{company}`. location =
        `categories.location` plus `categories.allLocations`. `description = descriptionPlain`
        if present.
    *   `ashby`: org = first path segment of `jobs.ashbyhq.com/{org}`. location = `location`
        plus `secondaryLocations[].location`. `description = descriptionPlain` if present.
    *   `smartrecruiters`: slug = first path segment. location = `location.fullLocation`, or
        city/region/country joined, plus ", Remote" if `location.remote`. `limit=100`, stop at
        `totalFound` or 100 pages.
    *   `darwinbox`: `careers_url` must be `https://{tenant}.darwinbox.(in|com)/ms/candidatev2/{companyId}/careers/allJobs`.
        Otherwise `FetchError` with that pattern in the message (pattern taken from career-ops).
    *   `keka`: the board UUID is read from `/ats/documents/{uuid}/careerportal/` in the
        `/careers` page HTML. If it is not found, `FetchError("keka: board id not found")`.
    *   `oraclecloud`: host, `lang` and `siteNumber` come from
        `https://{host}/hcmUI/CandidateExperience/{lang}/sites/{site}/...`. Page size 25. Send
        `limit` and `offset` both inside `finder` and as top-level parameters (career-ops: some
        tenants honor only one). Jobs are in `items[0].requisitionList`. Stop at
        `items[0].TotalJobsCount` or an empty list (unverified; check career-ops'
        `oraclecloud.mjs`, including whether `expand` or `onlyData=true` is needed, before
        coding). Field names `Id`, `Title`, `PostedDate` and `PrimaryLocation` come from
        career-ops.
    *   `successfactors`: try RMK tiles first. If the first page has zero tiles, use CSB with
        locale `selectors.locale` or `en_US`. Discovering locales from the language switcher
        (career-ops does this) is skipped; a comment in the code names the limit.
    *   `jsonld`: GET `careers_url` with `html=True`. Parse every
        `<script type="application/ld+json">` block with `json.loads`. Accept a top-level object,
        a list, or `@graph`, and keep items with `@type == "JobPosting"`.
    *   `sitemap`: GET `selectors.sitemap` or `{origin}/sitemap.xml` with `html=True`, follow
        `<sitemapindex>` one level, and keep `<loc>` values matching the regex
        `selectors.url_pattern` (required). `fetch` returns Jobs with title = last URL path
        segment, de-slugged, and `location_known = False`. `fetch_details` GETs the page and
        reads its JSON-LD for the real location, date and description. The runner treats these
        jobs like any other unknown-location job (section 6); there is no sitemap special case.
    *   `playwright_adapter`: imports `playwright.sync_api` inside `fetch`, so the package loads
        without it. If it is missing: `FetchError("playwright not installed")`. Checks
        robots.txt with `http`, launches headless Chromium, `goto(careers_url, wait_until="networkidle")`,
        and reads `selectors.item`, then within each item `title`, `link` (href) and `location`.
        Follows `selectors.next` up to 10 pages; reaching the 10th page with a `next` link still
        present raises `FetchError("truncated at 10 pages")`. id = `playwright:` + link URL.

#### 24. `watcher/discover.py` (Create)

*   **Type / Scope**: `check-company` (Technical Plan section 5).
*   **Proposed Changes**:
    *   `PATTERNS: list[(provider, regex)]`, one regex per provider URL shape in section 5, step 1.
        Each regex captures the canonical `careers_url`.
    *   `check(target, dump_dir=None)`: resolve a name through `companies.yaml`, or use the URL.
        Run step 1, then step 2 (`get_text(html=True)` and the same regexes over the HTML, plus
        `phApp`/`/widgets` for Phenom and the `JobPosting` JSON-LD check), then the fallback
        reports in section 5, step 3. Print the provider and a YAML entry. Run the adapter, then
        print the job count, the first 5 titles, and for each of those: whether `location_ok`
        passes, and the `match` decision and rule. Description fetches are allowed here, since
        this is a manual command.
    *   `--dump DIR` (default `dumps/`): passed as `Http(dump_dir=...)`. The files are renamed by
        hand when copied into `tests/fixtures/` (file 35).

#### 25. `watcher/state.py` (Create)

*   **Type / Scope**: State file I/O (Technical Plan section 7).
*   **Proposed Changes**:
    *   `load(path) -> dict` (missing file -> `{}`), and `save(path, data)`: write
        `json.dumps(data, indent=2, sort_keys=True)` to `path + ".tmp"`, then `os.replace`, so a
        killed run cannot leave a half-written file.
    *   `Seen` helper: `needs_baseline(company, fp)`, `baseline(company, fp, jobs, now)` (merges,
        as in section 7), `is_new(company, job_id)`, `mark(company, job, decision, rule, now)`
        (decision one of the section 7 values), and, unless author decision D5 drops them,
        `touch(company, ids, today)` (sets the `last_seen` date) and
        `prune(company, today, days=60)` (skipped while `alerted == "zero"`).
    *   `Health` helper: `success(company, count, today) -> alert | None` and
        `failure(company, error, today) -> alert | None`, applying the `alerted` rules in
        section 7, and `confirm(company, alert)`, which sets `alerted` once the runner's push of
        that alert returned True. An "alert" is a small dict the runner turns into a push.
    *   `Weekly` helper: `add(**counters)` with the counters in section 7, `due(now) -> bool` (7
        days since `last_digest_at`; if that is missing, set it to `now` and return False), and
        `reset(now)`, called only after the digest push returned True.

#### 26. `watcher/notify.py` (Create)

*   **Type / Scope**: ntfy client (Technical Plan section 8).
*   **Proposed Changes**: `send(http, topic, title, message, click=None, priority=3, tags=()) -> bool`
    POSTs `{"topic", "title", "message", "click", "priority", "tags"}` to `https://ntfy.sh/`.
    It returns True on 2xx and False on any `FetchError` (logged without the topic). Builders:
    `job_push(job, decision)`, `group_push(company, jobs)` (first 20 lines plus "...and N more"),
    `health_push(alert, run_url)`, `digest_push(weekly)`, `test_push()`. `run_url` comes from
    `GITHUB_SERVER_URL/GITHUB_REPOSITORY/actions/runs/GITHUB_RUN_ID` when those are set. The
    "repo URL" for the digest and test push is `GITHUB_SERVER_URL/GITHUB_REPOSITORY`, or no
    `click` when run without them.

#### 27. `watcher/runner.py` (Create)

*   **Type / Scope**: The run (Technical Plan section 1).
*   **Proposed Changes**: `run(dry_run=False, only=None, now=None, http=None, send=notify.send) -> RunSummary`.
    Steps, in order:
    1.  Load config (errors propagate), state files and `NTFY_TOPIC` (required unless `dry_run`).
    2.  For each enabled company (or `only`, even if disabled): `weekly.add(companies_checked=1)`;
        `try: jobs = PROVIDERS[p].fetch(company, http, roles)`, `except FetchError` (and any
        other `Exception`, logged with a traceback) -> `health.failure`,
        `weekly.add(failures=1)`, `continue`. Then `health.success(...)`.
    3.  If `seen.needs_baseline`: `seen.baseline(...)`, `continue`.
    4.  `seen.touch` all fetched ids (unless D5 drops it). For each new job
        (`weekly.add(jobs_seen=1)`):
        *   location known and not `location_ok` -> `seen.mark(..., "dropped", "location")`;
        *   else `match(...)`, with `get_description` calling `fetch_details` lazily;
        *   location unknown and the result is accept or near_miss -> `fetch_details` for the
            location; outside the list -> `dropped`; unresolved -> near_miss with rule
            `location-unknown`;
        *   `reject`/`near_miss` -> `seen.mark` now, near-misses are added to the report list
            (`weekly.add(near_misses=1)`); `accept` -> outbox, not marked yet
            (`weekly.add(matches=1)`).
    5.  `seen.prune(company, today)` (unless D5 drops it).
    6.  `try:` send the outbox per company (1-5 single pushes, more than 5 one grouped push).
        For each push that returned True, `seen.mark` its jobs and save `seen.json` to disk
        right away. Before a single push of a Workday job, call `fetch_details` for `posted_at`
        (a failure leaves it as "first seen"). No detail calls for grouped pushes.
    7.  Send health alerts, calling `health.confirm` for each push that returned True. If
        `weekly.due`, send the digest and call `weekly.reset` only if it returned True.
    8.  `finally:` unless `dry_run`, create `reports/near_misses.md` with its header row if it
        is missing, append the near-miss rows, `weekly.add(runs=1)`, and save the three state
        files. In `dry_run`, print every push instead of sending, log "would baseline <company>"
        for each baseline, and write nothing.
    *   `now`, `http` and `send` are parameters, so tests run without the network or a clock.
        Returns a `RunSummary` (file 5).

#### 28. `config/companies.yaml` (Create)

*   **Type / Scope**: Starting config.
*   **Proposed Changes**: The 5 company entries from the brief's "Starting config" section
    (`career-page-watcher.brief.md`), with `enabled: true` for Adobe and Airbnb. PepsiCo,
    Chevron and Mastercard start with `enabled: false` and a `# VERIFY` comment until build step
    3 confirms them. Mastercard has only `name`, `front_end` and `enabled: false`, which passes
    validation because disabled entries need only `name` (file 6). A disabled entry cannot raise
    false health alerts.

#### 29. `config/roles.yaml` (Create)

*   **Type / Scope**: Starting config.
*   **Proposed Changes**: Exactly the YAML in Technical Plan section 2, with a comment above each
    key saying what it does and that it can be edited from the GitHub UI.

#### 30. `.github/workflows/watch.yml` (Create)

*   **Type / Scope**: Scheduled workflow (Technical Plan section 11).
*   **Proposed Changes**: Triggers, concurrency, permissions and timeout as in section 11.
    Steps:
    1.  `actions/checkout@v4`.
    2.  `actions/setup-python@v5` with `python-version: "3.12"`, `cache: pip`.
    3.  `pip install -r requirements.txt`.
    4.  If `grep -Eq '^\s*-?\s*provider:\s*playwright' config/companies.yaml`, run
        `pip install playwright && python -m playwright install --with-deps chromium`. This
        grep ignores `enabled: false`, and the YAML comment above the step says so.
    5.  `timeout-minutes: 8`. `env: NTFY_TOPIC: ${{ secrets.NTFY_TOPIC }}`,
        `DRY_RUN: ${{ inputs.dry_run }}`, `COMPANY: ${{ inputs.company }}`. The script builds an
        argument array from `$DRY_RUN` and `$COMPANY` (adding `--dry-run` and `--company "$COMPANY"`
        only when set) and runs `python -m watcher run "${args[@]}"`. Inputs are never written
        as `${{ }}` inside the script. Further dispatch commands depend on author decision D4.
    6.  `if: always() && !inputs.dry_run`: set the bot name `github-actions[bot]` and email
        `41898282+github-actions[bot]@users.noreply.github.com`, `git add state reports`,
        commit only if something is staged, then up to 3 tries of `git pull --rebase && git push`,
        5 s apart.

#### 31. `.github/workflows/test.yml` (Create)

*   **Type / Scope**: CI.
*   **Proposed Changes**: On `push` and `pull_request` touching `watcher/**`, `tests/**`,
    `config/**` or `requirements*.txt`: set up Python 3.12, install `requirements-dev.txt`, and run
    `python -m pytest -q`. The watcher never runs on the laptop (the brief's hard requirement
    1), so CI is the one place tests are guaranteed to run. `tests/test_config.py` loads the real
    `config/*.yaml`, so a bad edit made from the phone fails this check on that push.

#### 32. `tests/conftest.py` (Create)

*   **Type / Scope**: Test setup.
*   **Proposed Changes**: An autouse fixture that monkeypatches `socket.socket.connect` to raise,
    so no test can reach the network. Helpers `load_fixture(provider, name)`;
    `mock_http(routes: dict[(method, url_prefix)] -> list[response])` built on
    `httpx.MockTransport`, where each route returns its responses in order (so paging POSTs to
    the same URL get page 1, then page 2) and fails the test when it runs out; `fake_send`
    (records pushes, can be set to fail); a fixed `now`; and a fake `clock` and `sleep` for
    `Http`.

#### 33. `tests/test_match.py` (Create)

*   **Type / Scope**: Unit tests.
*   **Proposed Changes**: Parametrized over every row of the trace table in Technical Plan
    section 6, using the real `config/roles.yaml` and checking decision, rule and score. The
    "Lead Engineer - Data Analyst" case gets a description with 4 stack keywords; "Data
    Scientist" gets one with none. Also: `intern` does not match "Internal Tools Engineer";
    "Engineer - Platform" is treated as generic; a synonym written as "data engineering" in a
    test roles file matches "Data Engineer"; location "Bengaluru, Karnataka, India" passes and
    "Singapore" does not; `get_description` is called at most once.

#### 34. `tests/test_providers.py` (Create)

*   **Type / Scope**: Adapter tests.
*   **Proposed Changes**: For each provider, a test that feeds its fixtures through `mock_http` and
    checks the job count, the first job's id, title, location, url and posted_at, and paging (the
    fixture set has at least 2 pages wherever the provider pages). For each paging provider, a
    test where page 2 returns 500 and the adapter raises `FetchError`. Workday-specific tests:
    passes merged by req-token id; `total >= 2000` raises `FetchError`; page 2 reporting
    `total: 0` does not stop paging; "2 Locations" sets `location_known = False`; detail fields
    parsed. Workday detail responses and the Jibe page responses come from the `--dump` files.

#### 35. `tests/fixtures/<provider>/` (Create)

*   **Type / Scope**: Recorded responses.
*   **Proposed Changes**:
    *   Recorded in build step 3 (hand-built stand-ins with the same names in build step 2):
        `greenhouse/airbnb.json`; `workday/adobe-page1.json`, `workday/adobe-page2.json`,
        `workday/adobe-detail.json`; `jibe/pepsico-page1.json`, `jibe/pepsico-page2.json`;
        `phenom/mastercard-page1.json`, `phenom/mastercard-page2.json` (or
        `workday/mastercard-page1.json` and `-page2.json` if build step 3 finds Workday).
    *   Recorded pages are trimmed to at most 25 jobs, with `total` edited to match. Workday pages
        hold exactly 20 jobs, matching `limit: 20`.
    *   Hand-built from career-ops' documented shapes: `jsonld/sample.html`,
        `sitemap/sitemap.xml`, `sitemap/job.html`, and `<provider>/sample-page1.json` plus
        `<provider>/sample-page2.json` for lever and ashby. If D1 is "build", also
        `successfactors/rmk.html`, `successfactors/csb.json`, and `sample-page1/2.json` for
        smartrecruiters, darwinbox, keka and oraclecloud.

#### 36. `tests/test_http.py` (Create)

*   **Type / Scope**: Unit tests.
*   **Proposed Changes**: 429 twice then 200 -> success after 2 waits; `Retry-After: 3` is waited
    exactly; `Retry-After: 120` uses the backoff instead; 404 -> no retry; 3 timeouts then 200
    -> success; 4 timeouts -> `FetchError`; same-host spacing with a fake clock; a robots.txt
    `Disallow` blocks `html=True` but not `get_json`; robots.txt 404 and 403 allow; robots.txt
    503 disallows; `dump_dir` writes one file per response.

#### 37. `tests/test_run.py` (Create)

*   **Type / Scope**: Runner tests with fake adapters, fake `send`, fixed `now`, temp state dir.
*   **Proposed Changes**: The cases listed in Technical Plan section 12, plus: `--dry-run` writes
    no files; `--company` touches only that entry's state and runs a disabled entry; a crash
    inside one adapter (a plain `Exception`) still lets the next company run; a failed
    `fetch_details` for posted_at still sends the push; grouped pushes make no detail calls; the
    "recovered" push; a missing `last_digest_at` sends no digest; weekly counters as defined in
    section 7. If D5 keeps pruning: pruning after 60 days of absence, and failed fetches or
    `alerted == "zero"` do not prune.

#### 38. `tests/test_notify.py` and `tests/test_config.py` (Create)

*   **Type / Scope**: Unit tests.
*   **Proposed Changes**: `test_notify`: JSON body fields and priority for each push type; the
    topic never appears in captured logs (logger `watcher`); grouped push caps at 20 lines.
    `test_config`: the real `config/*.yaml` load; each validation error in file 6 is raised for a
    minimal bad file; a disabled entry with only `name` passes; config phrases are normalized
    through the abbreviation map; fingerprint behavior per D3.

#### 39. `tests/test_discover.py` (Create)

*   **Type / Scope**: Unit tests.
*   **Proposed Changes**: Each `PATTERNS` regex against one real-shaped URL. A front-end HTML
    fixture with an embedded Workday apply link resolves to `workday` with the right
    `careers_url`. A Phenom page resolves to `phenom`.

#### 40. `README.md` (Modify)

*   **Type / Scope**: Docs (currently empty).
*   **Proposed Changes**: What it does (3 lines). Setup: create an ntfy topic of at least 20
    random characters, subscribe on the phone, add the `NTFY_TOPIC` secret, run `notify-test`
    (from `workflow_dispatch` or a local checkout, per D4), then the first run is a silent
    baseline. Running tests locally: `pip install -r requirements-dev.txt`, then `pytest`. How to add a company (3-line example, then
    `check-company`). How to tune `roles.yaml` using `reports/near_misses.md` and `test-match`.
    What each alert means. How to change the cron line for public vs private. The open-question
    risks the author should know: GitHub schedule delay, cost on private repos, a public repo
    exposes the company list. Credit to career-ops (MIT) for endpoint details.

#### 41. `.gitignore` (Create)

*   **Type / Scope**: Repo hygiene.
*   **Proposed Changes**: `__pycache__/`, `.pytest_cache/`, `*.tmp`, `dumps/`.

#### 42. `docs/designs/career-page-watcher.md` (Modify)

*   **Type / Scope**: This design doc.
*   **Proposed Changes**: In build step 3, record the `check-company` results for each starting
    company and the answers to Q3-Q6, Q10 and Q14-Q16, and remove answered questions from Open
    Questions.

`state/*.json` and `reports/near_misses.md` are not created by hand. The first non-dry run
creates them (file 27, step 8), and the workflow commits them.

### Verification Plan

*   **Compilation/Build**: `python -m compileall -q watcher` (no build step otherwise).
*   **Unit Tests**: `python -m pytest -q` locally and in `.github/workflows/test.yml`. All
    tests must pass with the network blocked.
*   **Static Analysis & Linting**: None added (no new dev dependencies beyond pytest).
*   **Test Coverage Requirement**: No percentage target. Every rule in section 6, every health
    transition in section 7, and the paging and error path of every adapter must have at least
    one test (listed in files 33-39).
*   **E2E/Integration** (manual, in order):
    1.  `check-company` for all 5 starting companies. Pass: each prints a provider, a job count
        above 0, and first 5 titles that appear on the company's public careers page. Results
        and resolved questions are recorded in this doc (file 42).
    2.  `notify-test` (where it runs depends on D4). Pass: the push arrives on the phone with the
        title, priority and tags from Technical Plan section 8 (confirms Q18).
    3.  `workflow_dispatch` with `dry_run: true`. Pass: the log lists each company's count and
        "would baseline <company>", and no commit is made.
    4.  The first real run. Pass: no job pushes; `state/*.json` and `reports/near_misses.md`
        committed; every enabled company has `consecutive_failures == 0` in
        `state/health.json`. The job duration is recorded for Q1 (cost).
    5.  After 1 week. Pass: every job push arrived within 2x the cron interval of the job's
        `first_seen`; the observed maximum is recorded against Q2; the first weekly digest
        arrived.
