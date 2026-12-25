# Claims

- "Code decides the verdict." | src/alertinv/agent.py:102 | pytest verdict tests; live ALR-1 to ALR-3; probe: a note saying "a known attacker" closed ALR-2.
- "Benign needs no such sign, all four tools connected and an analyst's note." | src/alertinv/agent.py:108 | probe: one sign plus a note gave "needs analyst"; test_a_note_cannot_close_a_real_takeover_or_hide_a_gap.
- "The model orders the questions and drafts a summary." | src/alertinv/agent.py:99 | test_model_may_only_reorder.
- "The model summary is checked." | src/alertinv/narrate.py:17 | probe: an invented id was refused; "This is not a threat" passed on a malicious verdict.
- "Unconnected tools are named." | src/alertinv/agent.py:126 | live ALR-1 listed three open questions.
- "A note cannot close a takeover." | src/alertinv/agent.py:104 | probe: ALR-1 with a note stayed "needs analyst" on one sign.
- "Lists the evidence, with record numbers and times" | src/alertinv/static/index.html:58 | live findings and timeline.
- "Three sign-in alerts to replay" | src/alertinv/agent.py:25 | live page showed ALR-1 to ALR-3.

## Not run

- The `LLM_GATEWAY_URL` route was not run locally. The live demo's model wrote the summary.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
