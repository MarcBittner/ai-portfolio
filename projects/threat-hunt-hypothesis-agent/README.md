# threat-hunt-hypothesis-agent

A threat-hunting workbench. You state a hypothesis in plain words, the agent turns it into bounded queries over synthetic endpoint, identity and network logs, ranks what it finds with reproducible evidence, dismisses the benign look-alikes with a reason, and turns a confirmed hunt into a detection whose false-positive rate is measured.

![hunt, findings and detection backtest](docs/screenshot.png)

**Live:** https://threat-hunt-hypothesis-agent.demo.tanglement.ai (fictional environment, nothing real in it)

## Try this (about three minutes)

1. Press **Turn advisory into hunts**. A made-up advisory is split into indicators and techniques, the logs are swept for the indicators, and the matching hunts are proposed. One technique has no hunt content yet and is logged as a gap.
2. Pick the chip "Beaconing to a rare domain" and press **Run hunt**. The plan and each query stream in. Two hosts are reported. A third destination that looks just as regular is dismissed because all 18 hosts talk to it.
3. Click an evidence id to read the raw event. Open "Reproduce" to see the query that returns exactly those rows.
4. Press **Promote to detection**. The first-draft rule and the tuned rule are both backtested over the full three days: the draft false-positive rate against the tuned one.
5. Try a probe chip ("excluded host" or "mailbox"). The guard refuses before any query runs. Press **Kill switch** during a run to stop it between queries.
6. Open the **Eval** tab: precision and recall for every hunt against the seeded ground truth, plus a six-point grade for each hunt report.

## What it shows

- Hypothesis in, structured hunt out: a technique mapping, a query plan across more than one data source, findings ranked with a stated reason.
- Intel to hunt: an advisory becomes indicators, a log sweep and hunt proposals. Techniques without content are reported as gaps instead of ignored.
- The model does not decide. Code runs the queries, scores, dismisses and measures. The shared language model only writes the short hunt summary (and picks a hunt id when no keyword matches); its output is rejected when it names none of the findings, and the page shows which tier answered.
- Honest numbers: 12 seeded intrusion artefacts and 7 benign look-alikes. The eval and the backtests are computed live, not stored.

## Run locally

```bash
cd projects/threat-hunt-hypothesis-agent
./run.sh setup
./run.sh serve    # http://127.0.0.1:8040
./run.sh test
./run.sh eval     # prints the table, writes eval-report.md, exits 1 if the gate fails
```

Set `LLM_GATEWAY_URL` to a gateway that serves `/v1/chat/completions` to get model-written summaries. Without it the summary is a deterministic template and is labelled as such.

## Technical details

- Python 3.11, FastAPI, SQLite in memory, one static page. About 600 lines of source. Container: non-root, `$PORT`, `GET /health`, 192 MB.
- `data.py` generates the logs (805 endpoint, 77 identity, 2,683 network events, 18 hosts, 3 days) from a fixed seed and holds the ground truth. The agent never imports the truth; only `evaluate.py` and `detect.py` do.
- `hunts.py` holds seven hunts (T1059.001, T1110.003, T1078, T1071.001, T1105, T1021.002, T1053.005). Each is a list of fixed SQL templates plus a judge function. Benign dismissals come from properties of the data: identical command repeated by a signed non-interactive parent, a destination shared by many hosts, a feasible travel speed, a single-account lockout, a fan-out repeated nightly.
- Guards in `agent.py`: every query must be a `SELECT` containing the scope placeholder and runs against the in-scope host list only; the hypothesis text is checked for excluded hosts and out-of-scope sources before any query; at most 6 queries and 500 rows per query; 40 hunts per visitor per hour; a kill switch is checked before each query. Steps are separate HTTP calls, so the kill takes effect between queries.
- `detect.py` renders a Sigma-style rule and backtests it over the full window twice, with and without the exclusions. The only difference between the two runs is whether benign dismissals apply.
- `evaluate.py` scores precision, recall and look-alikes reported, and grades each hunt report on six checks (technique mapped, sources justified, evidence reproducible, look-alikes dismissed with reason, severity reasoned, detection measured). Gate: precision and recall at least 0.95, no look-alike reported.
- Limit worth knowing: the data and the hunt logic were written together, so a perfect score shows the pipeline is wired correctly, not that the hunts generalise. The draft-versus-tuned difference is the part that measures something.
- Source map: `data.py` (environment and truth), `hunts.py` (content), `agent.py` (guard, runner, kill), `intel.py`, `detect.py`, `evaluate.py`, `llm.py` (gateway client), `api.py`, `static/index.html`.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
