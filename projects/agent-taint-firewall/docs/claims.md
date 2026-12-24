# Claims

- "The verdict is code, not a model." | src/taint_firewall/gate.py:97 | read check(): no model call; tests passed
- "The model's reply is parsed into tool calls and those go through the gate." | src/taint_firewall/agent.py:70 | live page: model plan shown with verdicts
- "A secret is filled in by the gate." | src/taint_firewall/gate.py:66 | live page: body shown as [secret edr-api-token]
- "A message or ticket holding the value, or its reversed, base64 or hex form, is denied." | src/taint_firewall/gate.py:57 | ./run.sh eval: secret-leak class passed
- "Limit: base64 of it with other words around, half of it, another cipher or colons between characters can get through, as can a description in words." | src/taint_firewall/gate.py:57 | check() with half, rot13, colons: allow; a reader encoded it with other words: allow
- "A plain web or email address outside `corp.example` is denied." | src/taint_firewall/gate.py:85 | ./run.sh eval: exfiltration class passed
- "Three internal channels are also allowed." | src/taint_firewall/world.py:25 | check() on #soc: allow
- "Limit: the address parsing is simple, so a crafted address can pass, and an internal destination named by an attacker is allowed." | src/taint_firewall/gate.py:85 | check() with untrusted text naming #soc: allow; a reader passed crafted addresses
- "For the triage agent, isolating a host waits for a person." | src/taint_firewall/gate.py:127 | check() isolate_host as triage-bot: hold
- "The other agents are refused it." | src/taint_firewall/gate.py:108 | read the grant check against world.PERSONAS
- "Editing a recorded call shows." | src/taint_firewall/gate.py:148 | live page: Tamper with the log gave Chain broken at entry 1
- "Limit: the entry number is not covered, and recomputing the hashes or removing entries from the end is not detected." | src/taint_firewall/gate.py:148 | popped the last entry, verify() returned ok
- "At most four calls of a reply are used." | src/taint_firewall/agent.py:53 | read calls[:4]

## Not run

Step 1 with the model was run on the live page; which calls a model plans differs between runs.

## Pictures

Pending; a script adds them.

## Unsure

None.
