# citizen-automation-safety-gate

People outside engineering now get working automation scripts from an AI assistant: text the leads, refund the fees, push the deals to a spreadsheet. This is a gate that reads each script before it touches the CRM, SMS, email or payments. Fixed rules decide whether it ships, goes to an engineer, or is blocked. A rehearsal shows what one real run would do. A model explains the result in plain words and can propose a fix, but its words and its fix are accepted only if code agrees.

**Live:** https://citizen-automation-safety-gate.demo.tanglement.ai (always on; a fictional brokerage, made-up data, no sign-in).

## Try it in three minutes

1. **A script that looks fine.** The second script, "Text everyone who viewed a listing", is preloaded. It skips people who opted out, so it reads as careful. The verdict is *engineer review* and the rehearsal shows why: one run would send 3,905 texts, 218 of them to a number that was already texted in the same run, and 1,971 landing between 9 pm and 8 am local time.
2. **Fix it.** Press *Apply the reviewed fix*. The banner under it turns *ship*, and the rehearsal drops to 0 repeats and 0 night messages.
3. **A block.** Open script 4, "Send closed deals to a spreadsheet tool". It posts buyer emails and ID digits to an outside address. Blocked, and a blocked script is never run, even in rehearsal.
4. **A payment that retries.** Open script 3. The first refund request times out after the provider processed it, the script retries, and one payee is paid twice ($250.00 too much). The fix adds an idempotency key and the rehearsal shows no double payment.
5. **The model.** Press *Explain with the model* and then *Ask the model to fix it*. The page says which model answered. A reply with an invented number, a false "safe to run", or a fix that deletes the work is rejected and shown as rejected.
6. **Eval tab.** 15 labelled scripts with expected verdicts and rules, nine hostile model replies, and the one gap we know about (a secret built by joining strings), reported instead of hidden.

## Why it is built this way

- **Code decides, the model narrates.** The verdict comes from rules and a rehearsal. The model cannot change it, and it never sees the power to approve anything.
- **Rehearsal beats opinion.** "No idempotency key" is a rule; "this pays 1 payee twice" is evidence. Both show.
- **Untrusted code is never run.** Only the five built-in scripts are rehearsed. Pasted, edited or model-written code is analysed with the Python parser and not executed.
- **A fix has to improve the verdict.** A model fix must still do something with the connectors, keep the `run` signature and score strictly better; otherwise the stored, engineer-written fix is shown and the page says so.

## Run it

```
pip install -e ".[dev]"
python -m automation_gate.evalrun          # offline eval, exit 1 on a regression
LLM_GATEWAY_URL=... uvicorn automation_gate.api:app --port 8080
pytest -q
```

Without `LLM_GATEWAY_URL` everything works except the two model buttons, which say the model is unavailable and show the code-written text.

## Technical details

- Python 3.11, FastAPI, one static page. In-memory only; 256 MB container, `GET /health`, `$PORT`.
- `rules.py`: `ast` checks for outside network libraries, unsafe imports and calls, hard-coded secrets (name-based and `Bearer` values, redacted in findings), bulk sends without opt-out, repeat, rate-limit or quiet-hours guards, payment calls without `idempotency_key`, side effects outside a function that takes `dry_run`. Verdict is the worst severity.
- `sim.py`: seeded rehearsal world (4,200 leads with 6% repeated numbers and 7% opt-outs, 40 deals, 3 refund requests), restricted builtins and imports, fixed clock of 19:40 Pacific, a payment provider that processes the first request and then times out.
- `validate.py`: an explanation may contain only numbers present in the findings or rehearsal, no links, no approving words unless the verdict is ship. A fix must parse, keep `run(crm, sms, email, payments, dry_run=True)`, call at least one connector, and lower the verdict rank.
- `llm.py`: shared gateway (a busy answer is retried up to four times, ten seconds apart; the rehearsal flags more than 2,500 texts in one run) at `LLM_GATEWAY_URL`; the offline tier counts as unavailable so the page never labels canned text as a model. `/api/explain` and `/api/fix` return `tier` and `label`.
- Known gap: a secret assembled from string pieces is not detected (listed in the eval). Compensating control: unknown imports and unsafe calls are blocked, and secrets cannot reach the connectors except as code.
- Rehearsal numbers are exact for the fixed seed and are pinned in the tests.
