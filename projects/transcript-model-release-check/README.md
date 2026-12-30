# Transcript model release check

Compares a fine-tuned speech-to-text model with the one in use, by kind of audio, and holds the release
when an average hides a loss: a dropped "not", a changed date, a wrong speaker.

Every hearing, person and model output is made up. The demo scores transcripts; no speech model runs in it.

**Live demo: [transcript-model-release-check-demo.tanglement.dev](https://transcript-model-release-check-demo.tanglement.dev)**

## Try it

1. Press **Run release check** on candidate 1: it is held, although its average is better.
2. Choose candidate 2 and run again: it ships.
3. Press **Screen the sample rows** to see which rows are left out of training and why.
4. Paste your own lines under **Score your own lines**.

## How it works

- `scoring.py` aligns words by fewest edits and reports word error rate, words given to the wrong speaker and
  meaning errors. It uses only the standard library.
- `dataprep.py` screens rows, masks ID and phone numbers, splits by hearing and writes JSONL.
- Limits: segments are aligned line by line, so speaker error is per segment, not a time-based diarization
  error rate. Meaning errors are three rules (negations, numbers and dates, capitalised names) and miss others.
  Spelled and written numbers ("nine", "9") count as different.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn releasecheck.api:app --app-dir src --port 8080
```
