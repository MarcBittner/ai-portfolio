# Claims in the README and what was run

The app was run locally from this folder with uvicorn and driven with Chromium.

- "Live model result falls from 49% to 34%, and Drift since training marks Run distance and Share from the new hub as drifted." | src/promodesk/desk.py:48 | Reset, then Load next week four times: 49% at week 10, 34% at week 14, PSI 0.77 and 3.78
- "It finds 54% of the late parcels and is still blocked, because the scan delay is only known once the van is on the road." | src/promodesk/desk.py:174 | gate output: "54% against 34%", first gate failed, the other three passed
- "It fails two gates: old weeks teach it nothing about the new hub." | src/promodesk/desk.py:26 | gate output: 34% against 34%, and off by 10.2 points with limit 5
- "The four gates pass, and Note for the client recommends the release." | src/promodesk/desk.py:253 | gate output: four passes; the note says "Recommendation: release version 4"
- "The live result rises to 46%." | src/promodesk/desk.py:200 | Promote to champion at week 14: 46%; Roll back restored version 1
- "A new model goes live only after four gates pass." | src/promodesk/desk.py:207 | posted to /api/promote after a failed gate, before any gates and with gates of an older challenger: 409 each time; tests test_bad_challengers_are_blocked and test_promotion_needs_gates_from_the_current_week
- "Inputs recorded on the road are refused." | src/promodesk/desk.py:28 | leaky recipe blocked at week 14; the check compares column names only, which is the limit
- "It stops the best-looking model in the demo." | src/promodesk/desk.py:24 | at week 14 the scan delay model found 54%, the hub model 46%, the refit 34%
- "The test week is held back from training." | src/promodesk/desk.py:165 | the registry showed weeks 10 to 13 for models trained at week 14; training again at the same week worked, which is the limit
- "The score counts what dispatchers can act on." | src/promodesk/desk.py:19 | read caught(): it scores the 20% that can be called
- "It is the share of all late parcels that fall in the riskiest 20%, not a general accuracy figure." | src/promodesk/desk.py:51 | ran caught() on 100 made-up parcels, 40 late, 10 of them in the top 20: 0.25
- "Undoing a release is one step." | src/promodesk/desk.py:221 | Roll back restored version 1, then the button was disabled
- "Limits: in week 11 even the recipe with hub features fails, because it has not seen the hub yet." | src/promodesk/desk.py:179 | trained the recent recipe in each week from 11 to 18: week 11 failed (41% against 42%), weeks 12 to 18 passed

pytest: 7 passed.

## Not run

- The live address and the badge addresses: this network refuses them. The Try it steps were done on a local run instead.
- The Docker image was not built; its start was read in start.sh.

## Pictures

Pending. Suggested: main.webp is the top of the page at week 14; after.webp is the Release gates part after step 2.

## Unsure

None.
