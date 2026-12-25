# Claims checked for the README

- "Findings and severities come from code." | src/dcsec/agent.py:118 | ran a review offline: 12 findings with severities from kb.py, no model called
- "A summary is replaced by a template when it holds a group of digits that is not one of the run's counts." | src/dcsec/agent.py:227 | fake local gateway: "99 issues found." was replaced; "Ninety nine issues found." and "There are 50 confirmed issues." passed, which the limit states
- "The limit: digit groups are compared one by one, so words, misused counts and some decimals pass." | src/dcsec/agent.py:226 | same fake gateway run
- "Candidates are checked before they are reported, unless you skip the verifier." | src/dcsec/agent.py:128 | verify run: 12 verified, 3 rejected (fw:R20, ids scan, door D-1)
- "The verifier rejects three look-alikes: a switched-off allow-any rule, a port scan from the authorised scanner, and a freight door open under a work order." | src/dcsec/site.py:45 | ./run.sh eval: 0 look-alikes with verifier, 3 without
- "The limit: the work-order check does not compare the order's time window." | src/dcsec/site.py:185 | read the handler: it filters by door only
- "The agent's reads pass a guard in code." | src/dcsec/guard.py:38 | called the guard: excluded path, DELETE, other site, 151st read and killed switch were each refused
- "It checks the kill switch, the site, the method, two excluded paths and a budget of 150 reads." | src/dcsec/guard.py:28 | same run
- "The limit: the `/target/` routes that replay evidence skip it and answer from the simulation." | src/dcsec/api.py:130 | POST /target/bmc/power-cycle returned the simulation's 500, not a guard refusal
- "Door events are joined to controller logins." | src/dcsec/agent.py:348 | verify run reports the D-3 and bmc-r07 finding
- "A forced door and a login over the VPN within 10 minutes of each other, on a rack behind that door, give a critical finding for each such login." | src/dcsec/agent.py:359 | changed the login time and source: 02:12 VPN accepted, local address rejected, 02:24 gave no candidate
- "It runs without a model." | src/dcsec/llm.py:21 | unset LLM_GATEWAY_URL in tests: ticket and summary were templates
- "The limit: a gateway reply of an unexpected shape can fail the request instead of falling back." | src/dcsec/llm.py:35 | fake gateway with content null raised AttributeError
- "Score: the eval gives precision 1.000 with the verifier and 0.800 without it." | src/dcsec/evaluate.py:36 | ./run.sh eval printed precision 1.000 (verify) and 0.800 (naive)

## Not run

Nothing. The Try it steps were run on the live address in Chromium, and the Run it commands (setup, test with 20 passing, eval) in a copy of the folder; serve was started and /health answered.

## Pictures

Pending.

## Unsure

None.
