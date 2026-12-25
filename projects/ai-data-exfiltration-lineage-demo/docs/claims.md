# Claims behind the README

App runs used the "Run it" commands on Python 3.13, driven in a local Chromium. Model runs used a local stand-in gateway with fixed replies.

- "Code decides; the model only words the explanation." | src/exfil_lineage/narrate.py:20 | Ran with no gateway ("Template text: no model gateway configured.") and with a stand-in: the decision was the same in both
- "An explanation without the right decision word is replaced." | src/exfil_lineage/narrate.py:32 | Stand-in reply "Allowed, no problem." on a blocked case: template shown with the reason. Attempts to break it: "lost 5,000 customers", "This was not blocked." and "fine to let through" were accepted, which is the stated limit
- "Labels follow the data through copies and rewrites." | src/exfil_lineage/data.py:107 | Opened the case: label customer-pii after 4 steps, decision block. Attempts to break it: unapproved redact kept the label, approved redact removed it, source "unknown (no trail)" was allowed
- "Approved publishing clears the labels." | src/exfil_lineage/data.py:174 | Try your own: approved publish, then an access key as pasted text: allowed, which is the stated limit
- "The scorecard shows the misses." | src/exfil_lineage/data.py:164 | Opened Scorecard: the photographed screen is listed as missed
- "On 16 cases in scope, lineage gets 15 exactly right and misses one risky case." | src/exfil_lineage/data.py:164 | Scorecard: 15 of 16 exact, 1 missed, 0 false alarms
- "The content-only check gets 4." | src/exfil_lineage/data.py:164 | Scorecard: 4 of 16 exact, 8 missed, 3 false alarms
- "The approved AI tool allows everything except secrets, which bring a warning." | src/exfil_lineage/policy.py:15 | Read the table and opened the Policy tab

## Not run

- The live address: this network refuses outside hosts. The Try it steps were done on a local run instead.
- A real language model: a stand-in gateway with fixed replies was used.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are linked and added later.

## Unsure

Nothing.
