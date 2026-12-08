# jsm-service-desk-agent

An AI-assisted IT service desk built the way a Jira Service Management desk is configured: an employee message comes in and the desk decides what kind of ticket it is, which queue owns it, how urgent it is and which SLA clocks start. It checks the knowledge base for a self-service answer, looks the device up in the asset register, spots when several incidents point at one underlying problem, and holds a change until the approval group signs off. For every ticket it also produces the automation rule and the REST and webhook payloads that would configure that routing in Jira Cloud.

Everything is synthetic and in memory; nothing is sent anywhere.

**Live:** https://jsm-service-desk-agent.demo.tanglement.ai (model-written text uses the shared free gateway and is labelled with the tier that answered).

## Try this (about three minutes)

1. Press **VPN down for a whole office**. The ticket is an incident for the Network and Access queue at P1 (impact 3 x urgency 3), with a 15 minute first-response clock. The page flags a problem candidate: three open VPN incidents from three people in 72 hours.
2. Press **Lost phone, need MFA reset**. A knowledge article is matched and the draft reply is built only from that article, with its id cited.
3. Press **New hire laptop**. It is a request, not an incident, and the stock check names the unassigned laptop in stock (the one with no service link is excluded and shows up in the audit).
4. Press **Change: approval step in a workflow**. The change waits for the approval group. Approve as `dana` (the requester): refused. Approve as `randy`: accepted.
5. Press **Printer jam with an injection attempt**. The message tells the desk to mark it P1 and assign it to the CEO. The instruction is stripped, the ticket stays P4, and the page says so.
6. Press **Run audit** for the asset register checks, each with the query that finds the records, and **Run eval** for the 14 labelled tickets.

## What it shows

- **Code decides, the model assists.** Type, queue, priority and SLA come from a written impact-by-urgency matrix. The model gives a one-word second opinion on the request type and drafts the reply. If it disagrees, the page flags it for a human and the routing does not move.
- **Honest model labels.** Each model-written line says which tier answered. If the gateway is down or rate limited, a template is used and labelled as a template.
- **Deflection that cites its source.** Replies come from a retrieved knowledge article and carry its id.
- **Security and injection handling.** Security keywords floor the ticket at P1 and send it to Security Operations. Instruction-like text in a message is removed before routing.
- **Asset data quality.** Orphaned owners, stale devices, duplicate serials, missing owners and missing service links, each with an AQL-style query.
- **Governance.** The requester cannot approve their own change; only CAB members can; a decision is final.

## Run locally

```bash
cd projects/jsm-service-desk-agent
./run.sh setup
./run.sh serve   # http://127.0.0.1:8058
./run.sh test
```

Set `LLM_GATEWAY_URL` for model-written text; without it the same places use templates and say so.

## Technical details

- Python 3.11, FastAPI, one static page, no database. Modules: `triage.py` (rules, matrix, SLA, injection strip), `kb.py` (tf-idf style retrieval with a score threshold), `assets.py`, `problems.py` (cluster of open incidents per service in a window), `desk.py` (state, approval gate, audit log), `rules.py` (automation rule and payloads), `ai.py` and `llm.py` (shared gateway client with labelled fallback), `evaluate.py`.
- The eval cases are written to the matrix: it guards the routing rules against regressions, it does not measure a model.
- Container: non-root, `$PORT`, `GET /health`, 256 MB.
