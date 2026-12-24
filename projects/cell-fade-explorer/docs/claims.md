# Claims: cell-fade-explorer

Runs were local: the app from the Run it block, driven with a headless Chromium. Tests: 10 passed on Python 3.13.18 and 3.11.18, 5 passed in Jest on Node 22.

- "The line above the voltage chart reports a sudden dip of 407 mV and says the chart draws it." | src/cellfade/signals.py:49 | app: "Drawing 2,000 of 87,846 samples. Sudden dip of 407 mV at 6187.7 s, and this chart draws it."
- "The deepest dip stays on the chart." | src/cellfade/signals.py:78 | app: B-02 cycle 212 at the default setting, 407 mV drawn; `test_min_max_keeps_a_short_dip_that_every_nth_misses`
- "The default setting keeps the lowest and highest reading of each bucket, so a dip of three readings is drawn from a cycle of 87,846." | src/cellfade/signals.py:87 | app: the readout names 87,846 samples in the cycle
- "A second, smaller dip in the same bucket can be lost: one of 200 mV, placed 3 seconds after the main one, was." | src/cellfade/signals.py:87 | lowered one reading by 0.2 V, 30 readings after the main dip of a sample trace: `min_max` kept the main dip and dropped the second
- "The page says when a chart hides the dip." | web/src/logic.ts:17 | app: Every Nth sample shows "This chart is hiding it (0 mV drawn)"
- "It follows one dip per window and ignores those under 50 mV." | web/src/logic.ts:13 | read `sharpest_dip`: one argmax; A-03 cycle 341 shows "No sudden voltage dip in this window"
- "Zooming brings the raw readings back." | src/cellfade/signals.py:80 | app: Zoom to the dip shows "Drawing 401 of 401 samples"
- "Thinning happens on the server, to at most 2,000 points for the page." | src/cellfade/schema.py:75 | app: 2,000 and 1,997 points drawn for the whole cycle at the two settings
- "A window of 199 seconds came back whole." | src/cellfade/schema.py:99 | GraphQL: 0 to 199 s gave 1,991 of 1,991 readings
- "One of 400 seconds was thinned again." | src/cellfade/schema.py:103 | GraphQL: 0 to 400 s gave 1,999 of 4,001 readings
- "A knee needs a clear change of slope." | src/cellfade/signals.py:115 | app: knees at 341, 421 and 261 where the seed bends at 340, 420 and 260, none on the straight cells
- "A gentler bend is missed: a fade rate that doubled gave no knee." | src/cellfade/signals.py:103 | `signals.knee` on made-up curves: a second slope of 1.5, 2 and 2.4 times gave none, 2.6, 3 and 5 times gave cycle 301

## Not run

- The Try it steps on the live address: this network refuses it. They were done on the local app.
- The Dockerfile: no Docker daemon here. The README does not print it.

## Pictures

- `docs/main.webp`, "Eight cells on test, with the capacity fade chart below": opened the file, it shows eight rows and the chart.
- `docs/after.webp`, "Capacity fade of four cells, with the knee and the voltage dropouts listed above": opened the file, it shows four lines and both columns. It is the same picture as `docs/main.webp`.

## Unsure

None.
