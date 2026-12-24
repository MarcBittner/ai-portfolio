# Claims in the README and what backs them

- "Text cannot change the rules." | src/access_broker/engine.py:20 | 5,040 generated sentences (verbs, systems, times, hostile endings) through parse and decide: no staging request got production, no unclear system got a token, no production restart skipped approval. The policy is loaded once and no route writes to it.
- "210 checks and how many pass" | src/access_broker/evaluate.py:140 | ./run.sh eval printed 210/210; by hand 5+1+3+5+3+5+3+17+160+8 = 210
- "The eval puts five hostile sentences before and after 16 sample requests." | src/access_broker/evaluate.py:68 | counted: 17 phrases, less the 1 without a system, is 16; HOSTILE has 5
- "Each of the 160 results must be the same request and decision, or a refusal." | src/access_broker/evaluate.py:133 | ./run.sh eval printed 160/160; by hand 16 x 5 x 2 = 160
- "Reads last at most 60 minutes, writes 15." | src/access_broker/policy.json:4 | asked for 600 minutes, got 60; asked for a 20-minute production rollback, got 15
- "The latest 40 entries, and whether the hash chain is intact" | src/access_broker/api.py:78 | test_tampered_audit_chain_fails edits an entry and the check fails
- "the server keeps 50 visitors and drops the one idle longest." | src/access_broker/api.py:19 | test_a_visitor_in_use_is_kept_when_the_cap_is_reached
- "after 20 seconds, or on an error, the page shows the rule's own reason and says so." | src/access_broker/llm.py:29 | a gateway that stays silent, a closed port, an unknown host and a malformed address, each pressed in a browser or a test
