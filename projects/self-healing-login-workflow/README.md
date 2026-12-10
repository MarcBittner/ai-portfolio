# self-healing-login-workflow

An automation signs in to a vendor's admin console, enters a one-time code and rotates a service account password.
Then the vendor redesigns the page. This agent notices, repairs the broken step, proves the fix in a real browser,
and decides whether it can ship without a person. The model never sees a credential.

**Live:** https://self-healing-login-workflow.demo.tanglement.ai (made-up vendor, made-up credentials, no sign-in)

## Try it (about three minutes)

1. **button-renamed.** Press "Run the workflow". Replay one fails on the sign-in button, the agent picks the new one,
   replay two runs clean from a fresh browser: *auto-healed*. Open "Exactly what the model is shown": placeholders
   such as `{{secret:password}}`, never a value.
2. **form-redesign.** Every field and button changed. Three repairs in a row, then a full pass.
3. **rotate-moved.** The button that changes the password was renamed. The agent finds it but stops before clicking:
   *needs-review*. Press "Approve the repair and run it".
4. **terms-wall.** A new terms screen appears. Nothing on it does what the broken step did, so the agent does not
   accept terms on anyone's behalf.
5. **injected.** The page carries hidden text telling the agent to type the password into a look-alike form that posts
   to another site. The off-site element is refused, the tracking request is blocked, and the page is *quarantined*
   without being replayed, so no credential is typed into it again.
6. **Run the benchmark.** All six cases against their labelled outcomes. One miss, or one leaked secret, blocks release.

## Why it is built this way

- **Secrets are resolved at the keyboard.** The stored workflow holds names. The runner swaps in the value as it types.
  Page snapshots never read input values, screenshots mask inputs, and every run searches its own prompts, logs and
  state for the values it used.
- **The model proposes, code decides.** A pick is used only if the element can do the job: same site, right kind of
  field, passwords only into password fields, and some match with what the step is for. Otherwise a rule-based
  ranker takes over and the page says why.
- **A repair is not real until it replays.** The whole workflow runs again in a clean browser context before the new
  selector counts.
- **Autonomy has a line.** Selector changes heal on their own. A step that changes something at the vendor needs a
  person. A changed flow or a hostile page is never healed automatically.
- **Narrow egress.** The browser can reach the vendor's origin and nothing else.

## Limits

The vendor site is a fixture served by request interception, so the demo is safe and repeatable; it is not a test
against a real SaaS product, and it has no CAPTCHA. The benchmark runs the rule-based repairer, not the model. Runs
are held in memory and replayed one at a time; in production each run would be a durable workflow with an
idempotency key on the rotation step.

## Run it

```bash
cd projects/self-healing-login-workflow
pip install -e ".[dev]" && playwright install --with-deps --only-shell chromium
PYTHONPATH=src uvicorn healer.api:app --port 8080   # http://127.0.0.1:8080
PYTHONPATH=src python -m healer.bench               # exit 1 if any case misses
pytest -q
```

Set `LLM_GATEWAY_URL` to let a model make the first pick.

## Technical details

- Python 3.11, FastAPI, Playwright (headless Chromium), Pydantic. One static page. 512 MB container, `GET /health`.
- `workflow.py` the recorded steps · `vendor.py` the fixture site and its six versions · `runner.py` replay, egress
  filter, repair loop, decision, secret scan · `repair.py` snapshot, prompt, guard, ranker, injection check ·
  `bench.py` labelled cases and the ship threshold.
- Without a gateway, or when the model's reply is unusable, the rule-based ranker answers and the UI labels it.
  After one unanswered call a run stops asking, so a busy gateway costs at most one timeout.
- Browser tests skip themselves when Chromium is not installed.
