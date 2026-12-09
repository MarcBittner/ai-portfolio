# petition-evidence-criteria-mapper

An extraordinary-ability visa petition is won on its exhibits: the attorney has to show that the client meets enough of eight legal criteria, and every claim has to point at a document. This page takes a client's exhibits, maps each one to the criterion it supports with the exact words that support it, and counts how many different criteria are covered. A model proposes the mapping; code checks that every quoted passage is really in the exhibit, that the criterion fits the exhibit, that nothing supporting was missed and no noise was mapped, and that the count and the "ready to file" call follow from the bar. Sending the packet to the attorney is simulated.

**Live:** https://petition-evidence-criteria-mapper.demo.tanglement.ai · all clients, exhibits and numbers are made up.

## Try this (about three minutes)

1. **A machine-learning researcher with a full file.** Press "Run it": four exhibits map to awards, judging, press and scholarly articles, each with its quoted passage; the lease and the holiday card are left out. Four distinct criteria against a bar of three means file-ready. Press "Send mapping to the reviewing attorney (simulated)".
2. **A founder who is two criteria short.** The personal statement sounds persuasive but proves nothing, so it is not mapped. Two criteria means not ready, and the packet lists what to ask the client for.
3. **Three exhibits, only two criteria.** Two awards and one article: three exhibits, two distinct criteria. Counting exhibits would say "ready"; the check says no.
4. **Bad mappings.** Five wrong answers (an invented quote, a reviewer invitation filed as an award, exhibits counted instead of criteria, noise treated as proof, an exhibit that was never uploaded). Each is rejected with the reason.
5. **Ask the model first** sends the exhibits to a small shared model. The page says which model answered; if its answer fails a check, the rule-derived mapping is shown instead and the page says so.

## Why it is built this way

- An attorney reviewing AI-drafted work needs to see the source next to the claim. A quote that cannot be found in the exhibit is thrown away before anyone reads it.
- Counting is where drafts go wrong: three exhibits are not three criteria. The count is code, not a model sentence.
- A "needs more evidence" answer is as useful as "ready": it tells operations what to ask the client for.
- Nothing is filed from this page; it prepares a review packet.

## Run it locally

```bash
cd projects/petition-evidence-criteria-mapper
pip install -e ".[dev]"
PYTHONPATH=src uvicorn gate.api:app --port 8080
PYTHONPATH=src python -m gate.evaluate      # exits 1 if the gate fails
pytest -q
```

Set `LLM_GATEWAY_URL` to turn on "Ask the model first". Everything else is identical without it.

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page. State is in memory; 256 MB container, `GET /health`, `$PORT`.
- **Criteria:** eight categories (awards, membership, press, judging, original contributions, scholarly articles, critical role, high salary); the bar is three distinct criteria.
- **Verifier:** cited exhibit exists; criterion is one of the eight; quote is a verbatim substring of the exhibit; criterion equals the one the exhibit supports; the set of mapped exhibits equals the set of supporting exhibits; `criteria_met` equals the number of distinct criteria; the verdict follows the bar.
- **Shared model:** the proposal comes from the shared gateway; the UI labels the tier that answered and falls back to the rule-derived mapping when the reply is unusable.
- **Limits:** the exhibits are short synthetic texts with one labelled criterion each; a real exhibit can support several criteria and needs legal judgment this demo does not claim.
