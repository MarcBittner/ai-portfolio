# Claims

- "The test drivers never appear in training." | src/drowsybench/data.py:10 | TestClient: GET /api/drive with pid 1, 143 and 174 gave 422, POST /api/calibrate pid 1 gave 422. train/train.py labels training data from TRAIN_PEOPLE only. test_splits_share_no_person passes.
- "People are split by number: 0 to 119 train, 120 to 143 pick each network's best training round and the calibration weight, and 144 to 173 are scored." | src/drowsybench/data.py:8 | read the three ranges
- "Each camera feeds the models at 60 Hz." | src/drowsybench/signal.py:7 | pytest test_every_camera_rate_gives_the_same_model_shapes for lab, headset and webcam: passed
- "Compares the five models on people they did not train on: ranking score, misses, false alarms, size and training time" | src/drowsybench/api.py:62 | live page, read the table: eight rows for five models with those columns
- "Runs five checks on one model build and answers Release or Hold, with a manifest. Classical models: float32 only" | src/drowsybench/api.py:139 | live page, pressed Run release checks for CNN and GRU: five rows each, Hold then Release
- "The release check reads the worst group, not only the average." | src/drowsybench/api.py:138 | live page and TestClient: CNN int8 held on 30% missed (age: 50+) with AUC 0.928; transformer held on 27% (age: 50+); max_missed 1 releases
- "Calibration adjusts to one driver without retraining." | src/drowsybench/fewshot.py:11 | TestClient calibrate for all 30 test drivers at 1, 3 and 5 shots: all answered 200, no weights written
- "It does not help every driver: with the convolutional network and three windows per state, 4 of the 30 test drivers lost accuracy on the headset camera." | src/drowsybench/api.py:105 | TestClient loop over pid 144 to 173, shots 3, model cnn: pids 150, 156, 161 and 168 had lower accuracy after
- "A few labelled windows of each state give an alert and a drowsy average of six eye measures." | src/drowsybench/fewshot.py:7 | read personalise; SIGNS holds six names
- "Set **Model** to **Recurrent network (GRU) on the signal** and press **Run release checks** again." | src/drowsybench/models.py:14 | live page: answer Release, download link and manifest with sha256
- "they check model input shapes at each camera rate, that no person is in two splits, that each committed model file scores within 0.05 of its recorded value, and the release check." | tests/test_bench.py:1 | pytest -q: 15 passed
- "On the windows not used for calibration, the text reports accuracy going from 71% to 88%." | src/drowsybench/api.py:106 | live page: driver 162, headset, CNN, 3 windows per state, pressed Calibrate on this driver: "accuracy 71% before, 88% after"

## Not run

- `python train/train.py` and `pip install -e ".[train]"`: training was not rerun; the committed model files were used.
- The server was started from a fresh copy on another port (8711), not 8080; /health, / and /docs answered. The Try it steps ran on the live address.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing left.
