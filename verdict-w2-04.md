BACK 8

3 of 10 projects have no false line. There are 8 false lines in the other 7. A browser was used, but only against local runs: this network refuses the live addresses, so Try it was not walked on any live app.

Read: `claude/readme-w2-04-rewrite-0q1uy7` at 25505add72e200987214a94ca9b811a341410012.

| Project | False lines | Vague lines | Try it (live) | Same steps, local run | check |
|---|---|---|---|---|---|
| ai-spend-decision-desk | 1 | 1 | not walked | ok, except Copy memo (see Not checked) | pictures missing |
| chronic-care-agent-api | 1 | 3 | not walked | ok | pictures missing |
| claim-payment-error-finder | 1 | 1 | not walked | ok | pictures missing |
| emr-wave-readiness-desk | 0 | 1 | not walked | ok | pictures missing |
| field-autonomy-qualification | 1 | 0 | not walked | ok, download link seen but not pressed | pictures missing |
| fraud-rule-backtest-desk | 0 | 0 | not walked | ok | pictures missing |
| indirect-tax-integration-desk | 1 | 1 | not walked | ok | pictures missing |
| officeholder-vote-loader | 1 | 0 | not walked | ok | pictures missing |
| sprint-lesson-lab | 2 | 0 | not walked | ok | pictures missing |
| vehicle-software-issue-closure | 0 | 1 | not walked | ok | pictures missing |

The Run it blocks worked in clean copies for all ten and all tests passed. The servers were started on other ports. With `--no-net --pictures-pending`, check.py says ok for all ten. Without those options it reports the missing pictures, and address faults that come from this network.

## FALSE

- `projects/ai-spend-decision-desk/README.md:11` | FALSE | "and one of them has already been announced" | Two are announced: Member chat assistant and Marketing copy generator. Both rows say "announced" on the Decisions tab, and the memo withdraws both at 3000/55 (dbt/seeds/initiatives.csv:2 and :9).
- `projects/chronic-care-agent-api/README.md:41` | FALSE | "or a number outside the flagged data send it back to the template" | The check asks whether the digits occur anywhere in the flag text, dates included (src/ccapi/agent.py:35). For the second patient (glucose 48 on 2026-12-16), "your glucose was 26" was accepted. The stated limit, "it is a word list", does not cover this.
- `projects/claim-payment-error-finder/README.md:43` | FALSE | "The claim number, the dollar amount and the request for the record have to be there" | Only the word "record" is looked for (src/payerrors/note.py:30). "Claim CL-1 ($1,450.00) is on hold, as our records show an issue. Do not send anything." was accepted.
- `projects/field-autonomy-qualification/README.md:85` | FALSE | "it tries speeds from 5 to 12 mph" | Speeds under 30 acres an hour are skipped before they are evaluated (src/fieldqual/release.py, `trade_study`). 7.5 mph gives 29.8 acres, so only 8 to 12 mph is tried. The docs/claims.md line for this sentence is wrong too: it cites the list of speeds, not the ones evaluated.
- `projects/indirect-tax-integration-desk/README.md:38` | FALSE | "A document with an open exception does not post." | After the timeout, INV-1005 is "blocked" with "ERP did not confirm the posting" in the Exception column, and Retry posting posts it (src/taxdesk/store.py:120). The README's own step 2 does this. It holds for tax exceptions only.
- `projects/officeholder-vote-loader/README.md:42` | FALSE | "after case, word order, accents, suffixes, initials and five common nicknames are evened out" | Word order is evened out only when there is a comma (src/voteloader/names.py). "Tran, Bob" matches Robert Tran; "Tran Robert" and "TRAN BOB" do not.
- `projects/sprint-lesson-lab/README.md:40` | FALSE | "If the reply holds a number that is not in the facts, a template is shown instead" | Decimals are split into digit groups (src/sprintlab/llm.py, `_numbers`). With Team Birch's facts (0.66, 0.59, 6 days), "Judge score is 6.59" and "Judge pass fell to 0.6" were both accepted. The headline "may not add a figure" falls with it.
- `projects/sprint-lesson-lab/README.md:83` | FALSE | "stays silent until the one on the first tab has been pressed" | True only if the first-tab button is pressed before a team is opened. Browser: open Team Birch, then press the first-tab button. Birch's note appears on the team tab, the lesson gets none, and the button for the next team is still silent (src/sprintlab/static/index.html:43, shared id `nb`).

## VAGUE

- `projects/ai-spend-decision-desk/README.md:40` | VAGUE | "A good business case does not override a weak control." | Six controls are scored and only four can pause work. At bar 3 the data platform is funded with data quality marked below the bar. Name this limit.
- `projects/chronic-care-agent-api/README.md:22` and `:23` | VAGUE | "Press the second patient", "Press the third patient" | The buttons have names: "Priya Raman · type 2 diabetes" and "Sam Whitfield · type 2 diabetes and hypertension".
- `projects/chronic-care-agent-api/README.md:24` | VAGUE | "says whether a model or the safe template wrote it, and why" | A reason appears only for the template. An accepted model draft shows only the model's label.
- `projects/chronic-care-agent-api/README.md:34` | VAGUE | "Approve, reject or edit a pending draft" | The page has no edit field, only one fixed edit that is refused. Free edits exist only in the API.
- `projects/claim-payment-error-finder/README.md:42` | VAGUE | "Each score comes with reasons." | At most three reasons of two points or more are given. In a sample of 300 December claims, 241 had none. The 25 claims listed on the page all had some.
- `projects/emr-wave-readiness-desk/README.md:42` | VAGUE | "The server refuses an early go-live." | It refuses an unready one. The date is not checked: Cedar Point goes live at once, although its wave date is 2027-02-01.
- `projects/indirect-tax-integration-desk/README.md:38` | VAGUE | "a new certificate is checked for its date only" | An empty certificate number is refused as well (src/taxdesk/store.py, `add_certificate`).
- `projects/vehicle-software-issue-closure/README.md:40` | VAGUE | "The server looks for symptom, owner, root cause, ..." | The list leaves out a way to reproduce the issue, and containment for S1 and S2 (src/swquality/rules.py, `definition_gaps`).

## Other findings

- **Pictures:** `docs/main.webp` and `docs/after.webp` are missing in all ten, so 20 picture links are broken. The docs/claims.md files list them as pending. Not counted as false lines. The pictures and their captions still need a review once they exist.
- **Changes outside the ten:** the branch also carries commit e7b424b3, which changes `projects/cache-readiness`, an eleventh project. 26 of its changed files are code or other files outside README.md and docs/. It is not on main, so merging this branch would bring it in. That project was not reviewed.
- **docs/claims.md:** in fraud-rule-backtest-desk one line quotes only "The table beside 2.", cut off at the full stop, so it backs no claim.

## Not checked

- Live addresses, badge images and outside links: refused by this network.
- Whether the live apps run this version of the code.
- A real language model: none was set. The draft and note checks were called directly.
- The "Copied" message of Copy memo: the headless browser refused the clipboard and the page showed its fallback text.

## What the check should have caught

- "one of them" and similar counts: "one" is left out of the number check, so the two announced projects passed.
- Quotes in docs/claims.md that are cut off: require a whole README sentence, not a fragment.
- Claims about a number check on model text: flag "number", "figure" or "amount" beside "checked" or "not in the facts", and ask for a break attempt with part of a number and with a decimal.
- Ranges proved by a constant: a claims.md line that cites only a list should also say what was run.
- Changed files outside the batch: compare the branch with its merge base and list anything that is not README.md or docs/.

Minutes spent: about 10.
