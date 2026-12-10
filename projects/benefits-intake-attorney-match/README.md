# Benefits intake and lawyer matching

Someone who has just been denied disability benefits writes what happened. This app reads it, decides what should happen next, suggests a lawyer, and drafts a kind reply. A person approves before anything is sent.

**Live:** https://benefits-intake-attorney-match.demo.tanglement.ai · all people, firms and numbers are invented · not legal advice

## Try it in three minutes

1. Press **1 · Denied, appeal clock running**. Four checks run side by side (safety, medical evidence, work history, deadline), each quoting the sentence it relied on. The appeal date is computed, lawyers are ranked with reasons, and a firm with no open slots is greyed out.
2. Tick **make the model say something wrong** and run it again. The reply promises approval and invents a dollar figure, so it is blocked and standard wording is used.
3. Press **4 · Someone who needs a call now**. No message is drafted, nothing can be sent, and the case goes to the top of the queue.
4. **Team dashboard:** what is waiting, what is urgent, how often reviewers overrule the suggestion, and a log of who did what.
5. **Matching release gate:** check **v2** (it wins more cases on paper by sending people to firms with no room, so it is blocked), then check **v3** and ship it.
6. **Eval:** accuracy per outcome against a keyword baseline, including the one story it gets wrong.

## Why it is built this way

- **Code decides, the model writes.** Eligibility, deadlines and ranking are plain functions with tests. The model only rewords a message, and that message is checked: no promised outcome, no number it was not given, the appeal date and firm name present.
- **The safest answer wins.** Crisis language beats every other result, and a person calls.
- **A ranking change is a release.** It replays the same cases against firm capacity and has to pass four checks tied to what happens to clients, not just one score.
- **The team owns outcomes.** The dashboard shows what a team lead would look at on Monday: urgent cases still waiting, overrides, blocked drafts.

## Run it locally

```bash
cd projects/benefits-intake-attorney-match
pip install -e ".[dev]"
pytest -q
PYTHONPATH=src python -m intakematch.evaluate   # exits non-zero if the screening gate fails
PYTHONPATH=src uvicorn intakematch.api:app --port 8080
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to have a model write the replies. Without it the app uses standard wording and says so.

## Technical details

| Piece | File |
|---|---|
| Four independent checks and the verdict order | `src/intakematch/screen.py` |
| Ranking, 60-case replay, release gate | `src/intakematch/match.py` |
| Model call and the message checks | `src/intakematch/draft.py` |
| Review queue, overrides, audit log, dashboard | `src/intakematch/service.py` |
| Labelled stories and per-class eval | `src/intakematch/data.py`, `evaluate.py` |

FastAPI, one static page, state in memory (resets on restart). The checks run in a thread pool. The earnings limit and appeal window are simplified demo rules. The readers are pattern based: they miss phrasings they have not seen, which the eval shows, and anything uncertain becomes a question to the person rather than a refusal.
