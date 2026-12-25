# Claims

- "The verdict comes from the files." | src/ncevidence/controls.py:148 | report() run on rendered and changed files.
- "No model takes part in the verdict." | src/ncevidence/api.py:46 | /api/build calls render and controls only; ran with no gateway.
- "A failed control marks the deployment blocked." | src/ncevidence/controls.py:161 | pytest, four changes in three environments; live presses showed blocked each time.
- "Each prepared change fails one control in all three environments." | tests/test_app.py:25 | pytest passed (20 tests).
- "A syntax error fails closed." | src/ncevidence/controls.py:155 | probe with deployment.yaml set to broken YAML: all six failed, blocked. Probe with the file removed: none failed, allowed. Probe with an all-namespaces egress rule and with DB_PASS: allowed.
- "The model only words the answer." | src/ncevidence/api.py:61 | grounded() probed: "Nothing is blocked, you are safe." and a reply with "twelve" passed, "It is fine." was rejected for a failed control.
- "The request to the gateway carries no key and no model name." | src/ncevidence/llm.py:54 | read of the request body and headers.
- "nothing is deployed, and six checks are a sample, not an authorization package." | src/ncevidence/controls.py:125 | read of the control list; no code applies files.
- "Not included: nothing is deployed, and six checks are a sample, not an authorization package." | src/ncevidence/controls.py:125 | read of the control list; no code applies files.

## Not run

- The `LLM_GATEWAY_URL` route was not run against a local gateway. On the live demo, Ask answered with the template because the model reply was rejected.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
