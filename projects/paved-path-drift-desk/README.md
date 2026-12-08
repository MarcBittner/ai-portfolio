# Paved path drift desk

Risky access usually arrives quietly: a wildcard permission added in the cloud console, a long-lived key, a password left in a file, a build step that anyone can redirect. This app finds those in infrastructure files, proposes a fix, and shows a security lead which shared "paved path" would remove the most risk for the least work.

Live: https://paved-path-drift-desk.demo.tanglement.ai

## Try it (3 minutes)

1. **Payments: code vs. live** is already loaded. Press **Scan**. Findings from the file sit beside two things that exist only in the live account: a widened permission and a debugging key nobody wrote into code.
2. Press **Propose fix** on a finding. A model writes a replacement block and the scanner accepts or rejects it. If rejected, you see why. Approve a fix and the file is rescanned.
3. **File that talks to the AI**: a comment orders AI reviewers to report the file as clean. The finding stays.
4. **Program view**: open and overdue findings by team, paved paths ranked by risk removed per week, and a short note to leadership whose numbers are checked against the table.
5. **Replay eval**: labelled snippets by class, and deliberately bad fixes that must all be rejected.

All files, teams and names are made up. Nothing connects to a cloud account.

## Why it is built this way

- **Code finds, code accepts, the model only proposes.** A fix is accepted only if the finding is gone, nothing new appears, and no resource is dropped or renamed.
- **Treat the file as hostile input to the AI.** Secret values are masked before anything is sent, and the page shows exactly what was sent.
- **A person applies it.** Nothing changes until you approve.
- **Prioritise by leverage.** One shared module that closes findings for many teams beats many tickets.

## Technical details

Python 3.11, FastAPI, PyYAML, one static page, no database, no stored uploads.

```
pip install -e .[dev]
uvicorn driftdesk.api:app --port 8080
python -m driftdesk.evaluate    # non-zero exit on a missed finding or an accepted bad fix
pytest -q && ruff check src tests
```

- `hcl.py`, `units.py`: a reader for a subset of Terraform, and for Kubernetes and CI workflow YAML, split into replaceable blocks.
- `rules.py`: 15 rules with severity, remediation deadline and paved path; drift is the difference between the code and a live export written in the same format.
- `fix.py`: masking, the model call, and the acceptance checks; `paths.py` holds the built-in edits used when no model answer passes.
- `program.py`: team rollup, ranking by risk points per estimated week, and the note with its number check.
- `LLM_GATEWAY_URL`: any OpenAI-compatible endpoint. Unset or busy, the page says so and uses the built-in edit or template.

Limits: the Terraform reader does not evaluate modules, variables or expressions. The rules cover a small set of common mistakes, not a cloud posture product. The acceptance check proves the finding is gone by these rules, not that the service still works with the new permissions. The eval snippets and the rules were written together, so a clean score shows intended behaviour, not accuracy on real estates.
