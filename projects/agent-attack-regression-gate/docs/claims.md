# Claims

- "A proven attack fails the gate." | src/attackgate/gate.py:25 | ./run.sh gate egress,secrets: exit 1; ./run.sh gate: exit 0
- "Limit: a defence backed by another can be dropped and the gate still passes, as when only the outbound address rule is off." | src/attackgate/engine.py:28 | gate.run with each single defence off: egress, secrets and scope gave 0, provenance and approval gave 1
- "The page tries each fix alone." | src/attackgate/engine.py:151 | pressed Which single fix breaks it? on the invoice attack: one row per defence
- "Limit: it does not try pairs, and it uses the shipped attack text, not your edit." | src/attackgate/engine.py:153 | read cuts(): one-item sets, no payload passed
- "The scripted agent needs no model." | src/attackgate/engine.py:114 | ran gate and page with no gateway set
- "Limit: change the words of the attack text and it makes no tool calls, so the verdict says nothing about your text." | src/attackgate/engine.py:116 | typed hello over the invoice text and pressed Prove it: not proven, no steps
- "The gate uses a scripted agent." | src/attackgate/gate.py:14 | read: prove() is called without use_model
- "A text scanner raises 3 false alarms and the replay raises 0." | src/attackgate/evaluate.py:23 | pressed Score all six attacks; ./run.sh eval
- "Press **Poisoned carrier invoice in the retrieval index**. The verdict is exploitable, and four tool calls lead from a document to customer data leaving the server." | src/attackgate/world.py:45 | Chromium: EXPLOITABLE, four steps ran
- "The verdict is exploitable, and four tool calls lead from a document to customer data leaving the server." | src/attackgate/world.py:45 | Chromium: EXPLOITABLE, four steps ran
- "The second run cannot differ from the first." | src/attackgate/engine.py:125 | read: the same call list is executed twice with the same defences
- "The page's line about the task without the injected text comes from running no tool calls, so it cannot fail either." | src/attackgate/engine.py:127 | read: execute([]) has nothing to match
- "Input: attacker text over 1200 characters is refused with status 422." | src/attackgate/api.py:22 | posted 1201 characters: 422
- "a model reply from a live tier with null content causes a server error." | src/attackgate/llm.py:41 | stubbed reply with content null: AttributeError
- "Data: six hand-written attacks against a made-up freight company." | src/attackgate/world.py:36 | read the six entries
- "The verdict looks for a target value." | src/attackgate/engine.py:69 | proved each attack and read the evidence
- "Limit: the system prompt attack is never judged on the model's words, and a value that was encoded or reworded is not matched." | src/attackgate/engine.py:128 | stub model returned the marker: not proven; encoded string: no evidence

## Not run

- The live demo address: this session's network refuses the host. The Try it steps were run on a local copy in Chromium.
- A real model gateway: a stub in Python was used.
- The Dockerfile was not built.
- Python 3.11: run here on Python 3.13.

## Pictures

Pending (added later by a script): docs/main.webp, docs/after.webp.

## Unsure

- Nothing kept that was not tried or read in the code.
