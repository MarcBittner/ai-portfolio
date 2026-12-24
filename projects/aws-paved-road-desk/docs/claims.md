# What backs the README

For the reviewer. Each line: the sentence, where the code does it, what was run on a local copy and what came out.

- "A plan with a finding cannot be approved." | projects/aws-paved-road-desk/src/paveroad/api.py:62 | Sent the three bad sample plans straight to /api/approve with a first name: approved false for each. Break attempt: changed 0.0.0.0/0 to 0.0.0.0/1 and to ::/0 in the open port sample, verdict ready, so the README names this gap.
- "An approval needs a name that does not look like an assistant." | projects/aws-paved-road-desk/src/paveroad/api.py:65 | Empty name, "assistant", "my bot" and a surname with "bot" in it refused; a first name and the made-up name "Robo" approved. The README names both wrong outcomes.
- "A failed stage stops the release." | projects/aws-paved-road-desk/src/paveroad/pipeline.py:20 | Pressed the four commit buttons: stops at policy checks, unit tests and verify SLO, later stages skipped; the clean one is promoted.
- "An alert needs a long and a short time window to agree." | projects/aws-paved-road-desk/src/paveroad/slo.py:37 | Pressed the four scenarios. Blip: 5 min 30.16x, 60 min 2.88x, quiet. Bad deploy: 30x and 25.07x, page. Slow leak: 1.8x and 2.5x, ticket.
- "An edited audit entry breaks the chain." | projects/aws-paved-road-desk/src/paveroad/audit.py:33 | In Python: recorded entries, changed the event of one, intact() went from True to False. Changing the newest entry gives False too. Break attempt: deleting the newest entry stays True, so the README says so.
- "Teams that set up cloud services by hand end up with open databases, missing backups and alerts nobody trusts." | projects/aws-paved-road-desk/src/paveroad/samples.py:1 | Describes the problem the bad samples stand for; not a measurement.
- "**Tests:** five of the six tests pass." | projects/aws-paved-road-desk/tests/test_core.py:58 | pytest -q: 1 failed, 5 passed. "service called X!" returns 200, the test wants 422.

## Not run

- The live address: this session's network refuses the host, so the Try it steps were done on a local copy, all five, in a real browser.

## Pictures

- docs/main.webp and docs/after.webp: pending, taken later by the script.

## Unsure

- The old README, unlike the address list in scripts/live-urls.json, used a dot before "demo" in the live address. The list was followed.
