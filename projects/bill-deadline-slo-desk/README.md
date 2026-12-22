# bill-deadline-slo-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://bill-deadline-slo-desk-demo.tanglement.dev

![reliability desk with seven stuck bills](docs/screenshot.png)

A company with many sites relies on a service to read, check and pay its utility bills. When that service breaks, bills go past due, fees pile up and power or gas can be cut off. This desk is for the manager who runs reliability and on-call for such a service. It puts service levels, the open incident, the bills at risk and the team's night pages on one screen. The data is invented.

## Try it

1. Press **Reset sample data**. The top box says 7 bills due within 48 hours are stuck, and the **Pay** card shows **page**.
2. Under **Open incident**, pick a name in **Incident commander** and press **Take command**, then **Fail over to backup bank connection**. The top box turns green. **Pay** drops from **page** to **ticket**, because the last three days still spent budget too fast.
3. Press **Resolve incident** with the fields empty. The desk refuses and names what is missing.
4. Fill **Root cause** and **Follow-up action**, choose an **Owner**, and press **Resolve incident**. The incident joins **Incident record** and the mean time to recover changes.
5. Under **On-call load this week**, press **Give tonight to Dana**. Tonight's shift moves off the engineer marked **overloaded**.

## Why it is built this way

- Bills at risk come first, because a burn rate alone does not tell anyone what the customer will lose.
- Alerts use two time windows each, so a short blip does not wake anyone and a fixed fault stops paging quickly.
- A runbook cannot run without a named commander, and an incident cannot close without a cause, an action, an owner and a date.
- The alert rules are generated from the same targets the screen uses, so the two cannot drift apart.

## Technical details

- Python 3.11, FastAPI and one static page of plain JavaScript.
- `slo.py` computes error budgets and multiwindow burn rates, and writes Prometheus alert rules at `/rules.yaml`. `/metrics` serves the matching counters. `/docs` lists the API.
- State is in memory, shared by all visitors, and returns to the sample data on restart.
- Tests (pytest) cover the budget arithmetic, the two-window rule, the generated YAML, the incident flow and the on-call handover.
- Not included: sign-in, storage, real paging or bank connections, and a running Prometheus. The hourly data means the windows shorter than an hour read the latest hour here.

```sh
docker build -t bill-deadline-slo-desk . && docker run -p 8080:8080 bill-deadline-slo-desk
```
