# Contract variance agent

Health systems lose money in the gap between what a contract says and what is actually paid or billed: a payer
reimburses at last year's rate, a supplier ignores a volume discount, a distributor bills a shortage price outside
a shortage. This demo finds those lines, proves each one from the contract text, and measures how much every
design change in the agent is worth.

Live: https://contract-variance-agent.demo.tanglement.ai

## Try it (about three minutes)

1. The work queue is already filled: validated losses first, then lines a simple check would get wrong.
2. Press **Investigate** on the top row. The agent steps through the contract, shows the clause behind the number,
   uses the model where the wording defeats the rules, drafts a short memo, and waits for you to approve or dismiss.
3. Investigate a row marked **clear**. A base-rate check calls it money lost; an exception or tier says it is not.
4. Press **Run the model arm**. The model reads the clauses the pattern extractors cannot, and the score is
   recomputed against the terms that generated the data.
5. Read the experiment table, then paste your own clause into the extractor bench.

## Why it is built this way

- **Code owns the dollars.** The model never states an amount that code has not computed. A memo with any other
  figure is thrown away and a template is shown instead, labelled.
- **Model readings must be grounded.** A rate, date or quantity that is not written in the clause is rejected.
- **A rejected reading is retried once** with the reason, and the trace shows both tries.
- **Abstaining beats guessing.** A false dispute costs more than a late one, so an unread clause stops the claim.
- **Every change is an experiment.** Three arms run on the same 40 synthetic health systems, scored in dollars with
  a paired 95% interval and a per-area precision and recall table.
- **Honest labels.** The page says which model answered, and when none did.

All organizations, contracts and transactions are invented. The data generator and the extractors have the same
author, so the numbers show what each design step contributes. They are not an accuracy claim for real contracts.

## Technical details

Python 3.11, FastAPI, one static page, no database. Language model calls go to the shared
[llm-gateway](../llm-gateway) (`LLM_GATEWAY_URL`); the hosted instance uses a small CPU model.

| File | Job |
|---|---|
| `data.py` | seeded generator: terms, rendered clauses (some deliberately awkward), payment lines, planted losses |
| `extract.py` | declarative extractors (pattern, instruction, fields) and the grounding check |
| `agent.py` | assessment arms, investigation with model reading and retry, memo check |
| `evals.py` | experiment bench, bootstrap interval, regression gate |
| `api.py` | HTTP API and simulated approval with an audit trail |

```bash
pip install -e '.[dev]'
pytest -q
python -m variance.evals            # offline experiment and gate
uvicorn variance.api:app --port 8080
```

Limits: one rate per item with one amendment, one exception and one tier; no multiple-procedure, stop-loss or
bundling logic; approvals are simulated and held in memory.
