# Claims checked for the README

- "Press Train reward model. A take is marked as the model's pick." | src/speechreward/web/index.html:102 | pressed it on the live address: Take C marked
- "Under 3. Benchmark on held-out scenes, the model agrees with the panel on about 80% of pairs, against 40% to 50% for three fixed rules." | src/speechreward/model.py:97 | live address: 80.0% against 41.7, 50.3 and 40.0
- "Agreement drops to about 74%." | src/speechreward/model.py:65 | live address with that box unticked: 73.7%
- "The score rises to about 87%, and a note says why that is not a fair test." | src/speechreward/model.py:58 | live address: 87.3% and the note shown
- "Agreement with the panel, a 95% interval and a split by context, beside the fixed rules" | src/speechreward/model.py:97 | read the benchmark table on the live address
- "Each pair comes from one listener." | src/speechreward/corpus.py:80 | read listening(): each event has one listener and two takes
- "By default no training pairs come from 50 held-out scenes, and a panel of three simulated judges picks between their takes." | src/speechreward/corpus.py:101 | pytest test_held_out_scenes_never_reach_training
- "Cleaning looks at audio measures and reaction counts." | src/speechreward/model.py:31 | pytest test_cleaning_finds_the_planted_faults
- "Clipped or near-silent takes go, and so do listeners who react more than 1.4 times as often as the median listener." | src/speechreward/model.py:46 | step table on the live address: 2100 to 1892 to 1598
- "The model is small." | src/speechreward/model.py:78 | read reward_net: one hidden layer
- "A layer of 24 units reads pitch range, loudness, pace, pause, a summary of the mel spectrum and the scene's context label." | src/speechreward/model.py:32 | read Data: prosody columns 1 to 4, mel, context one-hot
- "Data: 800 takes of 200 scenes and 2800 listening events from 60 listeners, built from fixed seeds." | src/speechreward/corpus.py:29 | the page summary line shows those counts

## Not run

- The Try it steps were run with a headless browser on the live address. Step 1's audio was not listened to.
- Run it was run on a copy of the folder with Python 3.13, PyTorch 2.16 and port 8086.
- The Dockerfile was not built: no Docker daemon here.

## Pictures

pending

## Unsure

None.
