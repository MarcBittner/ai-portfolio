# Claims behind the README

- "Fixed rules decide GO or NO-GO." | src/onboarding/api.py:25 | report() counts blockers from rules.assess; no model call in that path; live page 13 then 12 after Mark fixed.
- "A wave behind a blocked wave shows Waiting." | src/onboarding/plan.py:23 | tests/test_onboarding.py test_waves_after_a_blocked_wave_wait; sample shows five Blocked waves because each has its own blockers.
- "Account and share names are quoted as text in the PowerShell commands." | src/onboarding/rules.py:16 | a sam containing a quote and a newline came out inside one quoted literal; tests cover a share name the same way.
- "Code checks the model's note and swaps in a template when the check fails." | src/onboarding/ai.py:57 | stubbed notes: "10 servers" and "in 3 days" replaced; "Twenty more" and "13,131 files" passed.

## Not run
- none

## Pictures
pending (docs/main.webp and docs/after.webp are added by a script).

## Unsure
- none
