# Stage 6: Comprehension Test Report

*   **Target:** `docs/designs/career-page-watcher.md`. FeatureRange 1-731, DetailedRange 732-1182.
*   **Reviewer:** egm-comprehension. It read the document only, with no other context.

## What this proposes

The document proposes a single-user Python 3.12 program that runs on a GitHub Actions cron,
every 15 minutes on a public repo or every 30 on a private one. On each run it calls the public
JSON endpoints of each tracked company's hiring system (Workday, Greenhouse, Jibe, Phenom and
about ten others) through one adapter per provider. It compares the results with a committed
`state/seen.json`, drops jobs outside a list of Indian locations, and runs each new title through
a YAML-driven rule matcher. The matcher's order is exclude, then synonym, then a stricter fuzzy
match, then a generic title plus stack keywords. Accepted jobs go to the phone as high-priority
ntfy.sh pushes, and near-misses are logged to `reports/near_misses.md`. A job is marked seen only
after ntfy accepts its push, which means the design accepts an occasional duplicate in exchange
for never losing a push. The main reason for the design is per-company health tracking: three
failures in a row, or a sudden drop to zero jobs, sends a low-priority alert. A weekly digest
confirms the watcher is alive. Diagnostic commands (`test-match`, `check-company`,
`run --dry-run`, `notify-test`) and a test suite that uses fixtures only and blocks the network
round it out.

## How the existing system works, per this document

Nothing exists in the repo yet; the README is described as empty. Today the author checks careers
sites by hand or waits for LinkedIn, which lags hours to days behind. The author previously used
santifer/career-ops, now career-ops-hq/career-ops. It is a Node.js tool with more than 55 provider
modules, and its main failure was that a broken fetch looked exactly like "no new jobs". The
design does not depend on it. It does reuse career-ops' endpoint, paging and URL details for its
adapters, and none of those were tested live while drafting.

## Findings

**1. Major: Rule numbering is mixed (Q8 at line 132, line 300, line 411, line 371).**
Section 6 numbers the matcher steps 0-6, with exclude as step 2 and generic as step 5. Other
places use different numbers without saying so:
*   Line 300 calls the exclude override "rule 4".
*   Line 411 calls location "brief rule 6".
*   Q8 says "rule 5" and "exclude exception".

A reader cannot tell which numbering a reference uses. One numbering should be used, or the
mapping to the brief's numbers stated once.

**2. Major: Where does the push link go? (Overview line 15-16 vs Additional Resources line 712.)**
The Overview says "The push links straight to the apply page." Additional Resources says the
author settled on "A push opens the public job page, not the apply URL." Section 3's `url` field
says "public job / apply page". These cannot all be right.

**3. Major: The adapter and matcher interfaces differ between the two ranges.**
*   Section 4 (line 333) says `fetch(company, http)`, `fetch_description(job, http)` and
    `fetch_posted_at(job, http)`. Section 3 (line 329) uses `adapter.fetch_description(job)`.
*   File 9 (line 863) says `fetch(company, http, roles)` and
    `fetch_details(job, http) -> Details(...)`. File 11 uses `fetch_details(job)`.
*   Section 6 (line 406) says `match(title, location, get_description) -> Decision(result, rule,
    score, detail)`. File 8 (line 853) says `match(title, get_description, roles)`, with location
    handled outside it. File 5 gives `Decision` a `normalized` field, not `detail`.
*   The runner uses a `"dropped"` decision (line 1017), which is not one of the `Decision` result
    values.
*   Workday's `fetch` returns `list[Job]` but is said to "set a truncated flag on the result"
    (line 886). How that flag reaches `health.success` is not explained.

A reader cannot tell which contract is the real one.

**4. Major: Q7 contradicts Section 4 (line 128-130 vs line 339-341, 350-354).**
Q7 says the SmartRecruiters, Darwinbox, Keka, Oracle and SuccessFactors endpoints "are to be read
from santifer/career-ops `providers/` and have not been checked yet". Section 4 says career-ops'
`providers/` was read on 2026-11-27 and fills in full request, paging and date details for those
five. Q7 is either stale or means something narrower, such as "not checked live". Q7 also uses
the old repo name, while line 339 uses the new one. The two are only linked at line 713.

**5. Major: The starting companies are never listed in the feature section.**
The plan relies on "the 5 starting companies", but lines 1-731 never list them or their providers
together. Airbnb first appears at line 1033, and its use of Greenhouse can only be inferred from
the fixture name `greenhouse/airbnb.json` (line 1101). Adobe, Chevron and Mastercard (Workday or
Phenom) and PepsiCo (Jibe) have to be pieced together from the Open Questions. A short table near
the Overview listing company, provider and verified status would fix this.

**6. Major: G1 does not say what the 30 minutes are measured from (line 52-55).**
"Within about 30 minutes of the first run that sees it" starts the clock at the run that sends the
push, so the cron interval and GitHub's start delays would not matter. Yet the goal goes on to
discuss both. Verification step 5 (line 1181) measures push time against `first_seen`, which is
the same moment. The intended starting point, presumably when the job is posted, needs to be
stated.

**7. Major: The diagnostic commands assume a local setup the document rules out or never
describes (Overview line 21, CUJ 4/5, build step 3, file 31 line 1065).**
The document says "Nothing runs on the author's laptop", cites "requirement 1" (never defined),
and promises config changes from the mobile app alone. But `check-company` and `test-match` cannot
be started from `workflow_dispatch`, which only offers `run`. Resolving every VERIFY item (build
step 3) and the CUJ 5 workflow therefore need a local Python environment. Nothing explains how to
set one up (there is no install step), and the README plan (file 40) only covers setup through
Actions. Either state that diagnostics need a local checkout and show the setup, or expose them
through dispatch inputs.

**8. Major: The test table does not separate expected results from computed ones (Section 6,
line 434-448; G6).**
G6 and file 33 treat "the brief's test table" as the acceptance oracle. The only table shown,
though, is the plan's own trace, so the reader cannot check it against the brief's expected
decisions. Lines 450-454 hint that the reasons may differ from what the brief assumes. Line 306
cites one expected value ("yes" for "Big Data Developer") from a table the reader never sees. It is
also unclear whether "Sr. Data Engg - Platform" is in the brief's table, since it is discussed as a
weak point but not traced. An "Expected (brief)" column is needed.

**9. Major: "Inputs fixed before coding" says too much (line 736-739).**
It says every other open question is settled by `check-company` or has a `roles.yaml` default.
Several are neither:
*   Q2 (schedule delay), Q12 (ntfy limits), Q13 (robots.txt scope) and Q17 (whether bot commits
    count as activity) are left open or tested only after launch.
*   Q9 is waiting for the author to confirm.
*   Q11 (digest day and time) has no config at all. The design simply sends 7 days after
    `last_digest_at`, so the time of day depends on when the first run happened.

A reader would wrongly conclude that the Q1 cron line is the only remaining dependency.

**10. Nit: "The rule-order conflict" is never stated (line 408, Alternative C).**
"The author's 'both' decision (exclude first, stricter fuzzy)" and "Fix the rule-order conflict"
assume the reader knows the brief's original order (synonym and fuzzy before exclude) and why it
fails. Alternative C's Cons imply it, but one sentence in Section 6 should say it directly.

**11. Nit: Undefined terms.**
*   "VERIFY item" (CUJ 5, build step 3): only explained at line 1034 as a `# VERIFY` comment.
*   "DE description" (line 448).
*   SuccessFactors "RMK" and "CSB", and Workday "CXS": acronyms with no definition.
*   "egm-draft Step 6" and `design_draft.md` (file 42): process details from outside the
    document, and file 42 is this document itself.

**12. Nit: "Step 3" means three different things.**
It can be build-order step 3 (line 750), discovery step 3 in Section 5, or the Workday adapter text
"until step 3 fixes it" / "confirm in step 3" (lines 874, 882), which means build step 3. Writing
"build step 3" would remove the guesswork.

**13. Nit: The push body is shown two ways.**
CUJ 1 (line 177) shows "rule: synonym (data engineer)", with the matched phrase. The Section 8
table shows `rule: <rule> (<score>)`, with the score.

**14. Nit: Fuzzy step wording (line 426).**
"If the score is at least `review_threshold` but the check fails" leaves "the check" unclear. It
could mean only the extra-words check, or the whole accept condition. A score between 75 and 87
with no extra words fits either reading.

**15. Nit: The Playwright install condition differs between sections.**
Section 11 says Playwright is installed "only if an enabled company uses" it. File 30 says the grep
ignores `enabled`. File 30 admits this, but Section 11 should match.

**16. Nit: Wording of the Alternative E and F rejection reasons (line 652, 667).**
"Proposed in drafting and accepted by the author" reads as if the alternative was accepted. It
means the rejection was accepted.

## Verdict

The document is largely self-contained. Both paraphrases could be written without gaps, and the
design's purpose and main mechanisms come through clearly. I found no Blockers. Findings 2-4 are
contradictions inside the document, and 1, 5 and 8 make the matcher and the starting setup hard to
check without the brief.

I did not check the technical correctness of the career-ops endpoint details or the rapidfuzz
scores beyond the hand traces above.
