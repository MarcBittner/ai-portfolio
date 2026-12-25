# Claims

- "The verdicts come from code." | src/itgd/api.py:69 | /api/drift, /api/lifecycle, /api/blast and /api/token run with LLM_GATEWAY_URL unset; all returned verdicts.
- "Python rules produce the findings, operations, gate verdicts and token results." | src/itgd/drift.py:28 | Walked the five tabs in a browser with no gateway.
- "The rules have limits: an app or policy that exists live but not in the baseline is not flagged." | src/itgd/drift.py:45 | Added an ownerless app and an SMS-only policy to a live snapshot: still 8 findings.
- "A model draft is checked before it is marked as passed." | src/itgd/api.py:49 | Stub gateway replies.
- "Its digits must appear in the facts the code supplied and the draft must contain a key term such as the subject or verdict." | src/itgd/narrate.py:38 | Stub replies with 99, u99, and "Please tidy up." were rejected.
- "Number words and people's names are not checked, and a rejected draft with text is still shown, marked "Rejected"." | src/itgd/static/index.html:89 | Stub reply "Bob says nine users are affected" passed; rejected replies came back with their text.
- "A change that locks out an emergency account gets "block"." | src/itgd/blast.py:33 | Simulated push only: block, bg1 and bg2.
- "Otherwise, locking out more than 10% of the 15 active accounts gets "stage", with a rollout plan." | src/itgd/blast.py:35 | WebAuthn only: 7 of 15, stage with 4 weeks.
- "For the session-length change it locks out nobody." | src/itgd/blast.py:15 | Session change: 0 of 15, allow.
- "The desk runs without a model." | src/itgd/api.py:46 | Ran with no gateway and with a stub answering x_tier offline.
- "A broken reply, such as one with no choices, is not handled: the page waits, then gives up." | src/itgd/gateway.py:30 | Stub replied {"choices":[]}: IndexError in the job thread, job stayed pending.
- "Eight findings appear, one of them an AI agent holding permissions it should not have." | src/itgd/tenant.py:89 | Pressed the button: 8 findings, F8 support-copilot.
- "Text you paste into the token debugger is checked by the server and is not sent to the model." | src/itgd/narrate.py:10 | Read the code: a ticket is built from a finding id, change id or sample id only.
- "SAML with a DOCTYPE or over 8,000 characters is refused, and so is a JWT over 4,000 characters." | src/itgd/tokens.py:100 | Posted a DOCTYPE and an 8,007 character body: 422. JWT limit read at src/itgd/tokens.py:191.
- "Signatures are not verified cryptographically: a made-up signature value passes." | src/itgd/tokens.py:115 | Changed the signature text of both healthy samples: no cause reported.

## Not run

- All Try it steps on the live address: this network refuses the host. Run against a local server instead, with a headless browser.
- A real model gateway: a local stub stood in.

## Pictures

Pending. A script adds them.

## Unsure

None.
