# Speech data intake

Before a pipeline pulls thousands of hours from a new audio source, check a sample: which clips are usable for training, why the rest are not, and what a usable hour costs.

Each clip is measured (sample rate, signal to noise, clipping, silence, energy above 4.5 kHz, a loudness fingerprint for duplicates) and kept or dropped by rules you can change. The yield is applied to the source's size to give usable hours, cost per usable hour and days for the full run. You can record a clip or send a 16-bit WAV.

The sources, sizes and prices are made up and the sample clips are synthetic sound, not speech. No model is called and nothing is stored. The limits are starting points, not tuned on real recordings.

## Run

```
pip install -e ".[dev]"
pytest -q
uvicorn speech_intake.api:app --port 8080
find audio/ -name '*.wav' -print0 | xargs -0 python -m speech_intake.cli > manifest.jsonl
```

The command line checks no licences: files on disk carry none.

## Claims and checks

See `docs/claims.md`.
