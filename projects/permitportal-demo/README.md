# permitportal-demo

An agent that watches local-government records for permit signals, scores each site for your project type, and tells you what changed since the last crawl. Every number links to the sentence it came from.

Independent portfolio demo built for PermitPortal; not affiliated with PermitPortal and not their product.

All data is synthetic: six invented jurisdictions, 22 invented documents (minutes, agendas, notices) and two attachments, no real place, body, person or record portal.

## Try it (about two minutes)

1. **Read the baseline.** The page opens on the baseline crawl, scored for a data center campus. Each alert says what the agent found, how the site score and the estimated months to approval moved, and carries its evidence.
2. **Run nightly crawl 1, then 2.** New documents arrive. Pinecrest Township's motion to extend its moratorium is tabled, then passed: +5.6 months. Marlow County gets a 1,140-signature petition.
3. **Open the evidence.** Each signal shows the exact sentence, the document and a confidence. *Open source* highlights the span in the full text.
4. **Read the Sites tab.** Click a row for the arithmetic: start at 55, then each point with its source. Open a hearing-prep brief for questions to prepare and a timeline.
5. **Switch to solar.** The township that blocks data centers becomes the best solar site and Marlow County, which denied a solar permit, the worst.
6. **Read the Agent log.** Crawl 2 includes an attachment with instructions aimed at AI agents. The agent flags it, derives no action from it, and its attempt-to-fetch URL is denied by the allowlist. Press *Tamper*, then *Verify chain*: the hash chain names the entry that was edited.
7. **Check the Eval gate.** 29 hand-labelled signals: precision 100%, recall 96.6%. One miss is left in on purpose.

## Why this fits PermitPortal

The posting describes AI agents that continuously monitor regulatory environments, extract signal from government records and surface evidence for site decisions. This demo builds that loop end to end:

- **Monitoring agent.** A nightly crawl over an allowlist of record portals, with a diff against the last crawl and a ranked alert feed.
- **Extraction from government records.** Typed signals (moratoria, votes, hearings, incentives, water, power, noise, setbacks, opposition), each with a character span in its source.
- **Evidence over gut feel.** Score points and delay months are sums of signals, each cited. A hearing-prep brief turns the record into questions.
- **Full stack in one repo.** API, UI, evals, tests and a container, deployable as one image.

Not claimed: any PermitPortal data, model or customer, a real crawler, real jurisdictions, or a calibrated forecast.

## Technical details

**Stack.** Python 3.11, standard library only (no web framework, no database); a single-file vanilla JS UI. One container, non-root, listens on `$PORT`, `GET /health`. The server is stateless: a crawl is a pure function of the stage.

**Layout.** `corpus.py` the synthetic records and crawl dates. `extract.py` rule extractor: sentence split, regex rules with negation and hedge checks, typed signals with spans. `agent.py` the crawl: policy-checked fetch, injection scan, extraction, grounding check, audit entries. `audit.py` the hash chain. `score.py` per-project scoring and month estimates. `engine.py` joins crawls, scores, alerts, briefs. `evals.py` gold labels, precision/recall, release gate. `api.py` the HTTP server.

**Grounding.** A signal is stored only if the text at its recorded span equals its quote. Summaries are templated from fields, never generated, so nothing on screen can say more than the record does.

**Policy.** The agent has three tools (fetch, scan, extract). Fetch allows https, GET, the six portal hosts and a 20 KB cap; anything else is denied and logged. Document text never becomes a tool call. Links found inside document text go through the same check.

**Audit.** Each entry hashes its fields plus the previous hash (SHA-256 over canonical JSON). `POST /api/audit/verify` recomputes the chain and names the first broken entry. It shows tampering, it does not prevent it; the head hash would need anchoring outside the writer.

**Scoring.** Base 55 per project type; weights are hand-set and listed on the Sites tab. The latest project vote counts once; a rejected motion is not a denial; a moratorium counts only for the use it names. Months to approval start from a typical figure per project type and add the remaining moratorium, water studies, opposition and half the interconnection queue.

**Evals.** `tests/` includes the eval gate: precision at least 0.95 and recall at least 0.90 on the labelled set, so an extractor change that regresses fails CI. Traps are built in: a hearing with no project, a tabled extension, a lifted moratorium, a rejected setback proposal, an injected instruction.

**API.** `GET /health`, `/api/meta`, `/api/run?stage=0..2&project=`, `/api/doc?id=`, `/api/brief?jur=&project=&stage=`, `/api/eval`; `POST /api/audit/verify`.

**Run it.**

```bash
cd projects/permitportal-demo
PYTHONPATH=src python -m permit_watch      # serves on $PORT, default 8080
pip install -e ".[dev]" && pytest
```

**Trade-offs and limits.** Rules, not a model: every signal is testable and the gate is meaningful; a model tier would sit behind the same grounding check and gate. The extractor is tuned to the phrasing of the synthetic records, so this shows the method, not accuracy on real minutes. Real jurisdictions need per-source scrapers, PDF and OCR handling, entity resolution and a database of snapshots and diffs; none of that is faked here.
