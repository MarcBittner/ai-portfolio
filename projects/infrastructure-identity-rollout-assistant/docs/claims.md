# Claims

- "The model explains, code decides." | src/idrollout/llm.py:72 | test_llm.py passed; read explain()
- "A model reply with ordinary digits that are not in the facts is replaced by a template." | src/idrollout/llm.py:83 | read explain() and grounded()
- "Ready depends on the checks and the example logins." | src/idrollout/engine.py:16 | all six customers probed
- "The generated configuration is marked ready when the static checks find nothing and each example gives the expected result." | src/idrollout/validate.py:57 | an inventory with samples removed was still marked ready
- "A fix is re-checked before it is marked verified." | src/idrollout/diagnose.py:110 | all fixes on the four faulty customers verified
- "In a deployed configuration, an unexplained failure is reported, not guessed." | src/idrollout/diagnose.py:116 | flipped one expected result on the healthy customer: UNEXPLAINED, no fix
- "Scores the diagnosis on six invented customers against stored answers." | src/idrollout/data.py:21 | the Eval tab listed them

## Not run

- The live address: this session's network refuses it, so the steps were done in Chromium on a local copy.
- With a real model: none was available. Model replies were stubbed in tests.

## Pictures

- `main.webp` and `after.webp` are pending. The older `screenshot.png` is no longer linked.

## Unsure

- That the live address serves this code.
