# Claims: drone-radar-field-test-desk

Run on a local copy with the printed commands (13 tests passed) and a Chromium walk of the page.

- "The required range follows from the operator's needs." | src/radardesk/analysis.py:32 | Warning time 60 gives 2800 m; 180 changed the trade study to "No candidate meets all five" and the open field from Verified to Failed
- "A few lucky passes do not close a requirement." | src/radardesk/analysis.py:167 | 5 of 5 at 3000 m: "Not enough data", interval 0.65 to 1.00. With 1 hit of 60 at 4000 m the open field stayed Verified, so the README names the limit
- "A pass is not guessed from shorter flights." | src/radardesk/analysis.py:157 | Log with only 100 of 100 at 1000 m: "nothing flown at 2800 m or beyond"
- "Flights measure the real signal loss." | src/radardesk/analysis.py:123 | Page: planned 6 dB, flights fit 15.0 dB. The test recovers a known 7 dB loss to within 0.1
- "The desk finds the extra loss that best explains the hits and misses, which came to 15 dB behind the treeline against 6 dB planned." | src/radardesk/analysis.py:123 | Page: "Plan assumed 6 dB, the flights fit 15.0 dB"
- "The other two each miss at least one." | src/radardesk/analysis.py:69 | Page: Radar B fails REQ-1; Radar C fails REQ-2 and REQ-5
- "Press **Restore sample log**, then open **Model export (SysML v2 style text)** to see the requirements and the flights that test the first one." | src/radardesk/analysis.py:217 | Printed the export: five requirements, three flights, each with "verify 'REQ-1'"
- "Drone speed, warning time and keep-out distance set the range that both the comparison and the flight verdicts are judged against. The other four inputs do not change the verdicts." | src/radardesk/analysis.py:32 | Scaled each of the seven inputs by 0.25 to 10 on the sample log. The three changed the required range each time; the other four left the range and the verdicts as they were

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
