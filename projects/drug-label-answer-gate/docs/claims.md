# Claims

- "Code checks drafted sentences against the label." | src/labelgate/assistant.py:76 | app showed the per-sentence table; a fake model reply lost its invented sentence in pytest
- "A sentence needs 75% of its key words in one retrieved label sentence, its digits there too, and a matching use of not, no, never, don't, cannot or can't." | src/labelgate/grounding.py:32 | pytest wrong number and flipped negation cases
- "The limit: a fragment with under two key words is discarded, and spelled-out numbers are not compared." | src/labelgate/grounding.py:13 | check() passed a sentence saying ten mg; "No. Yes." were not listed
- "Off-label and side-effect asks get fixed wording." | src/labelgate/assistant.py:60 | pressed both buttons in the app
- "No model writes these replies." | src/labelgate/assistant.py:60 | the page showed "fixed approved wording (no model)"
- "The limit: a question can be misrouted, and nothing is sent to a liaison or safety team." | src/labelgate/assistant.py:60 | the branch only returns text
- "Some safety reports are caught by a rule." | src/labelgate/router.py:72 | "My patient got a rash" routed by safety rule
- "A listed event word together with a phrase such as \"my patient\" or \"she\" routes to drug safety." | src/labelgate/router.py:77 | route() on "My patient got a rash" and "The patient had a seizure"
- "Some identifiers are removed before routing." | src/labelgate/assistant.py:56 | side-effect sample showed the phone removed
- "Patterns cover email, phone, record number and date of birth." | src/labelgate/assistant.py:37 | redact() on a test line
- "The limit: names and other formats pass." | src/labelgate/assistant.py:37 | redact() kept "John Smith", "3-4-1960" and "(555)"
- "A weak release is marked blocked." | src/labelgate/evals.py:58 | ran candidates A to D in the app
- "Each measure has a floor and may not fall more than 2 points under production." | src/labelgate/evals.py:61 | read the condition and MAX_DROP
- "The limit: the gate runs the offline writer, so it says nothing about a live model." | src/labelgate/evals.py:28 | answer() is called without live
- "Eval set: 24 questions and five measures." | src/labelgate/data.py:25 | the gate table showed 24 questions and five rows
- "Hand labels: the checker agrees with 12 of 13 and blocks one true paraphrase." | src/labelgate/grounding.py:49 | the app's third panel
- "Limits: the label has 13 short sections, and a question is capped at 400 characters." | src/labelgate/data.py:5 | counted PASSAGES; read AskIn

## Not run

- Live address: refused by this session's network, so the Try it steps were run on a local server of the same code.
- A real model gateway: not available.

## Pictures

Pending. A script adds them.

## Unsure

Nothing.
