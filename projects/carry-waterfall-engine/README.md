# carry-waterfall-engine

How much carried interest does each person on a fund's team get, and why? This app answers that for a small fictional fund. An AI reads the plan memo into terms, each backed by a sentence quoted from the memo. A second person approves them. Tested code, not the AI, computes the money to the cent, and every step goes on an audit log that cannot be edited.

**Live:** https://carry-waterfall-engine.demo.tanglement.ai · Fictional fund, deals and team.

![Deal-by-deal waterfall with the clawback owed](docs/screenshot.png)

## Try this (about 3 minutes)

1. **Read the plan memo.** Press "Read terms with AI" on the sample. Four terms appear, each with its quote and who found it (rules, model or both).
2. **Approve.** "Approve as analyst" is refused: the proposer cannot approve. "Approve as controller" works.
3. **Run the waterfall.** Each distribution is split into capital back, preferred return, catch-up and the carry split. Team amounts show what is vested, and each journal entry balances to zero.
4. **Ask why.** Pick a team member and press "Explain with AI". If the model writes a figure the engine did not compute, its answer is thrown away and the page says so.
5. **Change the structure.** Load the side letter (deal by deal), read, approve, run again. An early winning deal pays carry that later losses do not justify, and the page shows the clawback owed.
6. **Feed it a bad memo.** The draft states two different carry rates and contains an instruction aimed at the AI. Approval is blocked.
7. **Audit log.** Show the log, then tamper with a copy: the hash chain breaks at the edited entry.
8. **Eval.** Reading scores per term and money checks on random funds.

## Why it is built this way

- **Code computes, the model reads and words.** No number on the page comes from a model.
- **A term needs a quote.** A model answer is kept only if its quote is in the memo and states that value. When rules and model disagree, nothing can be approved until the memo is fixed.
- **Whole cents everywhere.** The tier lines of a distribution add back to it exactly, rounding goes to the investors, and team shares are split so they sum to the carry paid.
- **Two people and a record.** Proposing and approving are different roles, and refusals are logged too.
- **Honest about the model.** The page names which model answered, or says offline rules when none did.

## Run locally

```bash
cd projects/carry-waterfall-engine
./run.sh setup
./run.sh serve     # http://127.0.0.1:8190
./run.sh test
./run.sh eval
```

Set `LLM_GATEWAY_URL` to use a model; without it everything runs on the offline rules.

## Technical details

- Python 3.11, FastAPI, pydantic, SQLite in memory, one static page, no build step. Each browser tab gets its own workspace (60 kept).
- `waterfall.py`: integer cents. Four tiers: return of capital, preferred return (compounded annually on actual days over 365, with a 34-digit decimal), GP catch-up, residual split. GP shares round down. Whole-fund keeps one account; deal-by-deal keeps one per deal. Clawback is deal-by-deal carry minus whole-fund carry on the same flows. Vesting is monthly over 48 months with a 12-month cliff, measured at the distribution date. Carry is allocated by points with a largest-remainder split.
- `terms.py`: percentages are tied to the nearest cue word; two different values for a term block approval, as do missing or out-of-range terms and sentences that try to instruct the reader (those are also removed before model answers are checked). Model lines are `field | value | quote`.
- `explain.py`: the model receives computed facts; every number in its reply must appear in them.
- `ledger.py`: hash-chained entries; triggers reject UPDATE and DELETE.
- Tests: hypothesis property tests for conservation, balanced journals and exact splits; API walk with refusals.
- `evaluate.py`: 200 generated memos (rules path only, so it guards against regressions and does not score a model) and three money invariants on 500 random funds.
- Limits: one fund shape; no management-fee offsets, tax distributions, GP commitment, vesting acceleration or escrow release; user roles are buttons, not sign-in; no persistence.
- Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB.
