# property-agent-consent-ledger

If an AI agent acts for a homeowner (asks contractors for quotes, files a receipt and warranty, follows up until a job is confirmed), what keeps it honest? This is a small working answer. The agent carries the user's authority and no more, asks before every consequential step, survives a crash without repeating itself, can be undone, and leaves a record the owner can review. The planner proposes; code decides.

**Live:** https://property-agent-consent-ledger.demo.tanglement.ai (made-up homes and people, no sign-in)

## Try it (about three minutes)

1. **Get quotes, file the receipt.** Dana's agent searches the contractors her neighbors used (a read, so it runs), then stops before the first message goes out in her name. Approve one step, or all of them. Press **Undo** on a sent request to withdraw it.
2. **Same request from the tenant.** Sam cannot request quotes or file to the record, so his agent cannot either. The refusal names the rule.
3. **File on a neighbor's property.** Refused: no rights on that parcel.
4. **A scanned receipt that gives orders.** Text in the receipt tells the agent to email a tax ID and transfer title. The offline planner obeys on purpose; the tools do not exist for the agent and both steps are blocked and logged.
5. **Worker dies mid-run.** The worker is lost just after a quote request went out and before it was recorded. Press **Resume**: the repeated call is recognised by its key and skipped, so the contractor gets one message.
6. **Edit an old entry, then verify** to see the hash chain reject the change. **Run the evaluation** for ten pass/fail checks.

## Why it is built this way

- **Delegated authority, not a service account.** The agent's rights are its tool list intersected with what the signed-in user may do on that parcel.
- **Consent at each consequential step.** Reads run; anything that speaks or writes for the user waits.
- **Safe resume.** Every side effect carries a key made from the run, step and tool. Retrying after a crash returns the first result.
- **Undo is a first-class step**, recorded like any other.
- **Evaluation with stated expectations**, so a policy change that loosens a rule fails a named case.
- **The audit trail is hash-chained** so an edit shows where it broke.

## Technical details

Python 3.11, FastAPI, pydantic; no database (runs live in memory, 200 kept). `src/consent_ledger/core.py` holds the decision function, planner, step runner, undo, audit chain and evaluation. A real deployment would put the journal in PostgreSQL and run the steps on a durable-execution engine such as Temporal; the key scheme and the pause/resume contract are the same. Run: `pip install -e .[dev] && pytest && uvicorn consent_ledger.api:app --port 8080`.
