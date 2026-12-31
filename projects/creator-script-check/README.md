# Creator script check

Can an AI check creators' ad scripts before they go live, and how much can be left to it?

Live: https://creator-script-check.demo.tanglement.ai

60 made-up video scripts for a made-up drink mix, an answer key written first, and one recorded answer per script from a Claude model (`claude-sonnet-5-6`, Dec 31, 2026). A slider sets how sure the model must be before no person reads the script, and shows what that costs: scripts still read by people, bad ones that go live, good ones stopped, reading hours saved.

## Run

    pip install -r requirements.txt
    uvicorn app.main:app --port 8080

## Test

    pip install -r requirements.txt pytest httpx
    python -m pytest

## Files

- `scripts/scripts.txt`: the scripts and the answer key; `scripts/make_scripts.py` builds `app/data/scripts.json`.
- `scripts/record.py`: asks the model once per script. The key is not in the prompt; `answers.json` keeps the SHA-256 of the script file it was asked about, and a test compares it.
- `app/data/first_run*.json`: an earlier, easier set of 60 (59 right, none of the bad ones passed). It was replaced by the harder set, which is what the page shows.
- `app/review.py`: the counting.

## Limits

Nothing calls a model at run time. The scripts, the answer key and the 3 minutes a script are made up. The sureness is the model's own number, not a calibrated probability. A limit chosen on these 60 must be tried on new scripts.
