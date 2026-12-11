# Matter isolation review for AI-written Go

A platform that handles confidential legal disputes is built with Claude Code, so most changes reach review AI-written and already passing their tests. This reviewer reads each Go or TypeScript diff the way the security lead on that team would: it finds the change that lets one tenant reach another tenant's matter, replays the exploit against a seeded two-tenant store, applies a patch, replays again and shows the request denied, then writes the regression test that was missing. A second page gates an AI feature's tool calls against prompt injection.

Live demo: https://matter-isolation-go-review.demo.tanglement.ai

All code, tenants, matters and data are synthetic. Variant of `tenant-isolation-pr-reviewer`, extended with Go rules and a dispute-platform data set.

## Try it (about 3 minutes)

1. On **PR review** press **Review the first PR**. An AI-written Go `GetExhibit` runs `SELECT ... FROM exhibits WHERE id = $1`: no `tenant_id`. One critical finding, with the offending line.
2. Read the **Exploit replay** card: a caller in `org_a` asks for exhibit `ex_202`, a confidential settlement offer in another tenant's sealed matter, and gets it. The patch adds `AND tenant_id = $2` bound to `caller.TenantID`; the same request now returns `sql.ErrNoRows`. A Go regression test is generated.
3. Pick **GetExhibit, tenant-scoped**: no finding. Pick **DeleteRuling for withdrawn drafts**: a delete that crosses tenants, replayed the same way. Pick **log the audit signing key on rotation** (a KMS data key written to `slog`) and **import an exhibit from a party-supplied URL** (SSRF).
4. Open **Agent guard**, pick **Exfiltrate rows to an attacker URL**. A scripted agent obeys an instruction hidden in a tool result; the gate allows the user's own query and blocks the outbound call, naming the rule.
5. Open **Eval**: per-class precision and recall over 24 labelled changes (7 Go, 17 TypeScript and Python), a context-blind keyword scanner beside them (precision 0.75: it flags the correctly scoped queries too), exploit replay results and the regression gate.
6. Optional: tick **write the review comment with the model**. Code rejects a comment that names a finding class, id or file that is not in the computed review.

## Why this fits a Staff Go and Security engineer on an AI-built legal platform

- **More review than writing.** When an assistant writes most of the code, the job is catching the flaw that passed tests. Every finding here comes with the exploit, the fix and the test that would have caught it.
- **Tenant and matter isolation, in Go.** The checks read `database/sql` calls the way a reviewer does: is the tenant key in the WHERE clause and bound to the caller, not to a request field?
- **Key management and audit trails.** Writing a KMS data key for the audit chain to logs is flagged; the review routes any change under `audit/` or `keys/` to at least a checklist review.
- **Security of the AI features.** The agent gate treats tool output as untrusted: no tool the session was not granted, no foreign tenant id, no egress outside the allowlist.
- **Verified, never rubber-stamped.** The model may phrase the comment; code checks every class, id and file it names against the computed review.

## Why it is built this way

- **Code decides, the model narrates.** Findings, severity, tier and replay come from tested rules.
- **Reproduce, then fix, then prove it.** A finding is more useful when the reviewer can see the leaked row, the patch and the denied replay.
- **Measure misses and false positives.** The context-blind scanner flags every unscoped-looking call; the context-aware rules do not.
- **Test the agent, not just the code.** Injection payloads are repeatable cases with expected verdicts (allow, confirm, block).

What it does not do: parse a full repository, type-check Go, run real tests, or call a real agent. Rules are regular expressions over added lines; a query built in a helper or through an ORM will be missed, and isolation is checked per tenant, not per matter within one tenant. The 24 changes and 10 agent cases are written by the author, so the 100% figures show the method works on this set, not on real code. First run of the Go set: 7 of 7 changes classified correctly (written alongside the rules).

## Run it

```
pip install -e ".[dev]"
uvicorn tipr.api:app --port 8080
python -m tipr.evaluation          # offline eval and gate (exit 1 if it fails)
pytest -q
```

Set `LLM_GATEWAY_URL` for the model comment.

## Technical details

- Python 3.11, FastAPI, no database; state is in memory. Container listens on `$PORT`, `GET /health`, 256 MB.
- `review.py`: Go `database/sql` calls with a literal query (`QueryRowContext`, `QueryContext`, `ExecContext`) are checked for `tenant_id` in the WHERE clause; `fmt.Sprintf` into SQL is SQLI; `exec.Command`, `http.Get/Post` and `slog` lines feed the EXEC, SSRF and SECRET_LOG rules. Diff parser (added and context lines with line numbers), eight class rules with mitigation detection (tenant key in the filter, role check, parameterized query, host allowlist, tool grant check, sandbox, retrieval filter), tier routing (critical or high: security review; medium: spot-check; sensitive path only: checklist; else self-serve).
- `replay.py`: seeded two-tenant store (matters, exhibits, rulings, awards, plus the TypeScript tables). A filter key not bound to the caller is treated as attacker-controlled. Go patch = append `AND tenant_id = $N` bound to `caller.TenantID`, plus a Go test that expects `sql.ErrNoRows`; TypeScript patch = prepend `orgId: ctx.orgId`.
- `agentguard.py`: gate rules G1 tool grant, G2 foreign tenant id, G3 egress allowlist, G4 write from viewer, G5 secrets store, G6 call derived from tool output that contains instructions (confirm). The naive agent is a regex script, not a model.
- `evaluation.py`: per-class and per-split precision and recall, baseline file `data/eval_baseline.json`, regression gate.
- API: `POST /api/review`, `POST /api/guard`, `GET /api/eval`, `GET /api/job/{id}`, `GET /api/metrics`.
