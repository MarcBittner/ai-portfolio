# Claims

- "Six written rules decide the findings." | src/arbgate/engine.py:137 | analyzed the three samples; 6 rule rows on Eval
- "A reply with a run of digits that is not in the text sent to the model gives way to a template." | src/arbgate/llm.py:42 | stand-in gateway: "999" and ".999" gave the template
- "Limit: numbers spelled in words pass, as does a known number used wrongly." | src/arbgate/llm.py:41 | "nine hundred" was shown
- "The text "no" in a yes-or-no field counts as yes." | src/arbgate/engine.py:137 | pasted encrypted "no" on regulated data: no finding
- "Limit: the rules trust the row." | src/arbgate/engine.py:137 | pasted rows are used as given
- "No design document is read, and the text "no" in a yes-or-no field counts as yes." | src/arbgate/engine.py:137 | pasted encrypted "no" on regulated data: no finding
- "A fix waits for approval." | src/arbgate/session.py:66 | apply before approve and after reject: 409
- "Applying a finding that nobody approved is refused." | src/arbgate/session.py:66 | page and API: "approval required before apply"
- "A wide release is not approved here." | src/arbgate/session.py:49 | page: five and four workstreams refused; API the same
- "A missing sign-off on a release with four or more workstreams is refused approval." | src/arbgate/engine.py:137 | API approve with 4: 409
- "Limit: the count comes from the row, and two rows with one name are judged by the first that has the finding." | src/arbgate/session.py:35 | two rows named x, 1 then 9 workstreams: approve 200
- "A release touching four workstreams is blocked too." | src/arbgate/engine.py:137 | Edge cases sample: dispatch-board blocked
- "Nine findings appear, highest priority first." | src/arbgate/session.py:81 | Chromium: 9 cards, 35 down to 20
- "It is refused: five workstreams (teams of work) are affected, so a change board has to decide." | src/arbgate/engine.py:137 | Chromium: alert with that reason
- "The finding goes away, and the Audit tab shows two entries." | src/arbgate/session.py:74 | Chromium: entries #1 and #2
- "Input: a list of more than 500 designs is refused." | src/arbgate/api.py:77 | 501 rows: 413
- "Priority: the rule's severity times ten, plus the workstream count for a missing sign-off." | src/arbgate/base.py:8 | Chromium: 35 for five workstreams
- "Sessions are held in memory, up to 200." | src/arbgate/session.py:99 | read the eviction loop; not filled
- "Explanations: up to 30 for each analysis." | src/arbgate/api.py:102 | read the branch; not run to 30
- "A model reply with null content causes a server error." | src/arbgate/llm.py:56 | stand-in content null: AttributeError
- "The model's numbers are checked." | src/arbgate/llm.py:38 | stand-in gateway reply "999": template shown

## Not run

- The live address: this session's network refuses the host. Try it was run on a local copy in Chromium.
- A real model gateway: a local stand-in was used.
- The Dockerfile was not built.
- Python 3.11: run here on 3.13.

## Pictures

Pending, added later by a script: docs/main.webp, docs/after.webp.

## Unsure

- Nothing kept that was not tried or read in the code.
