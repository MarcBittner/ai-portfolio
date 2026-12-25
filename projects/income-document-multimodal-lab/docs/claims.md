# Claims

- "All statements are synthetic." | src/incomedocs/synth.py:1 | read the generator
- "This period's gross and the year-to-date gross are read from each other's columns, and 4 fields go to a person." | src/incomedocs/api.py:73 | headless browser: 36,954.40 and 5,279.20 swapped, 4 to a person
- "A table of hand-written rules and five trained models on four slices of 200 test pages" | src/incomedocs/train.py:18 | read VARIANTS, SLICES and splits
- "A candidate is judged slice by slice." | src/incomedocs/evaluate.py:66 | headless browser: blocked with per-slice reasons
- "The slices are seen layouts, a new layout, lost shading and grainy scans." | src/incomedocs/train.py:25 | read SLICES
- "A rise in wrong values above 0.2 points, or a fall in fields read above 0.5 points, blocks it." | src/incomedocs/evaluate.py:72 | read gate: 0.002 and 0.005
- "Limit: the gate compares results saved at training time and does not run the models again." | src/incomedocs/api.py:150 | read the gate route: it reads results.json
- "The sums are checked when you read a statement." | src/incomedocs/api.py:66 | headless browser: three fields held for the sum
- "Gross minus deductions must equal net to within a cent, and year to date may not be smaller than this period." | src/incomedocs/api.py:70 | read arithmetic; test
- "Limit: a wrong value can pass." | src/incomedocs/api.py:118 | every model on every sample through /api/read
- "On Statement 4 with the shading lost, Text + layout + image accepts one wrong year-to-date value." | src/incomedocs/api.py:28 | /api/read, sample d, multimodal, shading false: ytd_gross wrong and accepted
- "The table, the gate and the fresh-page score do not use this check." | src/incomedocs/evaluate.py:33 | read score and rerun
- "Thresholds for the trained models come from separate validation pages." | src/incomedocs/train.py:87 | read evaluate_model and splits
- "They are not tuned on the test pages." | src/incomedocs/evaluate.py:59 | read pick_threshold
- "Limit: for four of the five models the chosen threshold is zero, so low confidence sends nothing to a person there." | src/incomedocs/artifacts/results.json:84 | read thresholds: 0.3 for text only, 0.0 for the other four
- "Training on damaged copies fixes the shading failure." | src/incomedocs/train.py:107 | table: 31.8% to 0.6%
- "Wrong values on lost shading fall from 31.8% to 0.6%." | src/incomedocs/artifacts/results.json:267 | headless browser table
- "Limit: it trains on the same two kinds of damage the test uses, so it says nothing about other kinds." | src/incomedocs/train.py:108 | compared augment with SLICES
- "On Linux the default PyTorch download is several gigabytes." | pyproject.toml:12 | installed from PyPI: environment 5.6 GB
- "The full model has 126,696 parameters." | src/incomedocs/artifacts/results.json:85 | read results
- "It reads four built-in statements and generated pages." | src/incomedocs/api.py:24 | read SAMPLES and rerun

## Not run

- The live address: this session's network refuses the host. Try it was walked against a local server.
- The training command: the saved checkpoints were used.

## Pictures

- pending

## Unsure

- none
