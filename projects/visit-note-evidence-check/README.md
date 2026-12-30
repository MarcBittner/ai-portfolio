# Visit note evidence check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://visit-note-evidence-check.demo.tanglement.ai)
[![projects CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
![Python 3.11](https://img.shields.io/badge/Python_3.11-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

A drafted visit note is safe to sign only if each line can be traced to what was said. This app checks
every line against the visit transcript, lists what the note leaves out, and lets a person fix and sign.

**Live demo: [visit-note-evidence-check.demo.tanglement.ai](https://visit-note-evidence-check.demo.tanglement.ai)**

All people and visits are invented, and the sample faults were planted on purpose. Nothing here is medical advice.

## Try it

1. Press **Take the tour**, or go on by hand.
2. On the first red line, press **Show in the visit**: the note says 20 mg and the patient said ten.
3. Fix the line in its box, or press **Remove line**.
4. Under **Said in the visit, not in the note**, press **Add to the note**.
5. When nothing is left, type a name and press **Sign the note**. Download the result as a FHIR DocumentReference.
6. **Draft a new note with AI** asks a small shared model for a note, which goes through the same checks.
7. **Your own text** checks a visit and note that you type.

## How it checks

| Check | Rule |
|---|---|
| Not said | A known symptom, medicine or exam in a line must appear in the visit |
| Opposite | Yes or no must match, including the answer to a yes-or-no question |
| Numbers | A dose, reading or duration must match the number said near the same subject |
| Left out | A symptom, medicine or allergy said in the visit must appear in the note |
| Billing codes | Taken from Assessment lines, held until the line is resolved |
| Signing | The server checks again and refuses while anything is open |

The checks are code, not a model. They know a short list of terms (`src/notecheck/terms.py`). A line with no
known term or number is marked for a person to read. A matching line means its terms and numbers match, not
that the sentence is right.

## Run it

```bash
pip install -e '.[dev]'
pytest -q
uvicorn notecheck.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to enable the AI draft. Nothing is stored.
