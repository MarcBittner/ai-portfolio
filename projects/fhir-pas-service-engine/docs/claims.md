# Claims and how they were checked

- "The fact lines of the notice come from the decision, not the model." | src/pas_engine/engines.py:139 | posted to /api/engine/letter with a stub gateway; fact lines matched the decision
- "The model is sent three fields." | src/pas_engine/engines.py:44 | stub gateway recorded the user message; a member name placed in the plan reason was sent as written
- "A reply is checked before use." | src/pas_engine/engines.py:124 | stub replies with a long number, $40, a guarantee, "will be covered" and "is approved" on a denial were rejected; "We will approve it" and a partial decision called denied passed
- "With no gateway set, the notice is fixed text." | src/pas_engine/llm.py:41 | no gateway, non-JSON and {} gave the template; a gateway answer of [] and a null content gave HTTP 500
- "Promotion follows a fixed order." | src/pas_engine/agentcfg.py:217 | stage and promote before validate were refused; run_eval_gate uses offline_only
- "A birth date only needs the YYYY-MM-DD shape, so 9999-99-99 passes." | src/pas_engine/pas.py:128 | ingest with birth_date 9999-99-99 was accepted
- "A wrongly shaped event can make the request fail." | src/pas_engine/bus.py:64 | event with patient as a string returned HTTP 500
- "It limits each wait on the gateway, so a reply that trickles in can take longer." | src/pas_engine/llm.py:27 | read the code: urlopen timeout is per socket operation; not measured

## Not run

- The live address is blocked by this session's network. All Try it steps were done in Chromium on a local run.
- No real model gateway was used; replies came from a stub.
- Tests ran on Python 3.13, not 3.11. The container was not built.

## Pictures

Pending. docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing kept. The trickling reply sentence rests on reading the code.
