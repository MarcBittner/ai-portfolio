# Claims

- "Keyword rules go first." | src/contentops/enrich.py:64 | live demo: Ridgeline tags came from keyword rules; the crew note matched none and the model was asked
- "Its answer counts only if its first run of letters a to z is one of the ten allowed tags, and an editor must then confirm it." | src/contentops/llm.py:41 | live demo: model tag footwear on the crew note, publish blocked until Confirm tags; pytest -q: 20 passed
- "A model summary is checked for numbers." | src/contentops/llm.py:37 | python -m contentops.evaluate: grounding 1.0; grounded("Tested for twelve years", "x 1") returned True
- "Claim patterns block publishing." | src/contentops/publish.py:45 | live demo: Summit Jacket blocked with claim reasons
- "Other phrasings, such as \"100 percent\", pass, and the SEO title is not scanned by itself." | src/contentops/publish.py:45 | claim_findings on "100 percent waterproof, never ever leaks" returned []; gate() with seoTitle "Guaranteed for a lifetime" returned no reason
- "A person approves." | src/contentops/publish.py:47 | gate() with approved_by " x " passed; live demo approval error when empty
- "Six sample articles, a model on or off box and a reset button" | src/contentops/data.py:3 | SEED has six entries; live demo list
- "Tag recall is 0.875 against a gate of 0.85." | src/contentops/evaluate.py:12 | python -m contentops.evaluate: tag_recall 0.875 PASS; live Run eval showed the same

## Not run

- A model gateway on this machine: none here. The model steps were seen on the live demo only.
- The run block's last command was run on another port (9321) for /health.

## Pictures

pending

## Unsure

