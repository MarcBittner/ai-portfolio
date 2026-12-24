# Claims

Each line quotes the README, names the code behind it, and says what was run against the app or its code.

- "**The standard is code.** The same connection with the same protections gets the same answer, so engineers can check a design before they build it. It judges only what is typed in: a protection that is ticked but not installed still passes." | src/plantsec/rules.py:9 | Read check(): no clock, random value or stored state. Ticked protections in the form and they were taken as given.
- "**A failed connection comes with a way forward.** The desk names the protections to add, moves the job to scanned media, or says to remove the link. This covers the eight zones and eight protections it knows, and it does not weigh cost." | src/plantsec/rules.py:59 | Ran fix() on all zone pairs, both carriers and all 256 sets of protections (28,672 connections): each fix passed the check, or the answer was to remove the link into safety systems.
- "**No network link into safety systems passes.** Adding protections does not change that answer. The rule is for networks: removable media that is scanned and logged is accepted." | src/plantsec/rules.py:29 | Tried all 256 sets of protections from each zone into safety over the network: none passed. Removable media with scan and logging passed, in code and in the page, which is the limit named.
- "**Milestone status is calculated.** It comes from open connections, missing evidence and team size, and nobody types it in. A role is short when its open work is more than its people times the weeks left. Each milestone is counted alone, so work shared by two dates is not added up." | src/plantsec/rules.py:107 | Set Governance, risk and compliance to 1: two milestones went to "on plan". Read the loop: effort is summed per milestone, not across them.
- "**The server stores no edits.** The page sends its changes with each request. The price is that a reload starts again from the sample plant." | src/plantsec/api.py:34 | Added two connections in the page, reloaded: back to the 8 sample rows. api.py holds no mutable state.
- "The plant, its connections, dates and team are all invented." | src/plantsec/data.py:1 | Read data.py: "Invented plant".
- "Eight sample links checked against the standard, and the five that fail it each with the reason and a fix" | src/plantsec/data.py:25 | Counted f1 to f8, and 8 rows in the page.
- "**Brief:** it asks leadership to approve at most three connection fixes at a time, then lists the roles to open." | src/plantsec/rules.py:125 | Brief after steps 1 to 4 listed three fixes and two roles although five connections were broken.
- "**References:** each finding points to a requirement number in NIST SP 800-171. Two milestones point to NIST SP 800-82 and 10 CFR Part 95. They are pointers for the reader. This is not a compliance assessment." | src/plantsec/data.py:65 | Read the basis of the three milestones and the references of the findings.

## Not run

- The live address: this session's network refuses it. All five steps were done in Chromium against the app started locally with the printed commands (on another port). Copy brief changed to "Copied" and the clipboard held the brief.
- `pytest -q`: 9 passed.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later by a script.

## Unsure

Nothing left in the README.
