# connector-agent-merge-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://connector-agent-merge-gate-demo.tanglement.dev

![change queue with merge gates](docs/screenshot.png)

A marketing data platform pulls ad spend from many platforms into customer dashboards. When AI agents write that connector code, someone has to decide what is safe to ship. The agents' own tests usually pass, even when the numbers are wrong. This demo runs nine sample changes through four merge gates and shows what each gate stops. All data is invented.

## Try it

1. Read the top tiles: **Cleared to merge** is 2 of 9, and **Wrong spend that would ship** is $0.00.
2. Press **Trust agent tests only**. 8 of 9 changes now merge, and $5,278.00 of wrong spend would reach dashboards. Press **Reset**.
3. In **Change queue**, press **CH-102**. **Unit tests** passes, but **Data contract** fails: the code loads $3,850.00 while the platform billed $8,150.00.
4. Press **Send back to agent**. Revision 2 passes all four gates, **What changed** shows the one-line fix, and **Cleared to merge** becomes 3 of 9.
5. Read **Where to focus this week**: it ranks the failures by misreported spend and gives one decision for each.

## Why it is built this way

- The gates run the changed code. A verdict comes from what the code did, not from what the agent said about it.
- The data contract compares each load with the platform's invoice total, per day where it matters. A test written by the same agent cannot do that.
- The security scan reads the syntax tree, so it finds a hard-coded token or a logged email address without running anything.
- The API call budget counts calls, so a lookup per row is stopped before it meets a rate limit.

## Technical details

- Python 3.11 and FastAPI. One static page, no build step, no database, no stored state.
- Each change is a real Python module in `src/gate/changes/`. `src/gate/engine.py` imports it, runs it against sample rows and scans its source.
- Tests: pytest covers the verdict for every change, what escapes when gates are off, every second revision and the API. Ruff lints. Both run in CI.
- Not included: no live agents or platform APIs (revisions are stored samples), no git integration, and visitors cannot submit code. The security scan has three rules and is not a full scanner.

```sh
docker build -t connector-agent-merge-gate . && docker run -p 8080:8080 connector-agent-merge-gate
```
