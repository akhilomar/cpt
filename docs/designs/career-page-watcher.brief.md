# Concepts Brief: career-page job watcher

*   **Author:** akhilomar
*   **Source:** The project brief the author pasted into the drafting chat on 2026-11-27, kept
    here word for word so the drafting reconciliation step (egm-draft Step 6) has a file to check
    against.

## Decisions made in chat

*   **Rule order (2026-11-27):** rapidfuzz `token_set_ratio` scores 100 whenever every word of
    a synonym appears in the title. That made rule 3 (fuzzy) accept "Lead Engineer - Data
    Analyst" before rule 4 (exclude) could run, which contradicts the test table. Author chose
    **both** fixes: the exclude check runs right after normalizing, AND fuzzy accepts only when
    the title has no leftover words beyond level tokens and a small allow-list.

*   **Delivery (2026-11-27):** send, then commit. Duplicates are possible after a crash; pushes
    are never lost.
*   **Alternatives (2026-11-28):** record all six discussed, A-G in the design.
*   **Reconciliation (2026-11-28):** the author kept the draft's version of six points that
    differ from the brief below: location check first; separate `workday_search_terms`;
    descriptions fetched on demand; Phenom `/widgets` endpoint; no automatic fallback
    fall-through; push opens the job page, not the apply URL.

## Original brief (verbatim)

# Project: career-page job watcher

## Goal
Notify my phone within ~30 minutes when a company I track posts a job matching my target role
(Data Engineer, India) on its own careers system (Workday, Greenhouse, Jibe, etc.), before the
job reaches LinkedIn.

## Hard requirements (required scope - do not drop any of this as YAGNI)
1. Runs only on GitHub Actions: cron every 15 min if the repo is public, 30 min if private,
   plus workflow_dispatch for manual runs. Nothing runs on my laptop.
2. Notifications via ntfy.sh. Topic comes from GitHub Secret NTFY_TOPIC, never in code.
   One push per new job: Title = "<job title> - <company>", body = location, posted date,
   and which match rule fired; Click header = apply URL; priority high.
   If one company has more than 5 new matches in a run, send one grouped push instead.
3. Companies live in config/companies.yaml, editable from the GitHub web/mobile UI with no code
   change. Entry: name, provider, careers_url, optional front_end, optional selectors,
   enabled flag. Adding a company should take about 3 lines.
4. Role keywords live in config/roles.yaml, editable the same way (see Matching).
5. Python 3.12, minimal deps: httpx, pyyaml, rapidfuzz; an HTML parser and playwright only
   if the fallback needs them.
6. State in state/seen.json, committed back by the workflow (this also stops GitHub from
   disabling the schedule after 60 days of no activity). Use a concurrency group so runs never
   overlap; pull --rebase before push.
7. The first run for any newly added company is a silent baseline: mark existing jobs as seen,
   send nothing.

## Fetching: one adapter per provider
Many company career sites are marketing front ends (Radancy/TalentBrew, Phenom, WordPress)
sitting on top of the real ATS. Always call the underlying ATS directly. If given only a
front-end URL, inspect it (apply links, iframes, scripts, embedded JSON) to find the ATS.
Prefer public JSON endpoints over HTML:
- Greenhouse: boards-api.greenhouse.io/v1/boards/{token}/jobs
- Lever: api.lever.co/v0/postings/{company}?mode=json
- Ashby: api.ashbyhq.com/posting-api/job-board/{org}
- Workday: POST {host}/wday/cxs/{tenant}/{site}/jobs with paging. Send searchText built from
  the role keywords and filter India by location text locally (facet IDs differ per tenant,
  don't hardcode them). List results only say "Posted Today / Posted N Days Ago", so use the
  first-seen time as posted_at unless the detail endpoint gives a date.
- Jibe (iCIMS): JSON endpoint under the board host (likely /api/jobs?keywords=&country=)
- Also design for SmartRecruiters, Darwinbox, Keka, Oracle Recruiting Cloud, SuccessFactors.
Generic fallback for portals with no ATS, in order:
  (a) schema.org JobPosting JSON-LD on the page, (b) job URLs from the site's sitemap,
  (c) Playwright headless render + CSS selectors from companies.yaml.
Reference: santifer/career-ops (MIT) has provider modules in providers/ for 55+ ATSes. Read
the ones I need for endpoint, paging and URL-pattern details, but do not depend on that repo.
Every adapter returns the same Job record: id (provider + native id), company, title,
location, url, posted_at (if available), short description (only if cheap to get).

## Matching (config/roles.yaml)
Apply in order, and record which rule fired and the score:
1. Normalize: lowercase, expand abbreviations (sr->senior, engg/eng->engineer), treat
   "engineering" as matching "engineer", strip level tokens (senior, lead, staff, principal,
   associate, manager, director, architect, I/II/III, 2, L4, SDE-2) and punctuation.
2. Synonym list -> contains-match accepts: data engineer, big data engineer, ETL developer,
   data platform engineer, analytics engineer, data pipeline engineer, data integration
   engineer, Spark/Databricks/Snowflake engineer, cloud data engineer, Azure/AWS/GCP data engineer.
3. Fuzzy: rapidfuzz token_set_ratio against each synonym; accept >= threshold (default 88).
4. Exclude list (data scientist, data entry, intern, sales, data analyst, ...) rejects, EXCEPT
   when the description strongly matches data-engineering stack keywords. Then it goes to
   near-misses instead of being rejected.
5. Generic titles ("Software Engineer", "Engineer - Platform"): accept if the description has
   at least N stack keywords (spark, pyspark, airflow, kafka, dbt, snowflake, databricks,
   bigquery, synapse, adf, etl, data pipeline).
6. Location include list (below). Jobs outside it are dropped silently.
Near-misses (review_threshold 75 up to threshold, or rule 4 cases) go to
reports/near_misses.md, not to my phone, so I can tune keywords over time.

## CLI
- python -m watcher test-match "Sr. Data Engg - Platform"   -> decision, rule, score
- python -m watcher check-company <name or url>   -> detected provider, job count,
  first 5 titles, which would match
- python -m watcher run [--dry-run] [--company NAME]
- python -m watcher notify-test   -> sends one test push to NTFY_TOPIC

## Reliability (my main problem with career-ops was jobs silently missed)
- state/health.json per company: last success, last job count, consecutive failures.
- Low-priority ntfy alert (separate tag) when a company fails 3 runs in a row, or returns 0 jobs
  after previously returning more than 0 (usually means the site changed).
- Timeouts, retries with backoff, honest User-Agent, robots.txt respected for HTML scraping,
  small delay between requests to the same host. One company failing never stops the others.
- Weekly digest push: companies checked, jobs seen, matches, failures.

## Tests
pytest with recorded fixture responses per adapter (no network in tests), plus a table of
title -> expected decision:
  "Data Entry Operator" -> no
  "ETL Developer" -> yes
  "Analytics Engineer" -> yes
  "Data Scientist" -> no
  "Engineer II, Data Platform" -> yes
  "Big Data Developer" -> yes
  "Architect - Data Engineer" -> yes
  "Associate Manager - Data Engineering" -> yes
  "Deputy Director Data Engineering" -> yes
  "Lead Engineer 2 - Enterprise Data Operations Analyst" -> near-miss
  "Lead Engineer - Data Analyst" (description is data engineering) -> near-miss, not reject

## Later (design for it, don't build now)
GitHub Pages dashboard that reads a published jobs.json.

## Starting config
Location include list: India, Bengaluru, Bangalore, Hyderabad, Pune, Gurugram, Gurgaon, Noida,
Mumbai, Navi Mumbai, Chennai, Remote - India.

companies:
  - name: Adobe
    provider: workday
    careers_url: https://adobe.wd5.myworkdayjobs.com/external_experienced   # confirmed
    front_end: https://careers.adobe.com/us/en/search-results
  - name: Airbnb
    provider: greenhouse
    careers_url: https://boards.greenhouse.io/airbnb   # confirmed; feed is global, filter India
    front_end: https://careers.airbnb.com/positions/
  - name: PepsiCo
    provider: jibe
    careers_url: https://pepsico.jibeapply.com/jobs    # platform confirmed; VERIFY JSON endpoint
    front_end: https://www.pepsicojobs.com/main/jobs
  - name: Chevron
    provider: workday
    careers_url: https://chevron.wd5.myworkdayjobs.com/   # VERIFY experienced-hire site name
                                                          # ("University" is the campus site)
    front_end: https://careers.chevron.com/search-jobs
  - name: Mastercard
    provider: workday   # VERIFY: find the Workday host from an India job's Apply link.
                        # If not Workday, fall back to the job JSON embedded in the Phenom page.
    front_end: https://careers.mastercard.com/us/en/search-results

Anything you can't verify goes in the doc as an open question. Don't guess. During
implementation, resolve every VERIFY first by running check-company.
