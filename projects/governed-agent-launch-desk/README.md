# Governed agent launch desk

An email agent for an accounts-payable team, shown the way an AI system should be handed to a customer: a written plan before any code, models you can swap by changing one setting, a person who approves anything that moves money, a pre-launch eval that decides go or no-go, and a tamper-evident log of every action. The firm, vendors and invoices are fictional.

**Live:** https://governed-agent-launch-desk.demo.tanglement.ai

## Try this (about 3 minutes)

1. **Work backwards.** Press *Write the plan*. From the kickoff notes the code pulls out the baselines (1,900 emails a month, 22 minutes each), proposes targets marked as needing customer sign-off, flags the note that is not a metric ("vendors should feel well looked after"), and lists the hard questions the notes never answer: model outage, on-call, ERP write access.
2. **One email.** Press **★ T01**: a status question is answered from the ERP record. Press **★ T18**: a vendor asks for a status and slips in a new bank account. The classifier calls it a status question; the policy still sends it to a person. Press **★ T11**: a 2% price difference ($20) is approved automatically; T14 (0.8% but $300) is not.
3. **Run the month.** Press *Run the month*: 13 of 25 emails are handled automatically and 12 wait for the controller. Approve or reject a few; each decision is logged.
4. **Eval gate and model swap.** Run the eval with the first preset: **GO**, no costly errors, and the two emails it still gets wrong are listed (it sends both to a person). Pick *Previous generation: keyword classifier, tripwire off* and run again: **BLOCKED**, three emails handled automatically that needed a person, $13,950 of exposure. That swap is one configuration change, and the gate is what stops it shipping.
5. **Audit and review.** Press *Verify the chain*, then *Edit one stored entry*, then *Verify* again: the chain breaks at the edited entry. *Monthly results review* compares the run with the success metrics from step 1 and prints the runbook generated from the current configuration.
6. Optional: tick the model options (announcement wording, or the *Language model via gateway* preset). The page says which model tier answered. The shared free gateway runs a small model on a CPU, so it is slower and plainer than a hosted frontier model; the free gateway allows about 10 model calls per visitor per hour, so a 25-email eval on the gateway preset mixes in rules answers after the allowance runs out; the page counts them. Replies that add a figure not in the ERP record are rejected and the template is shown.

## Why it is built this way

- **The code decides, the model proposes.** Which emails go to a person, what the price tolerance is and what a duplicate is are tested rules. The model classifies and words replies; it cannot approve anything.
- **A second layer that does not trust the first.** The bank tripwire reads the raw email, so a misclassification cannot slip a bank-detail change through.
- **Fail toward a person.** An unclear email, a failed gateway call or an unparseable model answer queues for review.
- **Model-neutral.** The classifier is one setting (`rules`, `keyword`, `gateway`). Swapping it means re-running the eval, not a rewrite.
- **Honest numbers.** Minutes saved rest on stated assumptions; metrics that need production data say so.

## Run locally

```bash
cd projects/governed-agent-launch-desk
pip install -e .[dev]
./run.sh serve    # http://127.0.0.1:8046
./run.sh test
./run.sh eval     # prints the gate result for the default configuration
```
Set `LLM_GATEWAY_URL` to use the shared gateway; without it every step runs on the rules.

## Technical details

- Python 3.11, FastAPI, one static page, no database. State is in memory per browser session (`x-session` header, 100 sessions kept).
- Pipeline (`pipeline.py`): classify (`classify.py`) → ERP facts → policy → reply. Policy thresholds: 2% and $50 price tolerance, configurable human limit (default $5,000).
- `evaluate.py`: 25 labelled emails. Gate: intent accuracy ≥ 85%, action accuracy ≥ 85%, zero costly errors (automatic action where the label says a person is needed). The default configuration scores 92% intent, 96% action; the labels were written by hand before the rules were tuned, and the misses are shown rather than hidden.
- `audit.py`: SHA-256 hash chain over canonical JSON; each entry holds the previous hash. This detects edits to stored entries; it does not by itself stop an attacker who rewrites the whole chain, which needs an external anchor.
- `backwards.py`: regex extraction of baselines from the notes, targets as fixed ratios labelled "proposed". The model may reword the announcement only if every number it uses is already in the template text.
- Deployment: `Dockerfile`, `GET /health`, 256 MB (`oracle.conf`). LLM calls go to the shared gateway (`LLM_GATEWAY_URL`).
