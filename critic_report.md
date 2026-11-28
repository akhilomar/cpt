# Stage 7: Critic Review Report

*   **Target:** `docs/designs/career-page-watcher.md`, FeatureRange lines 1-731
*   **Goldfish context:** `concepts_brief.md`, `design_draft.md`
*   **Reviewers:** egm-structural, egm-design and egm-style. The design and style reviews use the
    feature-spec standard.

## egm-structural

**Verdict: passes with changes.** No blockers, 4 major findings. All code fences are closed,
all tables are consistent, and all alternatives and CUJs use the same layout.

### Major

*   **ST-M1. No Risks & Mitigations section.** The risks are scattered across Open Questions (Q1,
    Q12, Q14, Q17), Non-Functional Requirements, the section 4 notes and section 11, and several
    have no mitigation. **Fix:** add `## Risks & Mitigations`, one row per risk with its
    mitigation (or "accepted") and its Q number. If the standard is read strictly, this is a
    blocker.
*   **ST-M2. Heading hierarchy break.** `### Additional Resources` and `### Future Improvements`
    nest under Non-Functional Requirements. **Fix:** promote both to `##`.
*   **ST-M3. Wrong rule number in the `roles.yaml` comment (line 300).** "rule 4" should be
    "rule 2". The term also drifts: "brief rule 6" (line 411), "step" vs "rule" (line 457), and
    "exclude exception" vs `exclude-override` (Q8). **Fix:** use one term and the rule names from
    section 6.
*   **ST-M4. The push target contradicts itself.** The Overview says "apply page" (lines 15-16).
    Line 712 says "public job page, not the apply URL". Line 322 says "public job / apply page".
    **Fix:** make the Overview and line 322 match line 712.

### Nit

*   **ST-N5.** Section names differ from the standard ("The Problem" vs "Problem Statement",
    "Technical Plan (Architecture)" vs "Proposed Architecture").
*   **ST-N6.** Interface signatures are inconsistent (sections 1, 3, 4 and 6). It is unclear
    whether the location filter runs inside `match` or before it.
*   **ST-N7.** There are no Markdown links. Link the brief as `../../concepts_brief.md`, link the
    Greenhouse docs and career-ops, and name the brief's section in the Alternative D and G quotes.
*   **ST-N8.** career-ops appears under three different names. Use one, and give the "formerly"
    note on first use.
*   **ST-N9.** Alternatives E and F say "accepted by the author", which is ambiguous. **Fix:**
    "Rejected in drafting; the author agreed".
*   **ST-N10.** In the trace table, "Data Scientist: exclude (no description)" is misleading,
    because rule 2 always fetches the description. **Fix:** "description below threshold".
*   **ST-N11.** Lines 213, 419 and 430 are not wrapped like the rest of the file.
*   **ST-N12.** Horizontal rules at lines 681, 700 and 730 are not needed.

## egm-style

**Verdict:** no blockers, 8 majors, 16 nits. Most findings are contradictions inside the doc,
absolute claims that its own caveats undercut, and terms that make sense only to someone who saw
the drafting chat.

### Major

*   **SY-M1. The push target contradicts itself (line 15-16).** Same issue as ST-M4. **Fix:**
    "Tapping the push opens the job's public page on the hiring system."
*   **SY-M2. "A broken fetcher is never silent" claims too much (line 25).** Alerts fire only after
    3 failures or on 0 jobs. Shrunken lists, Workday truncation and jobs the search terms miss
    raise nothing. **Fix:** state the two triggers instead.
*   **SY-M3. G3's "never lost" conflicts with Q9.** A re-baseline silences new jobs. "Rare" is not
    measured, and "exactly one push" conflicts with grouped pushes. **Fix:** reword G3 with the
    re-baseline exception, and say "sent once, alone or in a grouped push".
*   **SY-M4. G1 measures from the wrong point.** The push goes out in the same run that sees the
    job. On a 30-minute schedule the worst case is more than 30 minutes. **Fix:** measure from
    when the job appears on the endpoint: one interval plus run time (about 15-20 minutes
    public, about 30-35 private), as a target only (Q2).
*   **SY-M5. Rule numbering is mixed** (lines 133, 299-300, 371-373, 411, 660, 668, 725). **Fix:**
    refer to rules by name (`exclude-override`, `generic+stack`, `fuzzy`).
*   **SY-M6. "The author's 'both' decision" and "the rule-order conflict" are never defined**
    (lines 408, 617). **Fix:** say what both fixes are in section 6, and name the actual
    problem in Alternative C's heading.
*   **SY-M7. "The test table passes" (line 134), but no tests exist yet.** **Fix:** "A hand trace
    of the test table gives the expected decision for every row."
*   **SY-M8. The push body format differs between CUJ 1 (line 177) and the section 8 table
    (line 521).** **Fix:** pick one format.

### Nit

*   **SY-N1.** "a small program" (line 11): subjective.
*   **SY-N2.** "improves the odds of being seen" (line 30): unsupported. State the author's goal
    instead.
*   **SY-N3.** "a dozen careers sites" (line 31) vs "about 5 companies" (line 692).
*   **SY-N4.** "simply" (line 37): filler.
*   **SY-N5.** "made career-ops unusable" (line 603) and "fixed against many live tenants"
    (line 636): subjective or unverified.
*   **SY-N6.** career-ops is named two ways. Give the alias on first mention. Same as ST-N8.
*   **SY-N7.** "a clear message" (line 310): name what the message contains.
*   **SY-N8.** "should be loud" (line 312): informal.
*   **SY-N9.** Signatures disagree (lines 250, 329, 334, 406).
*   **SY-N10.** "comes free with the list" (line 328): informal.
*   **SY-N11.** "pages properly" (line 364): vague.
*   **SY-N12.** "the brief's order (a, b, c)" (line 383): spell out the order.
*   **SY-N13.** The rationale sits inside rule step 5, and line 430 is too long.
*   **SY-N14.** Trace notes. Line 441 "no description" is ambiguous. The second "weak point" leads
    to no decision. "may assume" is speculative.
*   **SY-N15.** "That is rare... at worst one extra push" (line 486): not measured.
*   **SY-N16.** "well under 10 minutes ... an estimate" (line 543): no actual estimate is given.
*   **Minor wording:**
    *   The sentence order in Alternative B's cons (line 610).
    *   The ambiguous "accepted by the author" in E and F (lines 652, 667).
    *   "long and random" topic (line 686): say at least 20 random characters.
    *   "cost is bounded" (line 127): say what the bound is.

## egm-design

**Verdict: revise before approval.** 2 blockers, 9 majors, 7 nits.

### Blocker

*   **DE-B1. The fuzzy rule accepts short or generic titles with a score of 100.**
    *   `token_set_ratio` scores 100 when *either* word set contains the other. The extra-words
        guard checks only that title words are a subset of synonym words.
    *   So titles that are a subset of a synonym are accepted. Examples: "Cloud Engineer" (inside
        "cloud data engineer"), "Platform Engineer", "Integration Engineer", "AWS Engineer",
        "Data Architect" (-> `data`), "Analytics Manager" (-> `analytics`), "Lead Engineer"
        (-> `engineer`), "Developer".
    *   This floods the phone (Problem 4), and it makes the generic+stack rule unreachable for
        `engineer`, `platform engineer` and `developer`.
    *   **Fix:** also require every synonym word to appear in the title, or use `token_sort_ratio`
        with the extra-words check. Add test rows for those titles and trace the table again.
    *   Drafter's note: this holds against rapidfuzz's documented `token_set_ratio` behaviour. The
        drafting trace missed it.
*   **DE-B2. "N Locations" and other unclear locations are dropped silently and marked seen for
    good.** This hits Adobe, Chevron and possibly Mastercard (Workday).
    *   **Fix:** for "N Locations", or unknown or empty location text, resolve the locations
        through the detail GET before filtering.
    *   If that fails, run the job through matching and record unresolved locations as
        near-misses, not drops.
    *   Same issue as ZO-M2 and IC-M3.

### Major

*   **DE-M1. No Risks & Mitigations section.** Add a table with risk, likelihood/impact,
    mitigation and detection signal. Same issue as ST-M1.
*   **DE-M2. Nothing detects the whole watcher stopping.** Possible causes:
    *   the schedule is disabled (Q17);
    *   setup fails before Python runs;
    *   every run times out;
    *   GitHub drops the schedule.
    *   **Fix:** a heartbeat or dead-man check, or record it as an accepted risk. Same issue as
        IC-M5.
*   **DE-M3. State is written only at the end, and the job timeout can kill the run before that.**
    *   Each request can take about 94 s in the worst case.
    *   If the process is killed, nothing is on disk and the `if: always()` commit commits nothing.
        Pushes then repeat on every run, and health never updates, so nothing alerts.
    *   **Fix:** write state after each company and each push. Give the watcher step its own
        `timeout-minutes` below the job's, and give each company a wall-clock budget. Related to
        IC-M1.
*   **DE-M4. A valid but wrong config that returns 0 jobs stays silent forever.** A baseline with
    0 jobs never triggers the "0 jobs after more than 0" alert. This is likely for Chevron (Q4)
    and Mastercard (Q5). **Fix:** alert when a baseline completes with 0 jobs.
*   **DE-M5. Workday truncation is a silent miss.** Same issue as ZO-M3 and IC-N9.
*   **DE-M6. Workday search terms are decoupled from the synonyms, so G5 does not hold for
    Workday.**
    *   Adding the synonym "spark engineer" does nothing unless the search terms change too.
    *   Changing the terms re-baselines every Workday company (Q9).
    *   **Fix:** document the coupling. Add `spark` and `snowflake` to the terms, or warn at load
        time when no search term covers a synonym. Re-baseline only jobs that a new term brings
        in.
*   **DE-M7. Exclude-first silently and permanently rejects real data engineer titles**, for
    example "Data Engineer - Sales Analytics". **Fix:** an exclude hit that is also a whole
    synonym hit becomes a near-miss, never a silent reject. Add a test row.
*   **DE-M8. G1's metric can't be tested.** Same issue as SY-M4. Also, use cron minutes off the
    hour (for example `7,22,37,52`) to reduce GitHub's start delays.
*   **DE-M9. The Overview's "apply page" contradicts the author's decision.** Same issue as
    ST-M4 and SY-M1.

### Nit

*   **DE-N1.** Zero-job runs still prune. After 60 days at 0 jobs, every old job is pushed again.
    **Fix:** do not prune while `alerted == "zero"`.
*   **DE-N2.** Set `alerted` only after the alert push returns 2xx.
*   **DE-N3.** "Never lost" means only that ntfy accepted the push. A phone offline longer than
    ntfy's cache time misses it. Qualify the claim, or add it to Q12.
*   **DE-N4.** A grouped push opens `careers_url`, so the jobs in it can't be opened one by one,
    and its size may exceed ntfy's limit. **Fix:** per-job links or action buttons, with a size cap.
*   **DE-N5.** `last_seen` changes on every run. **Fix:** store it as a date. Same issue as ZO-M4
    and IC-N7.
*   **DE-N6.** The alternatives skip where state lives: a `state` branch, the Actions cache, or
    `main`. A separate branch keeps about 35k bot commits a year out of `main`.
*   **DE-N7.** Small gaps:
    *   G9 says no HTML parser, but SuccessFactors RMK and check-company parse HTML.
    *   `yaml.safe_load` is not stated.
    *   The concurrency group queues only 1 pending run.
    *   How the Workday req token is parsed, and what happens when that fails, is not stated.

## Cross-reviewer themes (Stage 7)

1.  **Internal contradictions:** push target (ST-M4, SY-M1, DE-M9), signatures (ST-N6, SY-N9),
    rule numbering (ST-M3, SY-M5).
2.  **Silent-miss paths:** location drop (DE-B2), truncation (DE-M5), 0-job baseline (DE-M4),
    exclude-first (DE-M7), whole-watcher death (DE-M2).
3.  **Matching correctness:** fuzzy subset acceptance (DE-B1).
4.  **Missing Risks section** (ST-M1, DE-M1).
5.  **Goal wording:** G1 (SY-M4, DE-M8), G3 (SY-M3, DE-N3), "never silent" (SY-M2).
