# Claims checked for README.md

- "The model proposes, code decides." | src/devgate/api.py:124 | pytest test_model_proposal_is_still_policed; live model call judged T1
- "A model returns a tool name and arguments, and `decide` judges them against the agent, server state and session." | src/devgate/domain.py:132 | same test
- "Tool names, descriptions and schemas of reviewed servers are hashed when the app starts and compared when a call is decided." | src/devgate/domain.py:57 | live Tamper on repo: fingerprint changed, next call S2
- "A role needs an open ticket, at most 60 minutes, and approval from the security team." | src/devgate/domain.py:156 | live c and d; lee refused, sam accepted
- "The limit: it judges the first 200 characters, a bare address such as 8.8.8.8 after `curl` passes, and other spellings slip by." | src/devgate/gateway.py:59 | second reader: padded command passed; curl 8.8.8.8 allowed
- "A host the pattern finds that is not on a short list is denied, and so is a command its credential pattern matches." | src/devgate/domain.py:146 | live step b: E1 and E2
- "The first is allowed with patient fields masked." | src/devgate/gateway.py:85 | live step a
- "Seven prepared calls and a **Start over** button" | src/devgate/static/index.html:45 | counted on the page
- "A production deploy can be approved by any listed person but the agent's owner." | src/devgate/gateway.py:106 | script: kim approved a prod deploy
- "It holds up to 100 entries, in memory, and **Start over** clears it." | src/devgate/gateway.py:45 | pytest test_log_chain_detects_tampering

## Not run

- none of the Try it steps: all five were run on the live address with Chromium (step 5 with the default task text)

## Pictures

pending

## Unsure

none
