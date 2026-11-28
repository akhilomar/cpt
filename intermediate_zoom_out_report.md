# Stage 8: Intermediate Zoom Out Report

*   **Target:** `docs/designs/career-page-watcher.md` (full file, not edited since Stage 5)
*   **Inputs:** Stage 5-7 reports, `concepts_brief.md`
*   **Reviewer:** egm-zoom-out
*   **Verdict:** approve with changes. The core design fits the root problem. The risk is that
    applying every Stage 5-7 fix adds more machinery than a one-user watcher needs.

## A. New root-level issues

*   **IZ-1 (Major). There is no single rule for uncertain cases.** Health makes fetch failures
    loud, but the silent-miss paths are in filtering and judging: DE-B2, DE-M7, Q9 and DE-M6.
    **Add next to G2:** "A job that could be a match is never discarded silently. If the
    decision is uncertain, it goes to near-miss. Only a confident decision to reject or drop is
    silent." DE-B2, DE-M7 and "location unknown" then become uses of that one rule.
*   **IZ-2 (Major). The fingerprint creates its own silent miss.**
    *   Adding a Workday search term, which is DE-M6's own fix, re-baselines every Workday
        company.
    *   **Fix:** remove `workday_search_terms` from the fingerprint and keep provider and
        careers_url. Jobs a new term brings in are live matches the author has never seen, so
        pushing them (grouped above 5) is correct.
    *   This closes the Workday half of Q9 and DE-M6. Do not build the per-term re-baseline.
*   **IZ-3 (Major). Make "nothing runs on the laptop" true with one dispatch input.**
    *   Add a `command` choice input (run, notify-test, check-company, test-match) and an `arg`
        input to `watch.yml`.
    *   Upload `--dump` output with `actions/upload-artifact`.
    *   This fixes Comprehension #7, and build step 3 and CUJ 5 can then be done from the phone.

## B. Fixes worth their cost (cheapest form)

| # | Finding(s) | Keep as |
|---|---|---|
| IZ-4 | DE-B1 fuzzy subset (**Blocker**) | Keep `token_set_ratio` and the extra-words check, AND require every synonym word in the title. Add the trace rows "Cloud Engineer", "Lead Engineer", "Developer". generic+stack becomes reachable, so trace it again. |
| IZ-5 | DE-B2 / ZO-M2 / IC-M3 location | IC-M3's form: "N Locations", empty or unknown counts as unknown. Match the title first, and call `fetch_details` only on accept or near-miss. If that fails, near-miss. This also replaces the sitemap special case. |
| IZ-6 | ZO-M3 / IC-N9 / DE-M5 truncation | No new alert state. The Workday adapter raises `FetchError("truncated at 2000; narrow workday_search_terms")`, which reuses the 3-failure alert and the never-partial rule. |
| IZ-7 | DE-M4 zero-job baseline | The zero alert also fires when there has never been a success with more than 0 jobs. Reuses the "zero" state. |
| IZ-8 | IC-M1 / DE-M3 crash after send | Save `seen.json` atomically (a local write, not a commit) after each successful push. Give the watcher step a `timeout-minutes` below the job's. Drop the per-company budget and the try/except around alerts and the digest. Add one "crash after send" test. |
| IZ-9 | ZO-M4 / IC-N7 / DE-N5 churn | Option (b): drop `last_seen`, `touch` and pruning, and store `last_attempt` as a date. About one commit a day. DE-N1 disappears. Drop DE-N6 (state branch). |
| IZ-10 | DE-M7 exclude + synonym | Keep. One branch, which goes to near-miss. |
| IZ-11 | IC-M5 / DE-M2 watcher death | Do not build a dead-man switch. Rely on GitHub's failed-run emails and its warning before disabling a schedule, with the digest as a backstop. Record it as an accepted risk: detected within hours if runs fail, up to 7 days if GitHub never starts them. |
| IZ-12 | ST-M1 / DE-M1 Risks section | One short table that points to Q numbers. It holds the accepted outcomes: watcher death, shrinking lists (IC-N11), the Workday rule-5 gap, duplicates. |
| IZ-13 | DE-N2, DE-M8 cron minutes | Both are free. Set `alerted` only after a 2xx. Use cron minutes `7,22,37,52`. |

## C. Fixes to drop

*   **IZ-14. IC-M2 (re-judge jobs when roles change).** It breaks "judged once", needs a roles
    fingerprint and stored location, and the near-miss row already links the job. Move it to
    Future Improvements.
*   **IZ-15. IC-N8 (push partial results).** It contradicts "a partial list is never returned",
    which is what makes the zero check meaningful.
*   **IZ-16. IC-M4 (skip bad entries).** It conflicts with the deliberate fail-loud config rule.
    `test.yml` and GitHub's failure emails already cover this.
*   **IZ-17. IC-M6 (daily full Workday crawl).** YAGNI. Alternative F already says when to revisit.
*   **IZ-18. Others to drop:**
    *   IC-N10 and IC-N11 (record IC-N11 as an accepted risk, and reword per SY-M2).
    *   IC-N12 and IC-N13.
    *   DE-N4.
    *   DE-M6's load-time warning (document the coupling instead).
*   **IZ-19. ZO-M5 vs IC: defer the five unused adapters.** The brief's "do not drop as YAGNI"
    covers Hard requirements 1-7 only. "Also design for SmartRecruiters..." is in the Fetching
    section, and the section 4 rows and `check-company` patterns already satisfy "design for".
    Defer `smartrecruiters`, `darwinbox`, `keka`, `oraclecloud` and `successfactors`. Keep
    `jsonld`. Deferring `sitemap` and `playwright` is the author's call.

## D. Conflicts between proposed fixes

*   IC-N8 vs ZO-M3/DE-M5: keep never-partial.
*   IC-M4 vs the fail-loud config rule: keep fail-loud.
*   IC-M2 vs "judged once" and "near-miss at most once": drop IC-M2.
*   ZO-M2 vs IC-M3: fetch details after matching, not before.
*   DE-M6 adding search terms vs the fingerprint: resolved by IZ-2.
*   DE-N1 vs dropping pruning: resolved by IZ-9.
*   Per-push saves vs less churn: no real conflict, because local writes are not commits. The
    doc must say so.

## E. Altitude

*   **IZ-20 (Nit).** The doc is 1,182 lines for a one-user watcher. Applied as above, the edits
    should mostly replace text, not add it: fewer alert states, no prune or touch, a smaller
    fingerprint, five fewer adapter specs. Cut the code-level literals (ZO-N1) while editing.

## Not checked (reviewer)

*   The exact behaviour of GitHub's failure and pre-disable emails.
*   ntfy scheduled-message cancellation.
*   rapidfuzz scores beyond the hand traces.
*   Q17 is still the largest open risk.
