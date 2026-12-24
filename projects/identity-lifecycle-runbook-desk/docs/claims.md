# Claims

App: `uvicorn idlife.api:app` on a local port, driven in Chromium. The extra cases used a Python script over the 2,400 generated people.

- "A leaver is locked out first." | src/idlife/lifecycle.py:39, tests/test_lifecycle.py:29 | ran the first leaver's plan: disable account, revoke sessions, then the removals; a leaver plan cut off after three steps offered the missing steps again
- "The simulation does not hold real sessions." | src/idlife/lifecycle.py:64 | read the code: apply has no branch for revoke_sessions
- "Old access goes before new access comes." | src/idlife/lifecycle.py:53, tests/test_lifecycle.py:54 | checked the plans of the 37 movers in the data: none has a grant before a removal
- "A privileged grant needs an approver." | src/idlife/api.py:91 | person E00063: refused with no approver, with "you (operator)" and with a made-up name; accepted with a listed name
- "Only the administrator and security admin rights count as privileged." | src/idlife/directory.py:17 | an application engineer joiner's plan needed no approver
- "Running a plan twice changes nothing more." | tests/test_lifecycle.py:21 | pytest runs a plan of each of the four kinds twice: the second applies 0 steps
- "Admin rights unused for over 90 days are flagged." | src/idlife/lifecycle.py:11 | opened the first person of that tile: one step, the administrator right last used in May 2026
- "Limit: a right with no last-used date is not treated as unused." | src/idlife/lifecycle.py:11 | removed the date from such a right: it was no longer listed as unused
- "The first leaver is already open, with six steps under Plan and the PowerShell runbook below." | src/idlife/lifecycle.py:37 | counted in the page after a reset
- "Three of the five applications have findings, such as a certificate that expires in 12 days, each with a fix." | src/idlife/apps.py:5, src/idlife/apps.py:19 | opened the tab: two applications say "No findings."

## Not run

- The Try it steps on the live address: the network here refuses it. They were done on a local copy.
- The generated PowerShell: no tenant and no PowerShell here.
- The container image: not built. Local Python was 3.13, the container uses 3.11.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

Nothing left in the README.
