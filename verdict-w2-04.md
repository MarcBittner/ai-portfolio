CLEAN

10 of 10 projects have no false line. A browser (Chromium) was used, but only against local runs: this network refuses all ten live addresses, so Try it was not walked on any live app.

Read: `claude/readme-w2-04-corrections-bgcwqz` at fca7432880371a37fe7bb68ba6d4e164791bf938.

| Project | False lines | Vague lines | Try it (live) | Same steps, local run | check |
|---|---|---|---|---|---|
| ai-spend-decision-desk | 0 | 0 | not walked | ok | pictures missing |
| chronic-care-agent-api | 0 | 1 | not walked | ok | pictures missing, 2 false alarms on button names |
| claim-payment-error-finder | 0 | 0 | not walked | ok | pictures missing |
| emr-wave-readiness-desk | 0 | 0 | not walked | ok | pictures missing |
| field-autonomy-qualification | 0 | 0 | not walked | ok | pictures missing |
| fraud-rule-backtest-desk | 0 | 1 | not walked | ok | pictures missing |
| indirect-tax-integration-desk | 0 | 0 | not walked | ok | pictures missing |
| officeholder-vote-loader | 0 | 0 | not walked | ok | pictures missing |
| sprint-lesson-lab | 0 | 0 | not walked | ok | pictures missing |
| vehicle-software-issue-closure | 0 | 0 | not walked | ok | pictures missing |

The Run it commands worked in clean copies for all ten and all tests passed. I started the servers on other ports and did not build the Docker images. check.py ran with `--no-net`. With `--pictures-pending` added, it says ok for nine; the two chronic-care button faults remain.

## FALSE

None.

## VAGUE

- `projects/chronic-care-agent-api/README.md:32 | VAGUE | "Reads the patient and observations, with up to four attempts" | Only the observations call is retried. The patient record is read once, with no retry (src/ccapi/sync.py:53-54).`
- `projects/fraud-rule-backtest-desk/README.md:13 | VAGUE | "test it on 60 days of past activity" | The window is set to 60 days and the screen says "Over 60 days of history", but the generated transactions span 57 days (src/ruledesk/data.py:10 and :40).`

## Before merging

- **Pictures:** `docs/main.webp` and `docs/after.webp` are missing in all ten, so 20 picture links are broken. docs/claims.md lists them as pending, so they are not counted as false lines. The pictures and captions need a review once they exist.
- **Changes outside the ten:** compared with main, the branch also adds two other projects: `projects/inflight-application-cutover` (43 files, not on main) and `projects/owner-signer-change-desk` (34 files; main already has its own version, so expect conflicts). Merging this branch would bring them in. I did not review them. Within the ten, only README.md and docs/claims.md changed.

## docs/claims.md (evidence lines, not README lines)

- `projects/field-autonomy-qualification/docs/claims.md:9`: "Night stays Supervised only" cites src/fieldqual/model.py:34, which is a sensor range row. The field hours are at :48 and the minimum at :15.
- `projects/claim-payment-error-finder/docs/claims.md:8`: cites src/payerrors/model.py:75, but the file has 74 lines. The rule is at :73-74.
- `projects/ai-spend-decision-desk/docs/claims.md:13`: "The assistant moves to Stop." cites tests/test_desk.py:34, which tests the data platform. The browser did show Stop.
- `projects/fraud-rule-backtest-desk/docs/claims.md:9`: quotes only "The table beside 2.", a fragment that backs no claim. The first review reported this too.
- `projects/sprint-lesson-lab/docs/claims.md:5` and `:13`: the same "Written rules" sentence is listed twice.

## Not checked

- The live apps, and whether they run this version of the code.
- Badge images and most outside links. The LICENSE link opens.
- A real language model. The model path in chronic-care, claim-payment and sprint-lesson was run against a local stand-in with fixed replies.

Side note, not a README fault: ruff reports 14 errors in chronic-care-agent-api. The other nine are clean.

## What the check should have caught

It missed no false statement in this batch. It could still improve:

- It raises a false alarm when the page joins a button name at run time (`name · condition`, src/ccapi/static/index.html:28).
- It accepts a cited line one past the end of the file, because of the final newline.
- It accepts a quote that is only a fragment, and the same quote listed twice.
- It does not report changes outside README.md and docs/.
- It cannot tell whether a cited line has anything to do with the quote. A person has to check that.

Time: 10 minutes, from 18:30 to 18:40 UTC.
