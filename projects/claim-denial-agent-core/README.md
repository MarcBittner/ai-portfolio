# claim-denial-agent-core

An agent platform for denied insurance claims, built the way a small team would build it: customer-specific one-off workflows are turned into one core with small per-customer settings, every step is a typed tool, and a human approves anything over a limit. The code decides what happens and what the numbers are. The model words the appeal letter, and a guard checks the wording against the claim.

**Live:** https://claim-denial-agent-core.demo.tanglement.ai. Every claim, payer, patient and figure is made up.

## Try this (about three minutes)

1. Press **CLM-1001** then **Run agent**. A medical-necessity denial: the agent checks coverage and the appeal window, drafts the appeal, sees it is under the clinic's $500 approval limit, and submits (simulated). Read the trace, then the appeal text and which model worded it.
2. Press **CLM-1007**, tick **scripted wrong model reply** and run. The model's sentence threatens a lawsuit and invents a procedure code and an amount. The guard blocks it, shows why, and the code's own wording is used. This claim also waits for approval (the digital-health customer approves everything): approve it in **Approvals**.
3. Press **CLM-1003**. It is over the billing company's limit, so the run waits. Open **Approvals**, type a note, approve: it submits once. Run and approve it again and the duplicate is prevented.
4. Try **CLM-1002** (appeal window passed), **CLM-1004** (no coverage on the date of service), **CLM-1006** (duplicate of a paid claim). The agent stops and says why. **CLM-1008** has a code the table does not know; the model may only pick a label from a fixed list.
5. Select **CLM-1001** and change *customer settings* to the digital-health customer: same core steps, a longer appeal window, and approval always required.
6. Open **One-offs → core** to see three customers' hand-built workflows reduced to one core, and **Eval** for the labelled results.

## Why it is built this way

- **Generalize only what repeats.** A tool becomes core when two customers use it. A step only one customer uses stays a customer extension, so the core does not fill up with one account's quirks. Parameters that equal the tool's default are not stored.
- **Safe to generalize.** The page runs every claim through both the original one-off workflow and the generalized one and shows they agree (24 of 24).
- **Tools are typed.** A workflow can only name registered tools and declared parameters in range; unknown tools, bad channels, out-of-range limits and "submit before approval" are rejected before anything runs.
- **Code decides, the model words.** Category, eligibility, deadlines, approval limits and amounts are plain functions. The facts of the appeal letter are written by code from the claim; the model writes one closing sentence, and any code or amount not on the claim, threat, guarantee, accusation or cut-off sentence sends the code's own sentence instead.
- **Submissions are idempotent and audited.** The same claim cannot be sent twice; every run and approval is in a hash-chained log.
- **Honest labels.** The page says which model tier answered, or that the code's text was used.

## Run it

```bash
pip install -e ".[dev]"
uvicorn denialcore.api:app --port 8080
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn denialcore.api:app --port 8080
pytest -q
python -m denialcore.evaluate --gate
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, in-memory state. One container, 256 MB, no GPU, no database.
- **Tools** (`tools.py`): eight tools with declared parameters (type, default, range or choices) and the denial categories they apply to; a tool that does not apply is skipped, not failed. `validate_workflow` checks names, parameters and ordering.
- **Runner** (`runner.py`): classify, then run steps in order, one trace row each; `stop` ends the run, `pause` (approval) can be resumed with the same context.
- **Classification** (`classify.py`): CARC code table, then remark keywords, then the model for a label from the fixed list (8 tokens); anything else is `other` and goes to a person. Duplicates, bundled lines and unknown categories are never appealed.
- **Generalization** (`generalize.py`): tool usage across customers, core order from the longest workflow, per-customer settings as differences from tool defaults, extensions anchored after the step they followed, `roundtrip` comparing traces and outcomes.
- **Appeal** (`tools.draft_appeal`, `guard.py`): the facts paragraph is built from the claim; the model writes one closing sentence (40 tokens, served by the small CPU lane) and the guard accepts it only if every code and dollar amount in it is on the claim, it is no threat, guarantee or accusation, it asks the payer to reconsider or process the claim, it speaks as "we" (not "I" or "my"), and the sentence is complete.
- **Evaluation** (`evaluate.py`): 20 labelled denials, 9 bad and 2 good drafts, 6 bad configs, the round trip. The sets sit next to the rules and guard against regressions; they do not measure accuracy on real remarks.
- **Model access** (`llm.py`): the shared gateway at `LLM_GATEWAY_URL`; with no gateway or on any error the code text is used and the page says so.
- **Deploy:** `Dockerfile` listens on `$PORT`, `GET /health`, read-only root, nothing written to disk.

Part of the [ai-portfolio](https://github.com/MarcBittner/ai-portfolio).
