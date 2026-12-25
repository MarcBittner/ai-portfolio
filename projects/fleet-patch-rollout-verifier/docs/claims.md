# Claims checked

- "A model reply is checked before it is shown as the answer." | src/rollout/engine.py:197 | stub gateway on a local port: a wrong number gave the template in the simulated case; "Tenant t5 has no FIPS problem", "Three hundred hosts" and "5 hosts" were accepted
- "A failed check shows the built-in text." | src/rollout/engine.py:197 | no gateway and the simulated wrong answer showed the template; stub replies with no choices and null content gave status 500
- "The plan is refused when a wave is too wide." | src/rollout/engine.py:81 | pressed Try all at once, then Approve plan: refused with 100% and all six tenants
- "Agent reports are not treated as proof." | src/rollout/analyse.py:12 | ran all waves and Verify: 92.9% reported, 73.2% verified, five findings
- "A fix needs approval, and a large one is refused." | src/rollout/engine.py:181 | apply before approve gave 409; approving the 8-host image change gave 409; its canary applied and the finding stayed
- "Press Verify. The agents report 92.9% patched, the check finds 73.2%, and five findings are listed." | src/rollout/analyse.py:29 | walked in a browser
- "The verified share rises to 78.6%." | src/rollout/analyse.py:29 | walked in a browser: approved and applied the FIPS_DRIFT change
- "Staged waves add up to about 5%, 20%, 45%, 70% and 100% of hosts in scope." | src/rollout/waves.py:8 | staged plan showed waves of 3, 8, 14, 14 and 17 of 56
- "On four development and four other seeds it finds 20 of 20 planted problems in each set." | src/rollout/evaluate.py:12 | python -m rollout.evaluate
- "A view that trusts the agents finds 4 of 20." | src/rollout/evaluate.py:40 | python -m rollout.evaluate, baseline_recall 0.2

## Not run

- The live demo address: this session's network refuses the host. The Try it steps were walked in a browser against the app run locally.
- Docker build and run.

## Pictures

- docs/main.webp and docs/after.webp: pending.

## Unsure

- None.
