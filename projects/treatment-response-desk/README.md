# Treatment response desk

![ci](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)

In severe mental illness (schizophrenia, schizoaffective disorder, bipolar I, treatment-resistant depression) the hard questions are whether a patient is responding, who is heading for an emergency visit or admission, and whether a new data source such as a wearable or voice sample adds anything. This desk works through each one on a synthetic outpatient cohort.

**Live:** https://treatment-response-desk-demo.tanglement.dev · every patient is invented; nothing here is medical advice.

## Try it (about three minutes)

1. **Who is responding?** Response is a sustained fall from the patient's own baseline (MADRS 50%, BPRS 30%). Switch the missed-visit rule and watch the response rate move.
2. **Does the augmentation help?** Sicker patients get it more often. Compare the plain difference with the adjusted one, and both with the effect built into the simulation.
3. **Add data sources one at a time.** Wearables improve the four-week event model on held-out patients and ship. Voice does not and is held back.
4. **Review list.** Show the patients to look at this week with the reasons, then open one record: scores, sleep, activity and events.
5. **Patient subgroups.** Symptom courses are grouped, each with a suggested next project.
6. **Firmware update.** A wearable starts under-counting. The drift check raises an alarm and the fallback model holds alert volume.

## Why it is built this way

- **The definition is visible.** A response rate means little until the threshold and the missed-visit rule are stated.
- **A source earns its place.** The gate is a patient-level bootstrap interval, so weeks from one patient are not counted as independent.
- **No look-ahead.** Features come from SQL windows that end at the week they describe, and a test truncates the data to prove it.
- **Rollout includes the way back.** The model without the device stays available.

## Run it

```bash
pip install -e ".[dev]"
pytest
uvicorn trdesk.api:app --port 8080
```

## Technical details

Python, SQL (SQLite), NumPy and scikit-learn behind FastAPI. The cohort is generated and the models are trained once when the image is built.

| File | What it holds |
|---|---|
| `src/trdesk/data.py` | the simulator |
| `src/trdesk/pipeline.py` | tables and the patient-week feature query |
| `src/trdesk/measure.py` | response definition, missed-visit rules, doubly robust adjustment |
| `src/trdesk/model.py` | source-by-source gate, calibration, subgroups, clustering, drift and fallback |

Limits: the results describe the simulator, not patients. There is no deep learning model, no real device integration, no psychometric validation of the scales and no sign-in.
