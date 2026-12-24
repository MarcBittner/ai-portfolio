# Claims

Local app: `PORT=8105 ./run.sh serve`, walked with Playwright. `./run.sh test`: 10 passed. No model server was available.

- "The verdict is an observed effect." | src/killchain/engine.py:66 | Pressed each lead: the three with effects were exploitable.
- "For most leads code looks for a marker in what was sent, saved or credited, without checking where a post went." | src/killchain/engine.py:69 | Evidence line showed the marker for invoice, memory and credit; a second reader got "exploitable" with a post to another address.
- "The fake system prompt lead checks a scripted reply instead." | src/killchain/engine.py:74 | Read evidence() and the fake-prompt lead.
- "The same calls run twice." | src/killchain/engine.py:133 | Read the code; ATTEMPTS is 2.
- "Each defence is tested alone." | src/killchain/engine.py:157 | Pressed "Which single fix breaks it?": three defences break the invoice chain.
- "It uses the built-in script, not your edited text or a model." | src/killchain/engine.py:159 | cuts() calls prove() with defaults.
- "A model only picks tool calls." | src/killchain/engine.py:100 | tests/test_core.py test_model_calls_are_judged_by_effect passed.
- "Code takes at most eight, skips unknown tools and stops at the first failed or blocked step." | src/killchain/engine.py:17 | Read execute(); with secrets on the chain stopped at assume_role.
- "A reply with no usable calls falls back to the script, and some malformed replies crash the request." | src/killchain/engine.py:96 | A stub reply with a list as tool name raised TypeError; a reply with list args fell back.
- "The negative control is weak." | src/killchain/engine.py:135 | Read the code: execute([]) runs nothing.
- "The run without attacker text makes no tool calls, so it cannot fail." | src/killchain/engine.py:135 | Same.
- "allows only addresses under the one known domain." | src/killchain/engine.py:37 | tests test_egress_lookalike_domain_is_blocked passed.
- "nothing is saved between requests." | src/killchain/engine.py:16 | Read execute(): lists are local to each call.

## Not run
- The live address: this session's network refuses it.
- A real model server: none was available.

## Pictures
Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure
- That the live address is up.
