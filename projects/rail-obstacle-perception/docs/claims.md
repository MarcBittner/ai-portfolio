# Claims

- "An EMERGENCY banner says the person is closer than the 84 m needed to stop at 45 km/h." | src/railperc/perceive.py:143 | live page defaults: EMERGENCY, person at 70 m, 84 m needed
- "On the same frame it reports debris at 34 m that is not there." | src/railperc/perceive.py:75 | live page, Model v1: debris 34 m; scene holds a person at 70 m
- "With v1 the person is confirmed at 76 m, too late to stop." | src/railperc/run.py:36 | live page, Run approach with v1: confirmed at 76.2 m, does not stop in time
- "Switch Model to v2 and press Run approach again: confirmed at 164 m, in time." | src/railperc/run.py:36 | live page: confirmed at 163.8 m, stops in time
- "v2 does far better than v1 in fog, yet it is held there: it finds 88.7% of obstacles, under the 90% floor." | src/railperc/evaluate.py:41 | live page gate table: fog 51.6% and 88.7%, recall below the 90% floor
- "One failing weather condition holds the new model." | src/railperc/evaluate.py:41 | pytest test_gate_holds_a_candidate_that_regresses_one_condition passed; live page: v2 held on fog
- "Each condition is judged alone, on rounded scores: recall of at least 90% and no more than 2 points below v1. False brakes are limited too." | src/railperc/evaluate.py:10 | read the constants and gate()
- "A lidar cluster with no camera match is reported as unclassified, and it can still call for braking." | src/railperc/perceive.py:106 | live page, v1 in fog: unclassified at 70 m, lidar only; read decide()
- "The limit: simulated lidar reaches 80 m in fog and 115 m in rain." | src/railperc/sim.py:17 | rendered a person at 85 m and 120 m in fog: no lidar points
- "The tracker needs sightings at a matching position in 2 of the last 3 frames." | src/railperc/run.py:7 | pytest test_one_sighting_is_not_confirmed passed
- "The newer model learned partly from frames picked without labels." | scripts/train.py:64 | read train.py; training was not rerun
- "Model: a small encoder-decoder segmentation network of about 112,000 parameters on 160x96 frames, saved as ONNX" | src/railperc/model.py:11 | counted TrackSegNet parameters: 111733
- "Braking: 0.5 s reaction time and 1.0 m/s² deceleration, both fixed assumptions." | src/railperc/perceive.py:19 | read the constants

## Not run

- scripts/train.py, scripts/score.py and scripts/operating_point.py were not run.
- The Dockerfile was not built. Run it was done with Python 3.13, not 3.11.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- How the models were trained rests on scripts/train.py and the saved scorecard; training was not repeated.
