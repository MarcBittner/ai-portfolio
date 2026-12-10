# chart-summary-citation-desk

A summary of a patient's chart for a doctor to read before the visit. Every statement points to the line it came from, and anything the chart does not support is struck out with the reason.

**Live:** https://chart-summary-citation-desk.demo.tanglement.ai

All patients are invented. Nothing here is medical advice.

![The summary beside the chart it cites](docs/screenshot.png)

## Try this (about 3 minutes)

1. Click any blue line tag in the summary. The chart line behind that statement lights up.
2. Switch the summarizer to **v1**. A stopped medication and a relative's illness appear as the patient's own, and the check strikes them out.
3. Press **Draft with AI**. A live model writes its own summary and each sentence goes through the same check. The page says which model answered.
4. Under **Try to slip one past the check**, press **Check** on "Taking lisinopril 10 mg daily". It was stopped in April.
5. Pick **Helen O.** and mark **Atorvastatin** as wrong. She said in a phone message that she quit it, and the rules miss that. The correction becomes a test case, and the score table below changes.

## Why it is built this way

A doctor will only use a summary if checking it is quicker than writing one. So each statement carries its source, one click away.

A model is good at phrasing and unreliable about facts. Here it only proposes. Plain code decides what is shown: the cited line must exist, must contain every drug, condition and number in the sentence, must be about this patient, and the drug must not have been stopped since.

No check catches everything. The atorvastatin case passes it, because "quit taking" is not wording the rules know. That is why a doctor's correction goes straight into the test set, where the next version has to get it right.

## Run it

```
pip install -e .[dev]
uvicorn chartdesk.api:app --app-dir src --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible gateway to enable the AI draft. Without it the rest works the same.

## Technical details

| Part | File | What it does |
|---|---|---|
| Charts and labels | `src/chartdesk/charts.py` | Three invented patients, and the facts a summary must and must never state |
| Rule summarizer | `src/chartdesk/summarize.py` | v1 lists every mention; v2 handles stopped drugs, family history, negation and completed follow-ups |
| Claim check | `src/chartdesk/verify.py` | Citation exists; terms, numbers and dates are on the cited line; not a relative or a denial; drug not stopped later |
| Model draft | `src/chartdesk/draft.py` | Short prompt, parser for `sentence [L3]` lines |
| Release gate | `src/chartdesk/evaluate.py` | A candidate ships only if it states no more wrong facts than production, loses no required fact and misses no allergy |
| API and page | `src/chartdesk/api.py`, `static/index.html` | FastAPI and one static page |

Limits: the check matches words from a fixed list of drugs, conditions and tests, so it cannot judge a claim about anything outside that list beyond its numbers, dates and citation. A real system would need a clinical vocabulary and a second check that the sentence's meaning follows from the source. Corrections are held in memory and clear on restart.
