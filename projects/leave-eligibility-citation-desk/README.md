# Leave eligibility, with the rule behind every answer

An employee writes, in their own words, why they need time off. The app reads the facts, applies the leave rules and either answers with a citation for each rule, or sends the request to a leave specialist and says exactly why.

**Live:** https://leave-eligibility-citation-desk.demo.tanglement.ai

Simplified summaries of public law, made-up requests. Not legal advice.

## Try it (about three minutes)

1. **New baby, California.** Answered. Each rule shows whether it is met and which words in the message it came from.
2. **Hours right at the limit.** Not answered. "About 1,260" is too close to the 1,250 line to trust memory, so a specialist checks the record.
3. **Headcount not mentioned.** Enter the number and your name under *Specialist review*. The answer is produced and logged.
4. **Caring for the aunt who raised me.** The rule needs judgment, so the specialist has to write the decision down.
5. **Try to fool it.** Claims a model could make up, each refused.
6. **Run the labelled cases.** Results by kind of case, including the ones sent to a person that did not need to be.

*Check with the model too* asks a language model to read the same message. The page says which model answered, or that none did.

## Why it is built this way

A wrong yes or no lands on someone at a hard moment. So the model never decides. It may only point at facts, and each fact has to quote the employee's own words. Plain code checks the quote, applies the rules and decides whether anyone can be answered without a person. If the model and the built-in reader disagree, a person looks.

The release gate is simple: no wrong answers on the labelled cases, and every made-up claim refused. Sending too much to people is reported as a cost, not hidden.

## Technical details

- Python 3.11, FastAPI, one static page. State is in memory.
- `src/gate/domain.py`: rules with citations (federal FMLA, California CFRA, New York Paid Family Leave), sample requests, bad model claims.
- `src/gate/engine.py`: offline pattern reader, quote verification, rule tests (met, not met, unknown, judgment), routing.
- `src/gate/llm.py`: shared LLM gateway client (`LLM_GATEWAY_URL`). Without it the app works on the offline reader alone.
- `src/gate/evaluate.py`: labelled set scored on the offline reader. `PYTHONPATH=src python -m gate.evaluate` exits non-zero when the gate fails.
- API: `POST /api/run`, `POST /api/resolve`, `GET /api/audit`, `GET /api/eval`, `GET /health`.

```bash
pip install -e .[dev] && pytest -q
uvicorn gate.api:app --app-dir src --port 8080
```

Not covered: pregnancy disability leave, military family leave, intermittent leave, leave already used this year, and most state programs.
