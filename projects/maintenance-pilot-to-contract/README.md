# Predictive maintenance: from pilot to paid contract

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://maintenance-pilot-to-contract-demo.tanglement.dev)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)](https://numpy.org/)

A vendor has trialled its fault detector on a rail operator's motors. Someone has to decide whether
the results justify a paid contract, and at what price. This app shows what the detector caught,
whether the exit criteria were met, and what a contract is worth to both sides.

**Live demo: [maintenance-pilot-to-contract-demo.tanglement.dev](https://maintenance-pilot-to-contract-demo.tanglement.dev)**

All data is invented.

![Exit criteria, decision and the motor by week grid](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maintenance-pilot-to-contract/docs/main.webp)

## Try it

1. Read **Exit criteria and decision** at the top. It says "Propose the production contract", with four criteria marked Met.
2. In **What the detector caught**, press TM-120. **The signal behind one reading** shows its waveform and envelope spectrum, with a site note about a compressor on the same frame.
3. Move **Alert threshold** to 0.20. Five healthy motors are flagged and the decision changes to "Extend the pilot". Move it back to 0.50.
4. In **The fleet contract**, set **Price per motor per year ($)** to 900 and press **Recalculate**. The decision changes to "Reprice before proposing".
5. Press **Draft the readout**. You see the results, the money and a next step, with who wrote it.

## What it does

The app is one page with these parts.

| Part | What it does |
|---|---|
| Exit criteria and decision | Scores the pilot against four targets and states the decision |
| What the detector caught | One square per motor per week, beside a plain overall vibration alarm |
| The signal behind one reading | Waveform and envelope spectrum with the bearing defect frequencies marked |
| The fleet contract | Turns the pilot's catch and false alarm counts into yearly value, fee, margin and payback |
| Readout for the customer | A short write-up for the operator's maintenance director |

## How the AI is kept honest

- **Code writes the results and the money.** The model is asked for the proposed next step. The limit: its wording can still be vague, and nothing judges whether the advice is good.

- **Code drops some next steps.** It rejects digits, percent and dollar signs, a fixed list of number words, and words such as "criteria" or "proven". The text also has to contain letters that fit the decision, such as "contract" or "extend". Figures spelled in other words, and claims phrased around the list, get through.

- **The detector is scored on motors it was not trained on.** It learns from 20 simulated motors, half with a planted defect, and is scored on 24 others. Both sets come from the same simulator, so real sites would be harder.

- **Some bad readings are set aside before scoring.** Code rejects a reading that sits at the sensor's full scale too often, or holds one value too long in its middle. It shows as a grey square. A flat stretch at the very start or end is missed, as are faults such as sensor drift.

- **The catch rate carries its uncertainty.** The page shows a 95% interval beside the count, because seven defects is a small sample. The interval does not cover the gap between a simulator and a real site.

![Waveform and envelope spectrum of one motor reading](https://raw.githubusercontent.com/MarcBittner/ai-portfolio/main/projects/maintenance-pilot-to-contract/docs/after.webp)

## Architecture

```mermaid
flowchart LR
  A[Simulated vibration] --> B[Data checks]
  B --> C[Envelope features]
  H[Training motors] --> M[Logistic regression]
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
| Server | Python, FastAPI, Uvicorn |
| Signal processing | NumPy: band-pass, envelope and spectrum |
| Detector | scikit-learn logistic regression on four features |
| Page | A single plain HTML page with SVG charts |
| Model | A chat completions endpoint, optional |
| Tests | pytest |

## Run it

Needs Python 3.11 or later.

```bash
pip install -e '.[dev]'
pytest -q
export LLM_GATEWAY_URL=...   # optional, a server with /v1/chat/completions
python -m pilotdesk          # http://localhost:8080
```

## Technical details

- **Signals:** one second at 12 kHz per motor per week. Defect pulses repeat at the outer or inner race frequency of a 6205 bearing and ring at about 3.2 kHz. Random knocks are added as noise.
- **Features:** outer race energy, inner race energy, impulsiveness and overall vibration.
- **Alert rule:** two usable readings in a row at or above the threshold.
- **Plain alarm:** overall vibration 35% above the motor's own first four usable weeks, also two readings in a row.
- **Value:** avoided failure cost uses the pilot's catch rate. Wasted inspections scale the pilot's false alarms to a year. A proposal to go to production needs a value of at least twice the fee and a gross margin of at least half.
- **Privacy:** the app has no database. With a model configured, it sends the decision, the names of missed criteria and, as a header, the visitor's forwarded network address.
- **Limits:** without a model, or when the connection is refused, the template step is shown. A reply in an unexpected shape can fail the request.
- **Not included:** live sensor input, retraining and sign-in.
