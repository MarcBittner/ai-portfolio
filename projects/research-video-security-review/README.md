# Security design review for participant video research

A research platform holds recordings of real people. This demo reads a feature design before it ships and lists the OWASP web and AI risks it opens, quotes the sentence that opened each one, gives the fix, and names the detection to add to security monitoring.

Live demo: https://research-video-security-review.demo.tanglement.ai

All designs are synthetic and the platform is fictional.

## Try it (about 3 minutes)

1. Press **Review the AI interview-summary design**. Recordings in a bucket, opened by id, shared by link and summarised by a model: web and AI gaps are open, so the release is held.
2. Pick **Interview summaries, hardened version** and press Review. The same feature with its controls written down ships.
3. Open **Weekly risk report**: every open gap across the sample designs, with a fix-by date by severity and the alert to add.
4. Paste your own design paragraph, or tick **write the note with the model**. Code rejects a note that cites a risk that is not open or states a number it did not compute.

## Why it is built this way

- **Code decides, the model writes.** Findings, verdict and dates are plain tested code. With no model at all the results are identical.
- **Evidence you can argue with.** Every finding quotes the sentence that triggered it, and every closed one quotes the control.
- **A fix and a detection together.** Each risk carries one standard fix and one monitoring rule, so prevention and logging are planned at the same time.

What it does not do: scan code or cloud accounts, or replace a reviewer. Rules are text patterns, so a control described in unusual words shows as a false gap. The sample designs are a regression check, not an accuracy measure.

## Run it

```
pip install -e ".[dev]"
uvicorn rvsr.api:app --port 8080       # http://localhost:8080
pytest -q
```

Set `LLM_GATEWAY_URL` to enable the model note.

## Technical details

- Python 3.11, FastAPI, one static page, no database.
- `src/rvsr/data/threats.json`: 13 risks mapped to the OWASP Top 10 (web, 2021) and the OWASP Top 10 for LLM applications (2025), each with trigger and control patterns, a fix and a detection.
- A gap is a risk whose trigger sentence is present and whose control sentence is not. A negated control ("no rate limit") does not count.
- Any open high-severity gap holds the release. Fix-by dates: high 7 days, medium 30.
- `gateway.py` calls a shared model gateway; the page names the tier that answered.
- Deploy: Dockerfile, `$PORT`, `GET /health`, 256 MB.
