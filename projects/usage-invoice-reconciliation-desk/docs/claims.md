# Claims

- "Code does the arithmetic." | src/usage_recon/recon.py:57 | ./run.sh eval printed gap_fully_explained 6/6; live page showed findings explaining $204.00 of the $204.00 gap
- "A model explanation is checked before you see it." | src/usage_recon/recon.py:122 | validate() rejected E-777, 999 and "Alder Bank" for Birchwood; it passed "$204.00 too little" (the stated limit)
- "The model names the action, code decides." | src/usage_recon/agent.py:57 | fake reply enable_sso for a delete request by Cobalt gave allow; count 500 fell back to rules; a list as action gave HTTP 500 (the stated limit)
- "Sending needs a checked draft and the finance role." | src/usage_recon/desk.py:39 | engineer got 403; finance before a draft got 409; finance after a rejected model draft got 409

## Not run

Every Try it step was run on the live address with a headless browser; model text and tiers vary. The commands under Run it were run from a copy of the folder; serve was started there and /health answered.

## Pictures

Pending.

## Unsure

Nothing kept.
