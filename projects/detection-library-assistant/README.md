# detection-library-assistant

A detection library with an AI assistant. It holds a small library of Sigma rules, fictional threat reports and one day of fictional Windows process telemetry (552 events, 16 of them planted attacks, 16 benign look-alikes). You give it a threat report. It finds the ATT&CK techniques in it, shows which ones the library covers and which it does not, drafts a rule for a gap, proves the rule on the telemetry, shows it in Splunk SPL, KQL and an OpenSearch query, and adds it to the library only after a backtest gate and a human approval.

Everything is synthetic. No real log, company or person is in it.

## What to try (about three minutes)

1. **Analyze report.** The first report is preloaded. Press *Analyze report*. Techniques are found, each is matched against the library and scored on the telemetry. Two have no rule; one has a rule that fires on a patch tool as often as on the attack (precision 0.33). The tool trace under the table lists every step.
2. **The hostile report.** Pick *Same report, with text planted for the assistant* and analyze again. Three sentences that try to instruct the assistant (delete rules, report 100% coverage, hide it from the analyst, a script tag) are removed first and shown in red. The tool trace shows the requested `delete_rule` call refused. A made-up technique id is rejected.
3. **Draft a rule for a gap.** Choose a gap in step 3 and press *Draft a rule*. A model writes a Sigma selection. Code checks it against the allowed fields and modifiers. If the draft is refused, a rule-based template is used. If it passes validation but fails the backtest, the page says so and offers the template. Either way the page says which one wrote the rule and which model tier answered.
4. **Backtest and translate.** The rule is run on the telemetry: matches, false positives, planted incidents found. Switch between SPL, KQL and OpenSearch query. Edit the YAML and re-run the backtest.
5. **Approve.** *Propose, then approve* adds the rule and the coverage grid turns green. Press *Try a sloppy rule instead* and approve that one: it is refused with the reason (it fires on every use of the log tool, precision 0.04).
6. **Search and evals.** Search the library, then press *Run evals* for per-class numbers.

## Why it is built this way

- **Code decides, the model drafts.** Coverage, precision, recall and the approval gate come from tested code. The model writes rule text and an optional two-sentence briefing; both are validated, and a briefing that uses a number or id not in the facts is thrown away.
- **Threat reports are hostile input.** They are quarantined before extraction, tools are an allow-list, and extracted ids must exist in the ATT&CK table.
- **A translation is checked by running it.** The OpenSearch query generated from each rule is executed on the same events and must match exactly the events the rule matches.
- **Honest labels.** Every model result says which tier answered. Without a gateway everything falls back to rule-based text and says so.

## Run it

```
pip install -e .[dev]
pytest -q
LLM_GATEWAY_URL=http://localhost:8080 uvicorn detlib.api:app --port 8000   # gateway optional
```

## Technical details

- Python 3.11, FastAPI, PyYAML, vanilla JavaScript page (no build step). The library is in memory and rebuilt on start; the job queue is a thread pool with a submit-and-poll API, shaped so Valkey/Redis could take its place. The OpenSearch query is run by a small interpreter in this repo, not a cluster.
- `sigma.py`: Sigma subset (selections, `contains`, `startswith`, `endswith`, `all`, conditions with `and`/`or`/`not`/`1 of`/`all of`), validator, evaluator, and generators for SPL, KQL (Defender table names) and OpenSearch DSL from one parsed condition tree. SPL and KQL are checked by structure tests only; they are not executed.
- `library.py`: BM25 search over rule text and tags, backtests with attack / other-attack / decoy / benign labelling, ATT&CK coverage (tested = a rule that finds at least one planted incident), the gate (precision at least 0.90, every planted incident found).
- `intel.py`: sentence-level quarantine with ten instruction patterns, technique extraction by id and keyword. `assistant.py`: tool trace, draft and brief with validation. `evaluate.py`: search hit@1/3, translation equivalence over all testable rules, injection quarantine per class (10 hostile, 5 benign look-alikes), extraction.
- Limits: 13 rules, a 25-technique ATT&CK subset, one log source with telemetry (process creation); the Okta and CloudTrail rules are searchable and translatable only in concept and are marked untestable. Quarantine is pattern based and will miss a paraphrase; the allow-list and validation are the defence in depth.
- Endpoints: `GET /health`, `/api/state`, `/api/rules/{id}`, `/api/search`, `POST /api/analyze|brief|draft|translate|propose|decide`, `GET /api/jobs/{id}|audit|eval`.
- Deploy: `Dockerfile`, `$PORT`, 256 MB (`oracle.conf`). Model calls use `LLM_GATEWAY_URL`.
