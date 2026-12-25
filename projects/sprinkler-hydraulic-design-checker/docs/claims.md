# Claims

- "The arithmetic is code." | src/shdc/hydraulics.py:132 | read the file: no model import; /api/calc on the three samples with no gateway
- "The text rules win a disagreement." | src/shdc/parse.py:121 | read to_params; pytest
- "Review wording is screened for new numbers." | src/shdc/review.py:65 | read word_review; pytest
- "It runs without a model." | src/shdc/parse.py:128 | ticked the box with no LLM_GATEWAY_URL; the note "model not used: no gateway configured" showed
- "A warning under 5 psi." | src/shdc/hydraulics.py:13 | read
- "The screen compares plain digits, so signs, exponents, leading points, thousands commas and number words slip by, and the digits 0 to 4 pass." | src/shdc/review.py:62 | read

## Not run
- Live address: none answers (the .dev and .demo names return 404 or redirect to the repository), so every step was run on a local server with headless Chromium.
- A real gateway: none configured here.

## Pictures
pending

## Unsure
none
