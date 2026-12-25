# Claims

- "Open the page. Accuracy on the production mix reads 97.9%, while car_cut_in brake recall is 2.0% and the gate says BLOCKED." | src/ltslice/evaluate.py:42 | read on the live page
- "All four checks pass and the verdict is SHIP." | src/ltslice/evaluate.py:47 | live page: 0.903, -0.006, 0.01, 3.13
- "Up to five wrong decisions in a rare slice, missed brakes first" | src/ltslice/pipeline.py:72 | clicked construction_shift on the live page
- "The score is split by kind of scene. The model is tested on 200 clips of each of six slices. Limit: the headline still weights them by how common they were in the logs, so it hides the rare ones." | src/ltslice/evaluate.py:36 | test_train_set_is_skewed_and_test_set_is_stratified
- "The gate looks at the worst rare slice. Brake recall on each of the four rare slices must reach 0.85. Limit: the four limits were chosen for this invented data." | src/ltslice/evaluate.py:8 | ran all three recipes: 0.02, 0.819, 0.903
- "The forecast is checked too. A second output predicts the gap two seconds ahead, and its error on rare slices must be at most 3.5 m. Limit: on common slices the error is shown but not gated." | src/ltslice/evaluate.py:52 | reweight had 7.91 m on highway_follow and passed this check
- "Failures can be read. Each listed miss shows the scene in words with the true action and the model's. Limit: only five are shown for a slice." | src/ltslice/pipeline.py:71 | read the limit and the list
- "Training data: 6,000 clips, about 97% of them highway or city following, before the third recipe adds its own." | src/ltslice/data.py:19 | counted 3120 and 2700 of 6000
- "Privacy: there is no sign-in." | src/ltslice/static/index.html:27 | read the page and the handlers
- "NumPy network with 8 hidden units on 11 features" | src/ltslice/model.py:10 | read the hidden size and counted the 11 names in FEATURES

## Not run
- This session could not reach a live address. A second reader did all five Try it steps in Chromium on a local copy.
- `docker build`: not printed, not run.
- Try it: run on the live address. The live page labels the recipe buttons differently from this code ("mine + and + reweight").

## Pictures
pending: docs/main.webp and docs/after.webp are added by a script later.

## Unsure
none
