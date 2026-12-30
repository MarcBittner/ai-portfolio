# Photo Set Intake Check

[![Live demo](https://img.shields.io/badge/live-demo-2ea44f)](https://photo-set-intake-check.demo.tanglement.ai)
[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](https://github.com/MarcBittner/ai-portfolio/blob/main/LICENSE)
[![Python 3.11](https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)

People who send face photos for an AI dataset lose time and pay when a set is turned down
after they send it. This app checks the set first, on their own phone, and shows a reviewer
the same verdicts.

**Live demo: [photo-set-intake-check.demo.tanglement.ai](https://photo-set-intake-check.demo.tanglement.ai)**

The sample contributors and the payment rates are made up.

## Try it

1. Press **Guided tour** and **Next**.
2. Or tick both consent boxes, pick **Dark, blurred and undated photos**, then **Check my set**.
3. Add photos of your own and check them.

## What it checks

| Rule | Detail |
|---|---|
| Consent | Both boxes, or the server refuses |
| Counts | 2 to 4 selfies from today, 2 to 4 head turns, 3 to 16 older ones; 7 to 24 in all |
| Dates | Older selfies within 10 years, at least one year from oldest to newest |
| Quality | Size, too dark, too bright, blurred |
| Duplicates | A 64-bit picture fingerprint |

## Privacy

The browser measures size, brightness, sharpness, date and fingerprint. The picture itself is
never sent: the API refuses fields it does not know, and the server stores nothing.

## Limits

It does not detect faces or head direction: the contributor says which way they turned.
The quality thresholds are starting values that a real study would tune on labelled photos.

## Run

    pip install -e '.[dev]' && pytest
    uvicorn photocheck.api:app
