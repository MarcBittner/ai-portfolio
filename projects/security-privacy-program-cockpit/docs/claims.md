# Claims checked for this README

- "The rules are code." | src/spp/engine.py:31 | pytest; live demo refusals for a 200-day acceptance and an outright approval
- "The model only phrases the summary." | src/spp/engine.py:269 | read build_prompt and the summary route
- "It is given five computed figures." | src/spp/engine.py:263 | read board_facts
- "The draft is screened." | src/spp/engine.py:278 | pytest; live demo draft accepted
- "A rejected draft stays out of the memo." | src/spp/api.py:182 | read the summary route: only an accepted result is stored
- "In memory, one workspace per page load, 60 kept" | src/spp/api.py:16 | read new_ws
- "Control value: operating with evidence up to 180 days old counts in full, older evidence half, designed but not proven 0.4, a gap nothing." | src/spp/engine.py:16 | read effectiveness; pytest
- "likelihood times impact, reduced according to the strength of the linked controls, then rounded up. Above 8 needs a decision." | src/spp/engine.py:31 | read residual
- "Request deadlines: CCPA/CPRA 45 days, GDPR and PIPEDA 30, other US states 45" | src/spp/seed.py:71 | live demo request table footnote

## Not run

- Docker image: not built on purpose.

## Pictures

Pending, added by script.

## Unsure

None.
