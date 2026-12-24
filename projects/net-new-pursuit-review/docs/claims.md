# What backs the README

Each line: the sentence, where the code is, what was run.

- "The verdict comes from rules, not from the model." | src/pursuit/rules.py:21 | pytest (7 passed); browser walk with no model gives the same verdicts
- "A score needs a note." | src/pursuit/api.py:87 | sent an empty note in the browser: refused; a vague note was accepted, so the limit is stated
- "A high total is not enough to pursue." | src/pursuit/rules.py:26 | set each of the four items to zero on a full deal: verdict falls to Close the gaps
- "A trial starts only when the gate is clear." | src/pursuit/api.py:126 | browser walk with Calder; then set 9 weeks on a running trial: it kept running, so the limit is stated
- "Code checks the drafted call plan." | src/pursuit/ai.py:23 | drafts with a missing question, "$" and "%": rejected; "3 million euros" passed, so the limit is stated
- "**Rep commit** reads $5,700,000 and **Commit backed by evidence** reads $3,900,000." | src/pursuit/rules.py:55 | browser walk after Reset sample data
- "Below it, change **Usable TB** to 100 and the payback time drops from 26 months to 10." | src/pursuit/rules.py:81 | browser walk; pytest test_tco_payback

## Not run

- The live address: the network of the machine that wrote this refuses it. The steps were walked on a local server. The address comes from the root README and `catalog.json`, because the earlier project README had none.
- A real language model: the browser walk used the standard questions. The draft check was tried with drafts passed in directly.

## Pictures

- docs/main.webp and docs/after.webp are pending. They come from a script later.

## Unsure

- Nothing open.
