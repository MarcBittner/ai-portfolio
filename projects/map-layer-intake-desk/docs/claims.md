# Where the README's claims are checked

- "Two readings fit." | web/src/diagnose.test.ts:71 | vitest: the water file fits NAD83 and NAD27, both without the minus sign
- "The points look right but sit 95 m off, because they are in NAD27." | web/src/workspace.test.ts:50 | vitest: the headline is computed from the file
- "Its label says degrees, but the numbers are State Plane feet, so nothing can be drawn." | web/src/diagnose.test.ts:34 | vitest: the label is found wrong and system 2225 fits; pressed through in Chromium
- "Press **Correct and add 5 sites, hold 1**." | web/src/App.test.tsx:22 | vitest: the whole guided path is pressed by these button names
- "Press **Correct and add 6 sites**." | web/src/App.test.tsx:24 | vitest: the same guided path
- "Press **Mark as returned to sender**, **Load the corrected file**, then **Accept and add 4 sites**." | web/src/App.test.tsx:29 | vitest: the same guided path
- "Press **Correct and add 6 sites, hold 1**: only the site whose answer depends on the choice waits." | web/src/diagnose.test.ts:71 | vitest: WS-03 alone is held
- "A reading fits when 80% of the points land in the area and the sites already on the map agree within 15 m." | web/src/diagnose.ts:20 | read from the limits the rule uses; vitest: the four office files
- "Uncertainty comes from the scatter measured in that file, at least 5 m, or 15 m with fewer than three known sites." | web/src/diagnose.ts:128 | vitest: the rule for one point, by hand
- "The tests compare NAD27 shifts, 367 projected systems and the final list with those answers." | web/src/readings.test.ts:17 | vitest: answers.json holds 367 systems, each within 10 cm
- "A file of yours more than 5 km from it stays off the list; download its corrected points instead." | web/src/workspace.test.ts:112 | vitest: a Texas file leaves the list at 14 sites
