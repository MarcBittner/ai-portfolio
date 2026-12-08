# sponsor-saas-soc2-readiness-desk

A sponsorship-analytics product is being spun out as its own SaaS company, and its first enterprise prospect has sent a security questionnaire. This is the review a fractional technical lead runs in the first two weeks: probe the system, map what the probes find to SOC 2 criteria, rank the risks into a 30/60/90 plan, and answer the questionnaire only from the evidence.

**Live:** https://sponsor-saas-soc2-readiness-desk.demo.tanglement.ai (a synthetic multi-tenant system; no real data).

## Try this (about 3 minutes)

1. Press **Run readiness review** with all nine weaknesses ticked. Probes run against the synthetic system: cross-customer report queries, a replay of ten sensitive actions against the audit log, a test restore, eight malformed partner rows, and a forecast backtest. Readiness shows how many of the 13 criteria have no finding against them.
2. Read the **Risk register**. Each finding says what the probe actually saw (for example "2 of 6 report endpoints return another customer's rows"), the criteria it touches, impact x likelihood, and when to fix it. The order and the weeks come from code.
3. Press **Apply the weeks 1-2 fixes and rerun**. The top-risk weaknesses are removed from the system, the probes run again, and the passing count rises.
4. In **Answer the prospect's questionnaire** press Q2 ("how do you make sure one customer can never see another customer's data?"); after step 3 the tenant leak is fixed, so tick "tenant leak" again and re-run to see the No. Code decides Yes, Partial or No from the probe results; the model words the answer and the page says which model did. Type your own question too: one that matches no control is not answered, it is escalated.
5. Untick everything and run: every probe comes back clean and every question is a Yes. Tick only "leaky backtest" to see a forecast that reports one accuracy and delivers a very different one.
6. Read the **eval table** at the bottom: each weakness injected alone for three seeds, found every time, nothing else flagged.

## Why it is built this way

- **Probes, not opinions.** A cross-tenant leak is found by asking every endpoint for another customer's campaign. An audit gap is found by replaying actions and looking for the log line. A backup problem is found by restoring. The evidence in each finding is what happened.
- **Code decides, the model words.** Verdicts, risk scores and phases are plain tested functions. The model only phrases a two-sentence answer, and its output is rejected if it cites a control or finding that does not exist, states a number the evidence does not contain, claims a certification, or contradicts the verdict.
- **Honest about gaps.** An enterprise security reviewer punishes a bluff far more than a gap with a dated plan. A "No" comes with the plan phase.
- **Predictive features get the same scrutiny.** The forecast probe compares the published random-split accuracy with a time-ordered holdout, the usual way a demo number collapses in diligence.
- **Honest labels.** If the offline template answered, the page says so.

## Run locally

```bash
cd projects/sponsor-saas-soc2-readiness-desk
./run.sh setup
./run.sh serve          # http://127.0.0.1:8063
./run.sh test
./run.sh eval gate      # exit 1 if a weakness is missed, a clean system is flagged, or the validator lets a bad answer through
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step, no database. A review is a pure function of `(weaknesses, seed)` cached in memory. Container serves `$PORT`, `GET /health`; read-only filesystem is fine.
- `probes.py` builds a synthetic system (3 tenants, 9 campaigns, 30 days of exposure rows per campaign) and nine probes: `probe_tenant` queries six endpoints as each tenant for every other tenant's campaigns (two endpoints lack the tenant filter when the weakness is on); `probe_audit` replays ten sensitive actions and checks for an entry with actor, action, tenant and time; `probe_backup` snapshots, restores and compares per-table checksums, and flags a table missing from the snapshot or a restore never tested; `probe_feed` sends eight malformed partner rows through a strict or a lax ingest; `probe_access`, `probe_tokens`, `probe_runbook` and `probe_changes` evaluate account, credential-store, incident-readiness and change-control facts; `probe_forecast` fits a least-squares model (own normal-equation solver, `math.fsum` totals) on a 52-week series and scores it on a random split and on the last 12 weeks, flagging a gap above 0.15.
- `risk.py`: weakness -> criteria map (SOC 2 Trust Services Criteria ids CC6.1, CC6.2, CC6.3, CC6.7, C1.1, CC7.2, CC7.3, CC7.4, CC8.1, A1.2, A1.3, PI1.2, plus ML.1 for model governance, which is not a SOC 2 criterion), impact from a fixed rubric (1-5), likelihood from the share of the probe affected (1-5), risk = impact x likelihood, phases at 15 and 9.
- `questionnaire.py`: eight questions each tied to controls; free text is matched to controls by keyword and abstains when nothing matches. Verdict: Yes if no mapped criterion has a gap, No if all do, Partial otherwise. The prompt is at most 60 output tokens through the shared gateway (`LLM_GATEWAY_URL`); `problems()` rejects unknown control or finding ids, numbers not in the evidence, claims of certification or audits, a gap-free "Yes" that names a gap, and an overclaiming answer to a Partial or No.
- `evalrun.py`: each weakness alone x seeds 7, 11, 23 (found, nothing else flagged), the clean system (0 findings, all questions Yes), all nine together, which questions change verdict against a hand-written table, and seven bad plus two good canned model answers through the validator. `eval/stored-report.json` is compared with a fresh run in the tests.
- Limits: the weaknesses and the probes were written together, so the eval guards the review rather than measuring it on a real codebase. The system, tenants and numbers are invented; the SOC 2 criteria ids are the real Trust Services Criteria numbering, but the demo is not an audit and issues no attestation.
