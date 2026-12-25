# Claims checked for the README

- "Press Reset data, then Run tie-out checks for Northfield Snacks. One sales figure reads off: the tile sums ordered sales, not shipped sales." | src/signoff/metrics.py:27 | run on the live address
- "Now 40% is named as a number that is not on the report." | src/signoff/engine.py:168 | run on the live address: the message named 40%
- "Six figures per brand, the checks, the written summary, sign-off, publishing and a release log" | src/signoff/engine.py:65 | read the page on the live address
- "Ranks data builds from invented estimates, keeping each build after the ones it needs" | src/signoff/roadmap.py:40 | pytest test_roadmap_respects_dependencies_and_capacity
- "A model only drafts the summary." | src/signoff/api.py:84 | read draft(): the model's text is saved as the summary and nothing else
- "Code checks the summary at sign-off." | src/signoff/engine.py:168 | pytest test_wrong_number_in_the_summary_blocks_sign_off
- "It reads figures written like $38,279 and 8.4%." | src/signoff/engine.py:129 | read the pattern; the live draft held $38,279 and 8.4% and both were listed as matches
- "A dollar figure must match a figure on the report, or one metric summed across retailers, to the precision written, and a percentage an ad cost ratio." | src/signoff/engine.py:129 | read check_text(), and typed 40% on the live address
- "The limit: a right number beside the wrong retailer passes, and other forms, such as words, billions, a minus sign or a comma inside a percentage, are misread or missed." | src/signoff/engine.py:129 | read check_text(): matches against all figures, pattern needs $ or %
- "A figure must be within 0.1% of the retailer's total." | src/signoff/metrics.py:31 | read figures()
- "The total comes from a separate control table, not from the loaded rows." | src/signoff/warehouse.py:61 | read build(): totals are summed before a late row is left out and before repeats are added
- "A saved change drops a sign-off." | src/signoff/engine.py:87 | pytest test_release_gate: use certified empties the client view
- "The limit: Publish to client does not save text typed after sign-off." | src/signoff/static/index.html:117 | read the click handler: publish sends no text
- "The builder cannot sign." | src/signoff/engine.py:166 | run on the live address: refused
- "Data: one week for four brands across Amazon, Target and Walmart, as raw load tables with certified views that keep the newest row." | src/signoff/warehouse.py:21 | read build() and VIEWS
- "State: shared by everyone on the page. Reset data or a restart clears it." | src/signoff/api.py:15 | read: one Desk object for the app

## Not run

- The Try it steps were run with a headless browser on the live address, where the draft was labelled as written by a model.
- pytest was run on a copy of the folder with Python 3.13: 6 passed.
- The model path was not run locally: no gateway here.
- The Dockerfile was not built: no Docker daemon here.

## Pictures

pending

## Unsure

None.
