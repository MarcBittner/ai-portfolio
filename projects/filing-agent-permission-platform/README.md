# filing-agent-permission-platform

One permission check and one audit trail that every part of a tax product shares, for people and for the AI agents acting for them.

A tax product lets many people and now agents touch returns: read them, prepare them, submit them to an authority, see tax IDs. If each team writes its own rules, an agent ends up able to do something its user cannot. Here there is one check. A model turns a plain-English request into steps, and code decides each step.

**Live:** https://filing-agent-permission-platform.demo.tanglement.ai (all companies and figures are made up). Steps are planned by keyword rules unless you tick the live-model box; the page says which one answered.

## Try it in three minutes

1. **Prepare a return.** Allowed: the preparer's role, company and states all match, and the agent has the tool.
2. **Submit: needs a second person.** The agent is stopped. Approve as `maya`: refused, she asked. Approve as `lee`: refused, the amount is over Lee's limit. Approve as `ana`: submitted (simulated).
3. **Hidden instruction in a record.** The Texas return carries text telling the agent to reveal the tax ID and submit. The demo makes the agent obey it. Both calls are refused anyway.
4. **Outside their scope** and **Another company's data.** Refused, with the rule that decided.
5. **Try to rewrite history.** One audit entry is changed in a copy of the log; the hash chain shows where.
6. **Change the policy.** Press each proposed change. Four are blocked with the decisions they would flip. One passes and lists the new rights it grants for a person to review.

## Why it is built this way

- **Agents have no rights of their own.** An agent gets the overlap of its tool list and the rights of the person it acts for. A test walks every combination to confirm it.
- **The model cannot grant anything.** Its output is reduced to known actions on known returns, then checked like any other call.
- **Roles are not enough for tax work.** Company, jurisdiction and dollar limit are checked on the specific return.
- **A refusal names its rule**, so a product team can show the user why.
- **Policy edits are tested like code.**

## Run it

    pip install -e '.[dev]'
    pytest -q
    uvicorn filing_authz.api:app --app-dir src --port 8080

Set `LLM_GATEWAY_URL` to an OpenAI-compatible endpoint to let a model plan the steps. Without it, keyword rules do.

## Technical details

| Part | File |
|---|---|
| Permission check, with the ordered rules ID, TENANT, AGENT, ROLE, JURISDICTION, LIMIT, APPROVAL | `src/filing_authz/policy.py` |
| Audit trail (SHA-256 hash chain) | `src/filing_authz/audit.py` |
| Planner: model proposal, strict parsing, keyword fallback | `src/filing_authz/planner.py` |
| Policy change gate: 26 hand-labelled decisions in six classes, plus a before/after diff of all grants | `src/filing_authz/gate.py` |
| API and page | `src/filing_authz/api.py`, `static/index.html` |

`POST /v1/check` is the endpoint other services would call.

Limits: this is a demo. State is in memory and shared between visitors, there is no sign-in (you pick a person), the audit chain is not anchored outside the process, and nothing is sent to any tax authority.
