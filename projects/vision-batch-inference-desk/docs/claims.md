# Claims checked

- "A reply is used only when its object, lighting and camera equal what word rules read from your sentence." | src/vision_batch/ask.py:61 | test_model_output_that_drifts_from_the_request_is_rejected passed
- "Each result is keyed by frame, model version and a hash of the pixels." | src/vision_batch/store.py:62 | button "Run the same job again": 0 processed, 477 skipped
- "After a reclaim, saved batches stay, and the last one is sent again and ignored as a duplicate." | src/vision_batch/pipeline.py:192 | button "Run on a fresh job": 32 duplicate writes absorbed, 2 reclaims
- "With Batch at 64, the large detector's shards of 32 frames run as batches of 16." | src/vision_batch/pipeline.py:127 | batch 64 run: "batch of 32 needs 18.2 GB of 16; retrying at 16", 477 processed
- "Press **Run the same job again**. The 477 good frames are skipped as already done." | src/vision_batch/pipeline.py:91 | page showed "477 skipped, already done"
- "The counts show reclaimed GPUs, a storage retry, three corrupt files set aside and 477 frames processed." | src/vision_batch/dataset.py:17 | page showed 2 reclaimed, 1 retry, 3 set aside, 477 processed
- "on these frames the small detector finds the daylight objects and none at night or in fog." | src/vision_batch/evaluate.py:38 | python -m vision_batch.evaluate: small day recall 1.0, night 0.0, fog 0.0

## Not run

- Try it on the live address: the network of this session refuses the host. All steps were run on a local copy with Chromium.
- A real model gateway: none was available.
- Nothing else: the run commands were run on a copy of the folder, with Python 3.13.

## Pictures

Pending, a script adds them.

## Unsure

None.
