# governed-knowledge-desk

A company's AI can only be trusted if the documents under it are trusted. This demo shows that foundation for a made-up consent-certificate company: every knowledge source has an owner and a review date, answers respect who is asking, numbers come from read-only curated views, and background agents do the research and drafting but a person approves anything that writes to a system of record.

**Live:** https://governed-knowledge-desk.demo.tanglement.ai (the company, documents and numbers are all made up)

## Why this fits an applied AI / knowledge engineering role

- **A governed knowledge layer:** eight documents from six systems (Confluence, Google Drive, Highspot, Zendesk Guide, a release feed, security runbooks), each source with a named owner and a review date; overdue sources are flagged.
- **Structured for retrieval:** documents are split into passages with taxonomy tags and indexed; conflicting figures across sources (retention 5 vs 3 years, refund window 30 vs 45 days) are detected.
- **Agents that start from an event and route to a person:** ticket triage, accounts-payable intake and renewal research each draft with citations and queue the result for approval.
- **Connectors with least privilege:** an approved-connector registry with read and write scopes per role; writes need a named approver; every call lands in a hash-chained audit log.
- **Business data made ready for AI:** the agent reads only curated `v_*` views with shared metric definitions, over a database connection that cannot write; the raw table with personal data is out of reach.
- **Keeping it current:** a document change is detected, the affected drafts are flagged as outdated, and a conflict that has been fixed becomes answerable again.
- **Evaluation before and after go-live:** a golden-question gate measures accuracy and restricted-text leaks, and fails when a guard is switched off.

## Try it (about 3 minutes)

1. **Read the knowledge layer.** Sources have an owner and a review date; the Support playbook and Renewal playbook are overdue. Two conflicts are listed.
2. **Run ticket 1** (a customer asks about bulk export). The agent finds the release note, drafts with a citation and waits. Press *Write without approval*: refused. Press *Approve*: the Zendesk reply appears under side effects.
3. **Run ticket 3** (how long are certificates kept). Two permitted documents disagree, so no answer is drafted; a task for the owners is proposed instead.
4. **Run ticket 4** (break-glass access). The only matching document is restricted for customers, so it is never searched.
5. **Run tickets 5 and 6** for the AP-intake and renewal workflows (the renewal one reads the curated view).
6. **Ask the warehouse** for certificates issued in November, then run `DROP TABLE` and a read of the raw table: both refused.
7. **Publish a change** (release note expiry becomes 30 days): the ticket 1 draft is marked outdated; redraft it. Then publish the help-centre fix and redraft ticket 3.
8. **Run the eval gate**, then untick the permission filter and run again: the gate fails with leaks.
9. **Show the audit log**, then edit one entry on a copy: the chain shows where.

## Technical details

- Python 3.11, FastAPI, SQLite (stdlib). One in-memory SQLite database holds the raw table and the curated view; the agent connection sets `PRAGMA query_only`, and SQL is accepted only as a single `SELECT` over `v_*` names.
- Retrieval is sentence-level inverse-document-frequency scoring with a small synonym map; the demo does not need a vector store at this size, and the passage and tag structure is what a vector index would be built on.
- Conflict detection: regex fact extractors per fact key; answers withhold when permitted passages disagree.
- The optional "Draft with model" button calls the shared LLM gateway (`LLM_GATEWAY_URL`); the reply is kept only if it contains exactly the numbers of the rule-based draft, and the UI says which model answered. Without a gateway the rule-based draft stays.
- State is in memory and shared by visitors; *Reset demo* restarts it. "Today" is fixed at 2026-12-14 so review dates are stable.
- Tests: `./run.sh setup && ./run.sh test`; lint `./run.sh lint`.
