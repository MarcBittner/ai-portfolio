# Patient database Terraform gate

A health data platform keeps member records in Postgres. Before `terraform apply` runs, this gate checks whether the change would expose or lose that database. If it would, the gate blocks it, drafts the fix as a Terraform diff, re-checks the fixed plan, and waits for a person to approve.

**Live:** https://phi-database-terraform-gate.demo.tanglement.ai · All data is made up. Nothing touches a real cloud.

## Try it (about three minutes)

1. The page opens on a change that makes the members database public so an analyst can connect from home: **Blocked**, two problems.
2. Press **Draft the fix**. The diff turns the public address off and limits port 5432 to the application's security group.
3. Press **Use this fix and re-run the gate**. It passes. Type a name and press **Approve apply**.
4. Go back to the first change and press **Try a bad fix**. It closes the hole but also switches off deletion protection, so it is rejected.
5. Press **Let the model propose a fix**. The model's answer goes through the same checks, and the page shows what it said if it is rejected.
6. Pick **rename the payments database**. Terraform would delete it and create an empty one. No code edit fixes that, and the gate says so.
7. Press **Run the labelled cases**.

## Why it is built this way

- The cheapest time to stop a public database is before it exists. The plan already says what will happen.
- A gate that only says no slows teams down. This one hands back the diff that gets the change through.
- Code decides, the model proposes. Any fix, from code or from a model, may only set a short list of attributes to safe values, and must clear the findings when the gate runs again.
- Some things have no safe edit (a database being destroyed, encryption on a live database). The gate says that instead of guessing.

## Technical details

Python 3.11, FastAPI, one static page, no database. The audit log is in memory.

- `src/phigate/rules.py`: checks over `terraform show -json` output (`aws_db_instance`, security groups and ingress rules, parameter groups), the drafted edits, and the verifier. Rules: public address, port 5432 open to the world (including port ranges, all-protocol rules and IPv6), no storage encryption, backups under 7 days, deletion protection off, TLS not forced, database destroyed.
- Each finding cites the HIPAA Security Rule safeguard it relates to (45 CFR 164.308 and 164.312). This is a pointer, not a compliance attestation.
- `src/phigate/hcl.py`: renders the edited resources as Terraform text for the diff. It is rebuilt from the plan, not patched into real source files.
- `src/phigate/model.py`: fix proposal and pull request note through an OpenAI-compatible gateway (`LLM_GATEWAY_URL`). A note that names a resource not in the plan, or calls a blocked change safe, is replaced by a code-written one.
- `src/phigate/evaluate.py`: hand-labelled cases next to the shortcut "block any delete". It scores the rules, not the live model.

```bash
pip install -e '.[dev]'
ruff check src tests && pytest -q
PYTHONPATH=src python -m phigate.evaluate
PYTHONPATH=src uvicorn phigate.api:app --port 8080
```
