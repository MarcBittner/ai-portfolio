# biomarker-report-fact-gate

An AI writes a plain-language summary of a blood panel. Before the member sees it, code checks every number and claim in that summary against the panel it came from. One invented value blocks the report; the member gets a checked template instead, and the writer cannot be promoted to production.

**Live:** https://biomarker-report-fact-gate.demo.tanglement.ai (five synthetic members, twelve markers each, no real results).

## Try this (about 3 minutes)

1. **Check the fluent writer on every member.** It reads well. The checker finds an inflated value, a flagged result that was dropped, and edge-of-range results stated with no hedge.
2. **Show a blocked report.** The failing words are marked in the text, next to the panel row they contradict.
3. **Try to promote the fluent writer, then the confident one.** Both are blocked and the reason names the counts. The confident writer has correct numbers but states a diagnosis and flips a trend. **Promote the grounded writer** and it passes.
4. **Edit the text yourself.** Change a number or a status word and check it again.
5. **Ask a live model to write the report.** The shared gateway answers, the checker grades the answer, and the page shows what the member would actually see. If the model is small and drifts, you see it blocked.

## Why it is built this way

- **A fabricated number in a health report is the failure that cannot be allowed.** So the check is code, not a second model: every number must be a value, a previous value or a reference bound from the panel.
- **Numbers are not enough.** The checker also tests status words ("within range" for a high result), trend direction against the previous draw, diagnosis and certainty language, results sitting at the edge of their range stated without any hedge, and out-of-range markers the report never mentions.
- **The checker is checked.** Known faults are seeded into clean reports; the gate refuses to run on a checker that misses one or raises a false alarm on clean text (21 of 21 caught, 0 false alarms).
- **Zero tolerance gate.** A writer ships only if no member's report fails any check. There is no blended score to hide behind.
- **Offline first.** The three writers are deterministic, so results reproduce exactly with no model. The live model is an extra, and the page names which model answered.

## Run locally

```bash
cd projects/biomarker-report-fact-gate
./run.sh setup && ./run.sh serve     # http://127.0.0.1:8062
./run.sh test
```

## Technical details

- Python 3.11, FastAPI, no database; state is the current production writer, held in memory.
- `checker.py`: splits text into clauses, finds the one marker a clause names, and compares status, trend and numbers to the panel. A clause naming several markers is only checked for numbers and diagnosis language.
- `gate.py`: per-member evaluation, the zero-tolerance gate, and the seeded-fault audit.
- `live.py`: calls the shared gateway (`LLM_GATEWAY_URL`), checks the reply, and falls back to the grounded template when it fails a check.
- Limits: the reference ranges and edge band (6% of range width) are fixed, synthetic and not clinical advice. Numbers inside quoted units or dates would need an allow-list entry.
- Container contract: `Dockerfile`, `$PORT`, `GET /health`, 192 MB.
