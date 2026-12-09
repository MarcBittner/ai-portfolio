# Technology diligence scorecard

A one-page answer to "how sound is this firm's technology, and what do we do in the first 100 days?" for a hedge fund, a private equity portfolio company or a family office.

It reads the firm's own evidence (inventory, interview notes, vendor letters), rates six areas, and produces a costed plan that a named person has to approve. Every finding quotes the line it came from.

All firms and documents in it are fictional.

## Try it

1. A hedge fund is preloaded. Press **Read the rest with AI**. The model reads only the lines the pattern rules could not, and you accept or dismiss each proposal. Accepting one moves the score and the plan.
2. Press **Draft committee note**. A note with a figure that is not in the data, or one that reassures despite open gaps, is rejected.
3. Switch to the portfolio company. A vendor letter contains an instruction aimed at AI reviewers; it is quarantined, and the plan cannot be approved until someone acknowledges it.
4. Switch to the family office. It looks healthy, but no continuity documents were supplied, so that area reads **not assessed**.
5. Open **100-day plan**, enter a name and approve. Refusals and approvals both land in the audit log.
6. Open **Check the checks** to compare the rules and the model on lines the rules were not written for.

## Why it is built this way

- **The model proposes, a person accepts, code scores.** A score that goes to an investment committee has to be reproducible and traceable to a document.
- **A reading has to be about its line.** Code drops a model reading when the line uses none of that control's vocabulary, and lists what it dropped. This is a word check: it cannot catch a wrong gap/met call on a line that is on topic, which is why a person still accepts.
- **Silence is not a pass.** A control with no evidence is reported as unknown and put in the first 30 days of the plan.
- **Evidence is untrusted input.** Third-party documents can carry instructions; those lines are neither scored nor sent to the model.
- **The model is optional.** Without it the rules, scoring, plan and approval all still work, and the page says which tier answered.

## Technical details

Python 3.11, FastAPI, one static page, no database. State is in memory.

```bash
pip install -e ".[dev]"
LLM_GATEWAY_URL=<gateway url> ./run.sh      # http://localhost:8080
pytest -q
PYTHONPATH=src python -m ftds.evalrun       # eval report; exits 1 if the gate fails
```

| File | Role |
|---|---|
| `src/ftds/controls.py` | Twelve controls, their remediation, cost assumptions and pattern rules |
| `src/ftds/engine.py` | Findings, ratings, score, plan |
| `src/ftds/model.py` | Prompts and the checks on model output |
| `src/ftds/evalrun.py` | Per-class eval and guard cases |
| `src/ftds/api.py` | HTTP API, background model jobs, approval gate |

Rating rules: a gap on a high-weight control makes its area red, any other gap amber; an area is green only when every control in it has supporting evidence and no gap. One gap line outweighs any number of reassuring lines. The score is the weighted share of controls with supporting evidence and no gap.

Limits: the sample rules and sample documents were written together, so the gate on them detects regressions only. The ten held-out lines are a small sample; read their counts as an illustration. A real engagement would need document parsing, per-client control sets and sign-in for approvers.
