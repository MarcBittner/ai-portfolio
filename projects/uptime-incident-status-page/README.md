# Uptime check to status page

A browser check starts failing. Three questions follow: is it real enough to wake someone, what caused it, and what do customers get told? This app walks that path end to end, from the Playwright check to the public status page.

Live: https://uptime-incident-status-page.demo.tanglement.ai

All services and data are made up. Nothing outside the app is touched.

## Try it (3 minutes)

1. The first situation is already selected: checkout breaks after a release. Press **Investigate**. The failure is confirmed in all four regions, the on-call chain starts, and the release is proven at fault.
2. Press **claim it is fixed**, then **Publish**. It is refused, with the reason. Try **leak internals** too.
3. Select the situation again to reset, press **Investigate**, then **Publish**. The status page changes.
4. Pick **Payments time out, and a deploy just happened**. The release is a red herring; the advice is not to roll back.
5. Pick **One region fails twice**: nobody is woken. Pick **Sign-in fails now and then**: it says the cause is not proven.
6. Tick **let a model draft the text** and investigate again. A draft that breaks a rule is shown to you and replaced.

## Why it is built this way

- **A page has to be earned.** One failed check is noise. An incident needs repeated failures in more than one region.
- **A cause has to be proven.** A release that merely happened first is not enough; it takes a second piece of evidence. Short of that, the answer is "not proven".
- **The model writes, code decides.** The summary must cite evidence that exists. The public text may not leak internals, claim a fix, promise a time or blame a vendor.
- **The same checks apply to people.** An edited update goes through the identical gate, because 3 a.m. is when someone pastes a commit hash onto the status page.

## Technical details

Python 3.11, FastAPI, one static page with no build step.

| File | What it does |
|---|---|
| `src/pageline/scenarios.py` | the checks, per-region results and evidence |
| `src/pageline/engine.py` | incident confirmation, root-cause scoring, paging chain |
| `src/pageline/guard.py` | rules for public text and for the engineer summary |
| `src/pageline/ai.py` | one model call, validated, with a code-written fallback |
| `src/pageline/evaluate.py` | seeded noisy variants, scored per situation |

Run it:

```bash
pip install -e ".[dev]"
uvicorn pageline.api:app --reload
pytest -q
python -m pageline.evaluate
```

Set `LLM_GATEWAY_URL` to any OpenAI-compatible endpoint to enable model drafts. Without it everything still works, and the page says the text came from code.

The Playwright scripts are shown as the thing being monitored; this app replays recorded results and does not run a browser. Paging is displayed, not sent. The evaluation scores hand-written rules against generated variants, so it shows the rules hold under noise, not how they would do on real incidents.
