# Claims and what was run to check them

Run on a copy of the project: local servers on ports 8600 to 8604, a stand-in model server that returned chosen replies, and Chromium. The Try it steps were also done in Chromium on the live address, where a small model was on.

- "The line above the table names medical records requests, at 59 days." | src/blueprint/static/app.js:28 | live and local: the line read "Medical records requests (59 days)". Negotiation also shows 59 in the table
- "It says 4 of 10 steps are usually done by someone the office manual does not name." | src/blueprint/analysis.py:67 | live: "4 of 10 steps"
- "The records chaser is ticked and ranked first: 732 staff hours a year for 2 weeks of building." | src/blueprint/analysis.py:86 | live tab 2: 732 hours, 2 weeks, rank 1
- "Change its share of hours to 30, and it drops to second." | src/blueprint/analysis.py:88 | live: typed 30, pressed Tab, Chronology drafter ranked 1 and the records chaser 2
- "Cedar Spine Clinic is overdue after 47 days, and nobody has asked Harbor Point Imaging for its bill." | src/blueprint/agent.py:53 | live Run agent with the model on, and local without one: overdue 47, not requested, 2 drafts
- "It caught 22 of 23 missing providers." | src/blueprint/agent.py:104 | live: 22 of 23, 1 missed (C-110), 0 false alarms
- "**The model can add names, not set a status.**" | src/blueprint/agent.py:89 | read run and reconcile: the model's output reaches reconcile only as names. Stand-in "Ridge Hospital" turned the complete file into not ready
- "**A suggested name has to be in the note.**" | src/blueprint/agent.py:37 | stand-in returned "Phantom Valley Clinic", "Dr. Lee", "mercy ridge hospital", "Cedar  Spine Clinic" (two spaces), "_Mercy Ridge Hospital_": all rejected. "Ridge Hospital" accepted
- "**The letters are drafts for a person to send.**" | src/blueprint/agent.py:91 | read api.py: no route sends or approves a letter
- "**A refused connection to the model falls back to name rules.**" | src/blueprint/agent.py:87 | pointed at a closed port, and stand-in HTTP 500: "model unavailable". Stand-in replies `[]`, empty choices and null content: the run returned HTTP 500
- "**The closed-file check shows its miss.**" | src/blueprint/agent.py:108 | reconcile(f) gets no model names; the live result lists one miss
- "A name ending in Ambulance or Pharmacy needs only a bill." | src/blueprint/agent.py:65 | Bayside Ambulance and Union Street Pharmacy with only a bill show complete
- "the rules miss lower-case names and unknown endings such as Wellness Center, so a file can wrongly say ready." | src/blueprint/agent.py:11 | complete file with the note "Seen at harbor point imaging and Quillmont Wellness Center.": Ready for demand
- "Another provider named nearby can be skipped with it." | src/blueprint/agent.py:43 | note "Never went to Bayside Ambulance, but saw Harbor Point Imaging." on the complete file: both not treated
- "a provider with nothing on file can be skipped when the note says never went, cancelled or declined." | src/blueprint/agent.py:44 | same note; "Was referred to Lakeside Orthopedics by Dr. Lee but never went." was not skipped (sentences split at "Dr. ")

## Not run

- The Run it block was run with port 8600 in place of 8080, on Python 3.13. The tests (12 passed) were also run on Python 3.11.
- The build of the `Dockerfile`: not tried.
- A real language model on a local server: a stand-in was used. The live address had a real one.
- The premises and employment case types were read from the API, not chosen in the browser.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are not taken yet.

## Unsure

- The model on the live address is not fixed by this code, so another model could add or reject names there and change the number of drafts in step 3.
