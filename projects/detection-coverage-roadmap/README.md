# detection-coverage-roadmap

A console for running a detection engineering program. It answers four questions for a fictional multicloud company: what can we actually detect, which telemetry is missing or paid for and unused, can a model help close the gaps without lowering the bar, and what should the team do next.

Coverage here means proven, not claimed. Every rule is replayed against an emulated attack. In the seeded program five techniques have a rule and only three of them hold: one rule silently stopped matching after a field was renamed, another fires all day on normal builds.

Live: https://detection-coverage-roadmap.demo.tanglement.ai

All systems, names and events are invented.

## What to try (about three minutes)

1. Read the top row: rules claimed, techniques proven by replay, risk-weighted coverage, time to detect, noise.
2. The technique "Cloud audit logging disabled" is preselected. Press **Draft with AI**. A model writes the rule; the quality gate runs it as SQL and shows each check. If the model fails twice, the page says so and shows a template instead.
3. Press **Approve and merge**. Coverage and the roadmap recalculate, and the audit log names the approver.
4. Press **pinned to one actor**. The rule catches the rehearsed attack and misses the same attack done by someone else. It cannot be merged.
5. Pick "Withdrawal signed outside policy". Nothing can detect it until the signing logs are onboarded in the data catalog. Onboard them (simulated), then draft again.
6. Press **Write leadership brief**. A model words the summary; code rejects it if it contains a figure that is not in the facts.

## Why it is built this way

- A rule that exists is not a rule that works, so coverage comes from replay.
- The model proposes logic. Code owns the data source, the owner, the SQL and the verdict.
- A detection that names an account or address is easy to evade, so the gate refuses it and replays a second variant of every attack.
- Nothing ships without a named person, and the gate runs again at merge time.
- Roadmap order is risk removed per engineer day, including the cost of onboarding data.

## Run it

```
pip install -e ".[dev]"
uvicorn covroad.api:app --port 8080
python -m covroad.evaluate
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to use a model. Without it everything works from templates and says so.

## Technical details

- Python 3.11, FastAPI, SQLite, one static page. No database server.
- Detections are JSON files in `src/covroad/detections/`. `engine.py` validates them, compiles them to SQL with a sliding window function, and binds every value as a parameter. Field names come from a fixed list.
- The gate: schema, telemetry ready, fields present in the source, no pinned actor or address, owner and runbook, fires on the attack, fires on the evasion variant, at most 3 alerts on a normal day.
- `python -m covroad.evaluate` runs good and deliberately broken rules for all twelve techniques through the gate and fails on a wrong verdict or on a newly failing merged rule. The two seeded failures are listed as known.
- Time to detect is modelled: first attack event to the first scheduled run after the source's delivery delay. It is not a measurement of a real pipeline.
- Data cost is GB per day times an assumed price per GB.
- Model calls: one draft plus at most one repair round fed with the failed checks. The page shows the model name and tier.
- State is in memory and shared by all visitors. **Reset demo** restores it.
- Limits: twelve techniques, one attack and one variant each, a small synthetic baseline day. Noise counts show the gate working, not real alert volumes.
