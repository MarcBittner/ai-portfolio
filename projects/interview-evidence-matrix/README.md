# interview-evidence-matrix

![A skills matrix in which every rating quotes a line of the interview](docs/screenshot.png)

An interview has just ended. This page turns the transcript into a skills matrix for the job: each skill is rated demonstrated, claimed, gap or not discussed, and every rating quotes the candidate's own line. A model proposes the matrix; code checks each quote against the transcript and rejects any claim the interview does not support. It also gives the interviewer short coaching notes and the questions to ask next round.

**Live:** https://interview-evidence-matrix.demo.tanglement.ai · all interviews are fictional; adding to a candidate file is simulated.

## Try this (about three minutes)

1. **Read the matrix.** It is built when the page opens. Click a row to see the quoted line in the transcript. "I've read about vector search" is rated *claimed*, not *demonstrated*, and SQL is *not discussed*.
2. **Break it.** Under *Unsupported claims*, press "Invents a quote", then "Counts reading about it as doing it". Each is rejected with the reason.
3. **Keyword dropper.** All the right words and no work: nothing is rated demonstrated.
4. **The interviewer did the talking.** Skills that appear only in the questions get no rating, and the coaching note names the leading questions.
5. **Off-limits question.** The coaching panel flags it and says what to ask instead.
6. **Ask the model first.** A model writes the matrix and the same checks run on it. If it fails them, the page says why and shows the built-in answer.

## Why it is built this way

- A rating a hiring team acts on has to be traceable to something the candidate said.
- The model reads and proposes; code decides whether the evidence holds.
- A skill nobody asked about is not a low score. It is a question for the next round.
- The skill list belongs to the job, so the same checks work for an engineering role and a customer success role.

## Run it locally

```bash
cd projects/interview-evidence-matrix
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else works without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Checks** (`domain.py`, `verify`): one row per skill; each rating cites an existing line; the line is the candidate's; the quote is verbatim; the line mentions the skill; the rating equals the one re-derived from the transcript; the summary adds no numbers.
- **Rating rules:** phrase patterns separate first-person work from naming, hedging and saying no. They are sized to these transcripts and would need a labelled set of real interviews before anyone trusted them.
- **Model** (`llm.py`): `POST {LLM_GATEWAY_URL}/v1/chat/completions`. The `offline` tier counts as no answer and the page says so. Anything but one JSON object falls back to the built-in answer.
- **Eval** (`evaluate.py`): every interview plus every unsupported-claim matrix, offline. Gate: all pass. The cases are written for this repo, so the eval gates the checks, not accuracy on real data.
- **API:** `GET /health`, `/api/meta`, `/api/cases`, `POST /api/run`, `/api/decide` (409 on a second decision), `GET`/`POST /api/bad-proposals`, `GET /api/audit`, `/api/eval`.
- **Limits:** text transcripts only, no audio or speech recognition; restart clears the audit list.
