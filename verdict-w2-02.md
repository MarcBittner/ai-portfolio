BACK 12

1 of the 10 projects has no false line (tooling-release-gate). A browser was used, but only on local copies: every live address is refused by this session's network. So "Try it not walked" holds for all ten live apps.

Read: branch `claude/readme-batch-w2-02-chj8kq` at c336d838. It changes the ten project folders only, README.md and docs/claims.md. First look.

| project | false lines | vague lines | Try it (live) | check |
|---|---|---|---|---|
| aircraft-build-traceability | 1 | 3 | not walked | ok with `--no-net --pictures-pending` |
| booking-waitlist-release | 1 | 0 | not walked | same |
| campus-data-integration-desk | 1 | 0 | not walked | same |
| cdk-govcloud-gate | 1 | 0 | not walked | same |
| condition-evidence-agent-desk | 2 | 0 | not walked | same |
| delivery-exception-distiller | 1 | 0 | not walked | same |
| llm-pipeline-reliability-lab | 1 | 2 | not walked | same |
| match-run-release-gate | 3 | 0 | not walked | same |
| report-tieout-desk | 1 | 1 | not walked | same |
| tooling-release-gate | 0 | 0 | not walked | same |

- Local walk: the Try it steps of all ten were done in Chromium on apps started from the branch. Every button and field was found, and the results matched the text.
- Run it: installs, web builds and tests passed for all ten on Python 3.13 and Node 22, campus with a local PostgreSQL 16. Python 3.11 was not tried.
- Without `--pictures-pending`, check.py fails all ten: `docs/main.webp` and `docs/after.webp` do not exist. The address check could not run here.

## FALSE

- `projects/aircraft-build-traceability/README.md:43` | FALSE | "Code rejects a draft that leaves out the serial number or one of the three numbers" | The check only looks for the characters anywhere in the text (src/traceability/ai.py:13). Drafts for BM-0103 (measured 11.2) that said "measured 111.2" or "measured 11.25", or named "BM-01035", were accepted.
- `projects/booking-waitlist-release/README.md:91` | FALSE | "16 bookings sent at once" | The test sends 16 through a pool of 8 workers, so at most 8 are under way at once (tests/test_booking.py:81). The 16 at once with curl in claims.md is not one of the tests.
- `projects/campus-data-integration-desk/README.md:36` | FALSE | "Six checks on the last load, each with the numbers behind it" | The mapping check shows no number, only "Not mapped: gpa" or "All mapped" (src/campusdesk/rules.py:52). Five have numbers.
- `projects/cdk-govcloud-gate/README.md:72` | FALSE | "Node is needed only for the test that runs CDK." | `infra/synth.py`, which line 82 tells the reader to run, needs it too. Without Node it stops with "No such file or directory: 'node'"; with Node it works.
- `projects/condition-evidence-agent-desk/README.md:37` | FALSE | "The chart lines that were read, after names and numbers were removed" | Only the current patient's name, record number, birth date and phone number are removed (src/conddesk/index.py:68). The panel still shows "A1C 5.6 %", "amlodipine 5 mg" and dates. Line 93 has it right.
- `projects/condition-evidence-agent-desk/README.md:43` | FALSE | "If the model fails or its reply cannot be read, the rules start over and a note says so." | A gateway reply with `content: null` raises AttributeError, and an empty `choices` list raises IndexError. Neither is caught (src/conddesk/agent.py:249), so the review ends in an error, with no fallback and no note. Tried with a stand-in gateway (null content) and a stand-in call (IndexError).
- `projects/delivery-exception-distiller/README.md:41` | FALSE | "The 96 test notes use other phrasings than the training notes" | True at the start, not after three buttons. **Run a normal day** draws a fifth of its notes from the test phrasings (src/exceptions_model/data.py:156). After shipping, its review queue held "cust this box is for another route !!", a test phrasing (data.py:56). **Add reviewed notes to training data** then puts it in the next training (src/exceptions_model/pipeline.py:78). No exact test note got in.
- `projects/llm-pipeline-reliability-lab/README.md:41` | FALSE | "A rejected answer is retried with the reason." | The next call gets only a yes/no `repair` flag (src/plrl/pipeline.py:118). The reason is not passed on. The flag adds 60 tokens and halves the fault rate (src/plrl/model.py:69, 77).
- `projects/match-run-release-gate/README.md:34` | FALSE | "Five checks against production" | Three compare with production. Precision has a fixed floor of 97% (src/matchgate/runs.py:114), and the engine check compares DuckDB with SQLite on the candidate run itself (runs.py:93, 128).
- `projects/match-run-release-gate/README.md:43` | FALSE | "In Run B the names must match too." | That limits the domain rule only (src/matchgate/match.py:76). A pair can still link by score at 6.0 (match.py:127). In Run B, "Ironvale Capital" and "Ironvale" link this way at 6.5. Two made-up records, "Acme" and "Zebra Holdings", with the same domain, phone, city and industry score 6.0, enough to link.
- `projects/match-run-release-gate/README.md:90` | FALSE | "one SQL statement ranks the sources by trust, then by age" | True for production and Run B. Run A, the run selected on opening, ranks by age first, then trust (src/matchgate/master.py:15, runs.py:33).
- `projects/report-tieout-desk/README.md:40` | FALSE | "A draft with a dollar figure that is not on the screen is thrown away" | The pattern stops at a decimal point and ignores words after the number (src/tieout/note.py:31). "$50,850.99" and "$394,750 million" were both accepted.

## VAGUE

- `projects/aircraft-build-traceability/README.md:25` | VAGUE | "for a description that code has checked" | Without a gateway it is a fixed template, labelled "Plain template (no model). Model unavailable."; no check runs on it (src/traceability/ai.py).
- `projects/aircraft-build-traceability/README.md:42` | VAGUE | "It gets the serial number, the measured value and the limits" | It also gets the step name and the badge of the person who recorded it (src/traceability/ai.py:42).
- `projects/aircraft-build-traceability/README.md:44` | VAGUE | "Without a model, a template takes over." | No limit is named. A gateway reply with `content: null` raises an uncaught AttributeError, and no template appears.
- `projects/llm-pipeline-reliability-lab/README.md:90` | VAGUE | "The primary one reads its keywords from the prompt" | Both stand-ins do (src/plrl/model.py:81).
- `projects/llm-pipeline-reliability-lab/README.md:92` | VAGUE | "its answer passes the same checks" | Reads as if the answer always passes. It goes through the checks and can be rejected.
- `projects/report-tieout-desk/README.md:41` | VAGUE | "If no model answers or the draft fails the check, a plain template is shown with the reason." | Same gap: `content: null` raises an uncaught AttributeError, and no template appears.

The first lines of all ten can be understood by a person who is not an engineer.

## Pictures, not counted as false lines

All ten READMEs link `docs/main.webp` and `docs/after.webp`, and neither file is on the branch, so both pictures are broken. claims.md marks them as pending. They could not be compared with the text.

## What the check should have caught

- Pictures: `--pictures-pending` must not be used for the last pass before merging.
- "each with the numbers", "Five checks against ...": a table row that says "each", or a count followed by "against", should need a claims.md line that shows every member. The lines here only counted the rows (campus:36, match:34).
- "is needed only for": flag "only" in Run it when a script named in the same section needs the same tool (cdk:72).
- "at once": compare the number with `max_workers` in the tests (booking:91).
- "is thrown away", "rejects", "cannot be read": ask claims.md for near misses, such as a longer number, a decimal, an empty or null reply. The lines here tried easy cases only (aircraft:43, tieout:40, condition:43).
- The other false lines (condition:37, delivery:41, llm:41, match:43, match:90) need a reader; a pattern would not find them.

Minutes spent: about 8 by the clock.
