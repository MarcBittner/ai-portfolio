# intrusion-replay-triage-gate

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://intrusion-replay-triage-gate-demo.tanglement.dev

![a finding on model weight reads, investigated, with one containment step done](docs/screenshot.png)

A security team wants an AI agent to investigate alerts around model training, inference, datacenter hardware and staff accounts. Before it may act, someone has to know what it misses, when it is fooled, and whether containment really worked. This demo replays labelled incidents to answer that. All data is invented.

## Try it

1. Click **Research agent copied evaluation datasets**. Set **Agent version** to `triage-v1` and press **Investigate**: it says *benign* because a web page told it to. Choose `triage-v2` and press **Investigate**: *threat*.
2. Click **Training orchestrator read model weight shards** and press **Investigate**. Type a name in **Approver**, press **Revoke session s-88**, then **Verify containment**: *not contained*, an access key is still in use.
3. Press **Disable access key k-02**, then **Verify containment** again: *contained*.
4. Open **Replay gate**. Choose `triage-v1` and press **Run replay**: *blocked*. Choose `triage-v2` and press **Run replay**: *passes the gate*. Press **Let this version run reversible actions**. Then open **Findings**, click **Engineer session reused from a new network** and press **Investigate**: the agent revokes the session by itself.
5. Open **Coverage and roadmap**. The slow data collection that `triage-v2` misses is at the top.

## Why it is built this way

- An agent earns the right to act by replay. It may not miss more than the analyst baseline, raise more false alarms, or close a finding without reading every source it needs.
- Only a structured change record can excuse activity. Text inside a log is data, so an injected note cannot close a case.
- Even a trusted agent runs only reversible actions, and only when two independent sources agree. Actions that destroy data are never available here.
- Containment is checked against every access path, because revoking a session does not stop a leaked key.

## Technical details

- Python 3.11, FastAPI (`/docs` lists the API), one static page with plain JavaScript.
- `triage-v1` and `triage-v2` are rule-based investigators that stand in for two agent behaviours, so every result is repeatable. With `OPENAI_API_KEY` set, a third version, `triage-model`, sends the same evidence to a chat completions model (`OPENAI_MODEL`, `OPENAI_BASE_URL`). A reply that cites events that do not exist is rejected. The live demo runs without a key, and the model path is tested only against a fake endpoint.
- The answer key and the analyst verdicts are never given to an agent.
- Tests (pytest, run in CI) cover the gate, injected text, missing telemetry, action permissions, containment and the model reply checks.
- Not included: sign-in, real telemetry connectors, storage (state is in memory and shared by visitors), time-to-identify measurement.

```sh
docker build -t intrusion-replay-triage-gate . && docker run -p 127.0.0.1:8080:8080 intrusion-replay-triage-gate
```
