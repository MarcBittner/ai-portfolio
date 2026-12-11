# Terraform merge-queue gate for a HIPAA Postgres database (TypeScript, NestJS)

Coding agents now open as many Terraform pull requests as people do. This gate sits in the merge queue in front of `terraform apply` and asks one thing of every change: would it expose or lose the Postgres database that holds patient records? A change that would is ejected from the queue with the reason, a drafted fix and a re-check, so the rest of the queue keeps moving. A change that passes still waits for a named person to approve it.

**Live:** https://phi-database-terraform-gate-ts.demo.tanglement.ai · All data is made up. Nothing touches a real cloud.

This is the TypeScript and NestJS version of `phi-database-terraform-gate`. The checks, sample plans and labelled cases are the same; the server is a port, and it adds the merge queue.

## Try it (about three minutes)

1. The page opens on a queue of five open changes, some written by agents and some by people. Press **Run the gate on the queue**. One change is ready; four are ejected, each with the rules that fired.
2. On the first ejected change (it opens the members database to the internet) press **Amend from drafted fix**. The fix is drafted and re-checked by the gate before the change re-enters the queue. Run the gate again: it is now ready.
3. Press **Approve and merge** on a ready change. The gate checks the plan once more first.
4. The rename of the payments database has no code fix, because Terraform would delete it. The gate says so instead of guessing.
5. Under "Or inspect one change", pick a change, press **Draft the fix** and read the diff, then **Try a bad fix**: it closes the hole but switches off deletion protection, so it is rejected.
6. Press **Let the model propose a fix**. The answer goes through the same checks.
7. Press **Run the labelled cases** to see the gate scored next to the shortcut "block any delete".

## Why it is built this way

- The cheapest time to stop a public database is before it exists. The plan already says what will happen.
- A merge queue that only says no slows everyone down. This one ejects the one bad change and hands back the diff that gets it through.
- Code decides, the model proposes. Any fix, from code or from a model, may only set a short list of attributes to safe values, and must clear the findings when the gate runs again.
- Some things have no safe edit (a database being destroyed, encryption on a live database). The gate says that.

## Technical details

TypeScript 5, Node 22, NestJS 10 (Express). No database; the queue and the audit log are in memory and reset on restart.

- `src/rules.ts`: checks over `terraform show -json` output (`aws_db_instance`, security groups and ingress rules, parameter groups), the drafted edits, and the verifier. Rules: public address, port 5432 open to the world (port ranges, all-protocol rules and IPv6 included), no storage encryption, backups under 7 days, deletion protection off, TLS not forced, database destroyed. Each finding cites the HIPAA Security Rule safeguard it relates to (45 CFR 164.308 and 164.312). This is a pointer, not a compliance attestation.
- `src/queue.ts`: the merge queue. A change is queued, then ready or ejected by the gate, can be amended from a verified fix, and merges only from ready with an approver name and a final re-check.
- `src/gate.controller.ts`: the NestJS controller and routes (`/api/review`, `/api/fix`, `/api/bad-fix`, `/api/model-fix`, `/api/note`, `/api/approve`, `/api/queue/*`, `/api/eval`, `/health`).
- `src/hcl.ts`: renders edited resources as Terraform text for the diff.
- `src/model.ts`, `src/llm.ts`: fix proposal and pull request note through an OpenAI-compatible gateway (`LLM_GATEWAY_URL`). A note that names a resource not in the plan, or calls a blocked change safe, is replaced by a code-written one.
- `src/evaluate.ts`: hand-labelled cases next to the shortcut "block any delete". It scores the rules, not the live model.

```bash
npm install
npm run typecheck && npm test
npm run eval
npm run build && PORT=8080 npm start
```
