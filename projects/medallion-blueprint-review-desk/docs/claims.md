# Claims

- "Findings come from written rules." | src/blueprint/domain.py:65 | posted the samples with no gateway: the findings matched each sample's labels
- "Ten checks in `domain.py` compare the settings in the blueprint." | src/blueprint/domain.py:65 | counted the add() calls in check(): ten codes
- "Any text in `dq_checks` passes, including "none"." | src/blueprint/domain.py:79 | posted the clean sample with dq_checks = none: no findings
- "The model gets finding codes, not the blueprint." | src/blueprint/domain.py:120 | logged the request at a stand-in gateway: instructions, codes and fix lines only
- "The limit: text that is not valid INI puts a short piece of itself in the request." | src/blueprint/domain.py:63 | posted "SECRETLINE customer acme": the stand-in gateway received 'SECRETLINE customer
- "A made-up fix code is not applied." | src/blueprint/engine.py:28 | stand-in plan with made_up: listed as rejected, not applied
- "The fixed blueprint is checked again." | src/blueprint/engine.py:65 | stand-in plan with two of three codes: the rule table repaired the third, none left
- "The limit: a flat gold layer with no `surrogate_keys` line can end with one finding left." | src/blueprint/domain.py:90 | posted "[x]" with one unrelated key and no gateway: one finding left after the fixes
- "It works without a model." | src/blueprint/engine.py:59 | ran with no gateway and with a stand-in answering tier offline: rule table used
- "The limit: a reply from a live tier with null text causes a server error." | src/blueprint/engine.py:11 | stand-in returned content null: status 500
- "You see three findings: raw data is overwritten, the reporting tables are flat and no grain is declared." | src/blueprint/domain.py:147 | Chromium: bronze_mutable, flat_gold, no_grain
- "A blueprint here is a short settings file in the INI style." | src/blueprint/domain.py:52 | read the parser
- "It describes three layers of data: raw ("bronze"), cleaned ("silver") and business-ready ("gold"), plus access and cost settings." | src/blueprint/domain.py:122 | read the sample
- "Input: text over 8,000 characters, or a blank box in the page, is refused with status 422." | src/blueprint/api.py:17 | posted 9,000 extra characters and blank text: 422 both
- "Text that is not valid INI returns a server error." | src/blueprint/domain.py:100 | posted "hello there": status 500
- "Eval: six labelled samples, with one positive case for each of the ten kinds of finding." | src/blueprint/domain.py:142 | Run eval: 6/6, ten rows each with tp 1
- "The gate passes when each sample's findings match its labels and the rule table leaves each sample clean." | src/blueprint/engine.py:92 | Run eval: gate pass; read the condition

## Not run

- The live demo address: this session's network refuses the host. The Try it steps were run on a local copy in Chromium.
- A real model gateway: a local stand-in was used.
- The Dockerfile was not built.
- Python 3.11: run here on Python 3.13.

## Pictures

Pending (added later by a script): docs/main.webp, docs/after.webp.

## Unsure

- Nothing kept that was not tried or read in the code.
