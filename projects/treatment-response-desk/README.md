# treatment-response-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://treatment-response-desk-demo.tanglement.dev

![response rates by diagnosis with a choice of how to treat missed visits](docs/screenshot.png)

Clinicians treating severe mental illness need to know whether a patient is getting better, who may need emergency care soon and whether a new data source such as a wearable is worth trusting. This desk works through each question. All patients are invented and nothing here is medical advice.

## Try it
1. Under **Who is responding?** set **Missed visits** to **Count a missed visit as not responding**. The response rates change.
2. Press **Compare the two ways**. The plain difference and the adjusted one disagree; the effect built into the simulation is shown beside them.
3. Read **Add data sources one at a time**: wearables improve the model on held-out patients and ship, voice is held back.
4. Press **Show patients to review**, then a patient number, to see scores, sleep, steps and events. **Group symptom courses** shows patient subgroups.
5. Press **Simulate the update**. A wearable starts under-counting, an alarm is raised and the fallback model keeps the alert volume steady.

## Why it is built this way
- A response rate means little until the threshold and the missed-visit rule are stated, so both are on screen.
- A data source ships only if the whole confidence range of its gain is above zero, resampling by patient so one patient's weeks are not counted as independent.
- Each week's inputs use only that week and earlier, and a test cuts off the data to prove it.
- The model without the device stays ready, so a bad device update has a way back.

## Technical details
- Python 3.11, FastAPI, SQL on SQLite, NumPy and scikit-learn. The patients are generated and the models trained when the image is built.
- `data.py` is the simulator, `pipeline.py` the tables and feature query, `measure.py` response and adjustment, `model.py` the source gate, calibration, subgroups, drift and fallback.
- Tests: pytest, run in CI.
- Not included: real patients or devices, deep learning, validation of the rating scales, sign-in. Results describe the simulator only.

```sh
docker build -t treatment-response-desk . && docker run -p 8080:8080 treatment-response-desk
```
