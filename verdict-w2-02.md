BACK 1

9 of 10 projects have no false line. A browser was used, but only on local copies: the live addresses are refused by this session's network. The branch was read at 59788945.

| Project | False lines | Vague lines | Try it | check |
|---|---|---|---|---|
| aircraft-build-traceability | 0 | 0 | not walked live; local copy: ok | pictures missing |
| booking-waitlist-release | 0 | 1 | not walked live; local copy: ok | pictures missing |
| campus-data-integration-desk | 0 | 0 | not walked live; local copy: ok | pictures missing |
| cdk-govcloud-gate | 0 | 0 | not walked live; local copy: ok | pictures missing |
| condition-evidence-agent-desk | 0 | 1 | not walked live; local copy: ok | pictures missing |
| delivery-exception-distiller | 0 | 0 | not walked live; local copy: ok | pictures missing |
| llm-pipeline-reliability-lab | 0 | 2 | not walked live; local copy: ok | pictures missing |
| match-run-release-gate | 1 | 0 | not walked live; local copy: ok | pictures missing |
| report-tieout-desk | 0 | 0 | not walked live; local copy: ok | pictures missing |
| tooling-release-gate | 0 | 0 | not walked live; local copy: ok | pictures missing |

Try it not walked, on the live address, for all ten. Each step was done as written in Chromium on a copy started from the branch. The buttons, fields and results matched. Whether the live apps run this same code is not shown by that.

## False

- `projects/match-run-release-gate/README.md:69` | FALSE | "DuckDB and SQLite, fed through `pyarrow`" | Only DuckDB is given a pyarrow table (`src/matchgate/master.py:47`). SQLite gets plain rows through `executemany` (`src/matchgate/master.py:55-62`) and takes only the column names from the pyarrow schema. True wording: "DuckDB, fed through `pyarrow`, and SQLite".

## Vague

- `projects/condition-evidence-agent-desk/README.md:43` | VAGUE | "A reply with `null` text or no choices gives an error." | Tried with a stand-in gateway. `null` text and an empty `choices` list give error 500. A reply without the `choices` field does not: the rules start over with a note (`src/conddesk/agent.py:204`, `:249`). Say "an empty list of choices".
- `projects/llm-pipeline-reliability-lab/README.md:93` | VAGUE | "After **Edit a copy**, the gate uses the text box, not the menu, until you reload." | If the text box is emptied, the gate uses the menu version again (`src/plrl/static/index.html:72`; from reading the code).
- `projects/llm-pipeline-reliability-lab/README.md:92` | VAGUE | "its answer goes through the same checks and can be rejected" | A gateway reply with `null` text or no choices is not rejected: the request ends in error 500. The aircraft, condition and report READMEs state this limit for `null` text; this one does not.
- `projects/booking-waitlist-release/README.md:65` | VAGUE | "React 18, built with Vite and served by whitenoise" | whitenoise serves the built script and style files. The HTML page itself comes from a Django view (`src/booking/views.py:100`).

## Pictures, all ten projects

Both pictures in each README, `docs/main.webp` and `docs/after.webp`, are not on the branch, so they would show as broken images. Each `docs/claims.md` lists them as pending. They could not be reviewed for content, width or size. This is not counted as a false line, but the READMEs do not meet the standard until the pictures are there.

## What was run

- Tests: all passed. Python tests: aircraft 10, booking 9, campus 7 (with Postgres 16), cdk 27 (with the CDK comparison), condition 11, delivery 7, llm 16, match 8, report 7, tooling 7. Web tests: aircraft 3, booking 2, condition 1. All ten apps started and answered.
- Command line gates: `plrl-gate v2` passes with exit 0, `v3` is blocked with exit 1. `python -m stackgate` on the starting template gives 13 findings and exit 1.
- Limits tried and found true: gateway errors and `null` replies in aircraft, condition and report; "111.2" accepted in aircraft; "$50,850.99" and "$394,750 million" accepted in report; 14 of the 60 notes in delivery; 4.04 against 2.54 calls in llm; no pair with different phones and cities merged in match; one of 16 rule choices in report; one ready combination in tooling; the server error for two equal term codes in campus.
- Scope: the branch changes 20 files, `README.md` and `docs/claims.md` in each of the ten projects, and nothing else.
- check.py: the only faults apart from the missing pictures are address faults from this session's network. They do not show that an address is dead, and the addresses remain unproven.

## What the check should have caught

- The pyarrow line. The check only asks whether a library is present, not what it is used for. It could list each Stack cell that joins two items with "fed through", "served by" or "built with", so that the reader checks each item. The whitenoise line would be listed too.
- "no choices" cannot be judged by a text check. It needs a stand-in gateway that sends `null` text, an empty list and a missing field.

Minutes spent: about 8.
