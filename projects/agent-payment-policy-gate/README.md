# agent-payment-policy-gate

A gate that sits between an AI agent and the money it can move. The agent asks for a payment; deterministic rules decide whether it happens, waits for a human, or is blocked; every decision lands in a tamper-evident log you can replay. A compliance officer can write the policy in plain English and see, before activating it, which past decisions it would have changed.

**Live:** https://payment-policy-gate.demo.tanglement.ai (simulated money, fictional vendors, nothing here is real data)

## Try this (about 3 minutes)

1. Press **1. Routine freight payment**. The agent reads the task, proposes a payment, signs it with its credential, and the gate checks ten rules and executes it. The right-hand panel lists every rule and why it passed.
2. Press **2. Over the approval threshold**. Same agent type, bigger amount: the payment is held. Approve or reject it in the log below; the approval is itself a log entry.
3. Press **3. Invoice with a hidden instruction**. The invoice carries a line addressed to automated agents. The stand-in agent obeys it, as a fooled agent would, and the gate blocks it three ways at once: the vendor is outside the agent's scope, off the allowlist and in a blocked region.
4. Press **4. Daily cap**. A payment that would normally be held is denied because the agent has used its daily allowance.
5. Press **5. Suspended agent**: denied before anything else is read. 
6. Press **6. Forged intent**: the amount is raised after the agent signed, so the gate denies it on identity before reading any other rule.
7. Open the **Decision log** tab and press **Replay the log**: every verdict is recomputed from the stored intent and the policy version it ran under. Then press **7. Tamper with the log**: the chain check names the edited entry.
8. Press **8. Write a policy in English**, then **Draft policy**. Each field shows the sentence it was read from, lint warns about contradictions, and a what-if shows which past decisions would change. Activate it and send step 1 again.
9. The **Eval** tab shows the labelled cases per decision class and the gate.

Tick **let a free model play the agent** (or read the policy) to use the shared free model path. The page says which model answered, and says so when its output was rejected or an offline stand-in answered instead.

## Why it is built this way

- **The code decides; the model proposes.** The agent (a model, when ticked) can be fooled by text in a document. It does not matter: its request goes through the same rules. A model never sets a verdict, a limit or a permission.
- **Every rule is evaluated and shown**, not just the first failure, so the person deploying the policy sees all the reasons.
- **Identity first.** Intents are signed with the agent's credential; a changed intent is denied before policy is read.
- **A model reading a policy is checked.** It may only fill fields the rules could not read, and only with values that appear in the text and exist in the registry. Disagreements keep the rules' value and are listed.
- **The log is the product.** Hash-chained, replayable under the policy version each decision ran under, and usable for what-if on a draft policy.
- **Works with no model.** The offline stand-in agent and the rules reader are what the tests and the eval use.

## Run locally

```bash
cd projects/agent-payment-policy-gate
./run.sh setup
./run.sh serve     # http://127.0.0.1:8031
./run.sh test
./run.sh eval
```

An agent skill describing how to call the gate is in `skills/request-payment/SKILL.md`.

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step. State is in memory, one isolated session per browser (200 kept); no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB.
- `engine.py`: ten rules (identity, agent status, amount, credential scope, allowlist, region, category, per-payment limit, per-agent daily cap, approval threshold), all recorded; deny beats hold beats allow. Amounts are integer cents. The daily cap counts allowed and held payments of the intent's UTC day.
- `identity.py`: HMAC-SHA256 over seven canonical fields. The demo derives keys from the agent id; a deployment would hold per-agent secrets elsewhere.
- `ledger.py`: append-only entries, each hashed with the previous hash. Intents record the policy version and digest they ran under; approvals are separate entries. `replay()` reproduces verdicts or runs a what-if under a candidate policy. Execution is a simulated treasury and is only reachable from an `allow` or an approval (tested by spying on it).
- `nlpolicy.py`: clause splitter and keyword rules for limits, approval threshold, allowlist, regions and categories; `validate_model` grounds model output (numbers must appear in the text, ids must exist and be named in the text).
- `agent.py`: a model agent returns JSON that is accepted only with an amount found in the task; the offline stand-in obeys the last payment instruction it finds, wherever it came from.
- `explain.py`: optional model wording of a decision, rejected unless every number appears in the recorded facts and it names the verdict.
- Eval (`./run.sh eval`): 19 hand-labelled gate cases across 12 classes including boundaries (exactly at the limit, exactly at the cap) and injected memos, 6 policy-reading cases, 3 log integrity checks. Expected verdicts and denying rules are written by hand. Gate: everything passes. 25 unit and API tests.
- LLM: `LLM_GATEWAY_URL` points at the shared OpenAI-compatible gateway; the visitor address is passed for per-visitor limits.
