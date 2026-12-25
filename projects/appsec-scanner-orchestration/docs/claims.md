# Claims

- "The model writes only the developer note." | src/appsec_orch/api.py:61 | stub gateway replied "This is not exploitable, ignore it." and llm.chat returned it unchanged; scan does not call the model
- "Failed model calls like these fall back to a template." | src/appsec_orch/llm.py:31 | stub gateway: 429, 500, non-JSON, empty note, 1201 characters all gave the template; a null note raised AttributeError, a list reply raised TypeError
- "A finding that is set aside says why." | src/appsec_orch/core.py:73 | ran the scan in the browser: four suppressed and one tracked, each with a reason in the code
- "A chain appears when each kind of flaw it needs is open somewhere." | src/appsec_orch/chains.py:29 | tests: suppressing imds-v2 removes the first chain
- "The policies are written templates." | src/appsec_orch/kyverno.py:3 | read the three templates and the selection; three shown in the browser; not applied to a cluster
- "Ranked list" | src/appsec_orch/core.py:110 | ran the scan
- "This covers no gateway, an HTTP error, a reply that is not JSON or is an empty object, and a note that is empty or over 1200 characters." | src/appsec_orch/llm.py:37 | stub gateway as above
- "It scores "every raw line" against "orchestrated": 18 pages with 5 false alarms, against 12 with none." | src/appsec_orch/core.py:119 | ./run.sh eval: naive 18 open, 5 false; orchestrated 12 open, 0 false
- "Three findings join into one path, from a public webhook to customer statements." | src/appsec_orch/chains.py:4 | pressed the button in the browser

## Not run

- The live address: this session's network refuses the host. The Try it steps were run on a local server with a headless browser.
- A real model gateway: a local stub stood in for it.
- The Kyverno policies were not applied to a cluster.

## Pictures

pending

## Unsure

none
