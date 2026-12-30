# Platform gate tuning desk

A shared pipeline runs the same checks on every product. A check that blocks too much gets switched
off; one that only warns proves little to an auditor. This app replays build results against each
setting and shows the trade.

The builds and results are made up. No pipeline or cloud account is connected.

**Live demo: [platform-gate-tuning-demo.demo.tanglement.ai](https://platform-gate-tuning-demo.demo.tanglement.ai)**

## Try it

1. Press **Guided tour**, or set each gate to block, warn or off and read the four numbers.
2. Press **Suggest a setting** and read the reason for each gate.
3. Paste lines of `build,gate,verdict` into **Use your own results**.

## How it decides

- `core.py` holds the gates, the seeded history and the replay. No model is used.
- A blocked build with no real fault counts as a good build blocked, at 45 minutes of waiting each.
- The suggestion blocks a gate when at least 30% of its alarms are real, and always blocks the secret
  scan and signing. It silences a noisy rule only when real faults are at most one in ten of its alarms.
- Limits: the control names show which run is evidence for what; they are not an audit opinion. Your own
  results have no noisy-rule marking, so silencing does nothing on them.

## Run

```
pip install -e '.[dev]'
pytest
uvicorn gatedesk.api:app --app-dir src --port 8080
```
