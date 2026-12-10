# pluggable-alert-investigator

An AI agent that investigates a security alert across whatever tools a customer has connected so far. Each integration is one file. Connect another and the same alert is answered better.

**Live:** https://pluggable-alert-investigator.demo.tanglement.ai · every user, machine, address and event is invented.

![An investigated alert with verdict and open questions](docs/screenshot.png)

## Try this (about three minutes)

1. Press **ALR-1**. Only the identity provider is connected. The agent sees five denied MFA prompts and one accepted, and says that is not enough to act on. It lists what it cannot see yet.
2. Press **Connect cloud audit log**. The same alert is now **malicious**: the new session made itself an access key and an administrator.
3. Connect the file storage too: 412 files left from the same address.
4. Press **ALR-2**. Nothing harmful, but nobody has said what that address is. Connect the endpoint agent, then press **That address is our company VPN**. It closes as benign.
5. Press **ALR-3**, a different person on the same address. The note is already applied.
6. Under **File storage**, press **See its one file**: that is the whole integration. Press **Send the batch again, changed**: repeats are ignored and the record whose format changed is set aside with the reason.

## Why it is built this way

- **A new source is one file** in `connectors/`: how to read one record, and what questions the source can answer. There is no registry to edit.
- **Every record passes one contract.** A vendor format change shows up as a set-aside record with a reason, not as a quiet hole in an investigation.
- **The model plans and writes, code decides.** The model orders the questions and drafts the summary. It cannot add a question, and a summary that cites evidence that does not exist, or disagrees with the verdict, is thrown away.
- **Missing data is stated.** An investigation never reads silence from an unconnected tool as a clean result.
- **Analyst feedback is reused, within limits.** A note about an address applies to later alerts, but cannot close one that shows signs of takeover.

## Limits

Four small invented sources and three alerts. The checks are written for this one kind of alert. State is in memory and no action is carried out.

## Run it

```
pip install -e ".[dev]"
uvicorn alertinv.api:app --port 8080
pytest -q
```

Set `LLM_GATEWAY_URL` to enable the model. Without it, code orders the questions and writes the summary, and the page says so.

## Technical details

Python 3.11, FastAPI, SQLite in memory, one static page.

| File | What it does |
|---|---|
| `src/alertinv/schema.py` | The common event shape, the connector contract, quarantine |
| `src/alertinv/connectors/` | One file per integration, discovered at start |
| `src/alertinv/store.py` | Events indexed by user and time and by address and time; redelivery is a no-op |
| `src/alertinv/agent.py` | Plan, evidence checks, gaps, verdict |
| `src/alertinv/narrate.py` | Model summary and the citation check |
