# Predictive maintenance: from pilot to paid contract

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://maintenance-pilot-to-contract-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A vendor of predictive maintenance software has run a trial on a rail operator's motors. Now someone has to decide whether the results justify a paid contract, and at what price. This app shows what the fault detector caught, whether the agreed exit criteria were met, and what a fleet contract is worth to both sides.

**https://maintenance-pilot-to-contract-demo.tanglement.dev**

All data is invented, including the motors, their vibration signals and the costs. The first visit after a quiet spell can take a minute to load.

![Exit criteria, decision and the motor by week grid](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maintenance-pilot-to-contract/docs/screenshot.png)

## Try it

1. Read **Exit criteria and decision** at the top. It says **Propose the production contract**, with four criteria marked **Met**.
2. In **What the detector caught**, press **TM-120**. **The signal behind one reading** shows its waveform and envelope spectrum, with a site note explaining why this healthy motor was flagged.
3. Move **Alert threshold** to 0.20. More healthy motors are flagged and the decision changes to **Extend the pilot**. Move it back to 0.50.
4. In **The fleet contract**, set **Price per motor per year ($)** to 900 and press **Recalculate**. The decision changes to **Reprice before proposing**.
5. Press **Draft the readout**. You get the results and the money written by code, then a **Next step** with a line saying who wrote it.

## Screens

The app is one page with these parts.

| Screen | What it does |
|---|---|
| Exit criteria and decision | Scores the pilot against the targets and states the decision |
| What the detector caught | One square per motor per week, beside today's overall vibration alarm |
| The signal behind one reading | Waveform and envelope spectrum with the bearing defect frequencies marked |
| The fleet contract | Turns the pilot's catch and false alarm counts into yearly value, fee, margin and payback |
| Readout for the customer | A short write-up for the operator's maintenance lead |

## How the AI is kept honest

**Code writes the results and the money.** The model is asked only for the next step. The limit: its wording can still be vague, and the page does not judge whether the advice is good.

**A next step with a figure or a result claim is dropped.** Code rejects digits, common number words, percent and dollar signs, and words such as "criteria" or "proven". The step also has to use words that fit the decision. A claim phrased without those words would get through.

**The detector is scored on motors it was not trained on.** It learns from 20 motors with past repair records and is scored on 24 others. Both sets come from the same simulator, so real sites would be harder.

**Bad readings are set aside before scoring.** A clipped or flat signal gets no score and shows as a grey square. Other sensor faults, such as a loose mount or drift, are not checked for.

**The catch rate carries its uncertainty.** The page shows a 95% interval beside the count, because seven defects is a small sample.

![Waveform and envelope spectrum of a motor with an outer race defect](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maintenance-pilot-to-contract/docs/signal.png)

## Architecture

```mermaid
flowchart LR
  A[Simulated vibration] --> B[Data checks]
  B --> C[Envelope features]
  H[Past repair motors] --> M[Logistic regression]
  C --> M
  M --> S[Alerts per motor]
  S --> E[Exit criteria and contract value]
  E --> T[Results written by code]
  E --> L[Model words the next step]
  L --> K{Code check}
  K -->|pass| R[Readout]
  K -->|fail| F[Template step] --> R
  T --> R
```

## Stack

| Layer | Choice |
|---|---|
| Server | Python, FastAPI |
| Signal processing | NumPy: band-pass, envelope and spectrum |
| Detector | scikit-learn logistic regression on four features |
| Page | Plain HTML, CSS and JavaScript with SVG charts |
| Model | An OpenAI-style chat endpoint, optional |
| Tests | pytest and ruff |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
export LLM_GATEWAY_URL=...   # optional, any endpoint with /v1/chat/completions
python -m pilotdesk          # http://localhost:8080
```

## Technical details

- **Signals:** one second at 12 kHz per motor per week. Defect pulses repeat at the outer or inner race frequency of a 6205 bearing and ring at about 3.2 kHz. Random knocks are added so impulses alone do not mean a fault.
- **Features:** outer race energy, inner race energy, kurtosis of the band-passed signal and overall vibration.
- **Alert rule:** two usable readings in a row at or above the threshold.
- **Today's alarm:** overall vibration 35% above the motor's own first four usable weeks, also two readings in a row.
- **Value:** avoided failure cost uses the pilot's catch rate. Wasted inspections scale the pilot's false alarms to a year. The decision asks for a value of at least twice the fee and a gross margin of at least half.
- **Privacy and limits:** nothing a visitor types is stored. With a model configured, the decision and the names of missed criteria are sent to it.
- **Not included:** live sensor ingestion, retraining, sign-in and remaining useful life estimates.
