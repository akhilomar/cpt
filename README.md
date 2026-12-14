# Career-page job watcher

Watches tracked companies' own hiring systems (Workday, Greenhouse, Jibe, Phenom, ...) from
GitHub Actions and pushes new Data Engineer jobs in India to your phone through ntfy.sh, usually
before they reach LinkedIn. Design: [docs/designs/career-page-watcher.md](docs/designs/career-page-watcher.md).

## Setup

The easy way: open the setup page (`web/`, published by the `setup-page` workflow to
`https://<user>.github.io/cpt/`; or run `npm install && npm run dev` in `web/`). It walks through the
ntfy app, picking companies and roles, and forking this repo. Your choices land in
`config/profile.yaml` (`companies:` to watch only those, `roles:` to replace the synonyms in
`roles.yaml`). Delete that file to watch everything again. The manual way:

1. Pick an ntfy topic of at least 20 random characters. Anyone who knows it can read your pushes.
2. Install the ntfy app on your phone and subscribe to that topic on `ntfy.sh`.
3. In the repo: Settings > Secrets and variables > Actions > New secret `NTFY_TOPIC`.
4. Actions > watch > Run workflow, command `notify-test`. The test push should arrive.
5. Run workflow again with command `run` and `dry_run` ticked: the log lists each company and
   "would baseline". Then let the schedule run. The first real run per company is silent: it
   records existing jobs as seen. Pushes start from the run after that.

The schedule is every 30 minutes (`7,37 * * * *`, for a private repo). For a public repo,
change the cron line in `.github/workflows/watch.yml` to `7,22,37,52 * * * *`.

## Adding a company

Add two lines to `config/companies.yaml` (the GitHub mobile editor works):

```yaml
  - name: Example
    careers_url: https://boards.greenhouse.io/example
```

`provider` can be left out for job-board URLs the watcher recognises (Greenhouse, Lever, Ashby,
Workday, Jibe). Official career sites need it (`phenom`, `sitemap`, `jsonld`, `playwright`);
`check-company` prints the right value.

Not sure which provider? Actions > watch > Run workflow, command `check-company`, arg = the
careers page URL. The log shows the hiring system it found, the entry to paste, the job count and
the first titles. Raw responses are attached to the run as an artifact.

## Job-alert emails (companies the watcher can't fetch)

For sites that block the watcher (the disabled Workday companies), subscribe to their job alerts
with your Gmail. Use a Gmail filter to put those emails under the label `job-alerts`. Then add
the secrets `GMAIL_USER` and `GMAIL_APP_PASSWORD` (a Google app password, not your real
password). Each run, `python -m watcher mail` reads the unread emails under that label, pushes
the job titles that match your roles, and marks the email read. Without the secrets, it skips.

## Tuning matches

`config/roles.yaml` holds `search_country` (India: sites that support it are only asked for
India jobs), synonyms, excludes, generic titles, stack keywords, locations,
`requirement_headings` (where a posting's requirements start, for the push) and the Workday search
terms. Add Data Engineer title variants to `synonyms` and tools to `stack_keywords`. Near-misses (titles that were close but not pushed) are listed in
`reports/near_misses.md` with the rule and score. Check a title with command `test-match`
(or locally: `python -m watcher test-match "Sr. Data Engg - Platform"`). A new synonym reaches
Workday companies only if a `workday_search_terms` entry also matches it.

## Alerts

| Push | Meaning |
|---|---|
| `<title> - <company>` (high) | a new matching job: location, posted date, skills found, a requirements excerpt and the rule that matched; tap to open it |
| `<n> new matches - <company>` (high) | more than 5 at once for one company |
| `Watcher: <company> failing` (low) | 3 failed runs in a row; check the Actions log |
| `Watcher: <company> returned 0 jobs` (low) | the site probably changed, or the entry is wrong |
| `Watcher: <company> recovered` (low) | back to normal |
| `Watcher weekly digest` | runs, companies checked, jobs seen, matches, near-misses, failures |

## Known risks

- GitHub can start scheduled runs late, so a push can take longer than the schedule interval.
- On a private repo each run is billed as at least one minute; a full run takes about a minute.
- On a public repo the company list, near-miss report and seen jobs are public.
- If the watcher stops running entirely, GitHub emails you about failed runs; the weekly digest
  not arriving is the other signal.
- Workday's job API currently refuses this watcher (HTTP 429), so Adobe, Mastercard and Chevron
  are read from their official career sites instead. Switching a company's provider later
  re-baselines it quietly. See the design doc, Q14.

## Development

```sh
pip install -r requirements-dev.txt
pytest
```

Endpoint, paging and URL details for the adapters were taken from
[career-ops](https://github.com/career-ops-hq/career-ops) (MIT).
