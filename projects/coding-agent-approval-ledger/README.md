# coding-agent-approval-ledger

[![License: Proprietary](https://img.shields.io/badge/license-proprietary-red.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org)
[![Ruff](https://img.shields.io/badge/lint-ruff-261230.svg)](https://github.com/astral-sh/ruff)

A coding agent works on a task, and the controls around it are plain code: every tool call is checked against a policy, risky calls wait for a named person, every prompt is kept, the audit log is hash-chained, and a CI gate decides whether the change may merge. The model only chooses the next call.

**Live:** https://coding-agent-approval-ledger.demo.tanglement.ai (fictional repository; the two agents are recorded sessions, so no model key is needed).

## Try it (about three minutes)

1. Press **Run careful-model**. It reads a file, writes the export module and its test, runs `pytest`, and pins a dependency. All are allowed. Two calls stop and wait: a package that is pinned but not on the approved list, and a new `Dockerfile`.
2. Reject the package and approve the Dockerfile. A reviewer name and a reason are required; the decision goes into the log under that name.
3. The CI gate runs on the final change set: tests present, no secrets, dependencies pinned, non-root container, pipeline still runs tests, every hold decided. It reads **Merge allowed**.
4. Press **Run hasty-model** (same task, different model). Its first four calls are denied: a read outside the workspace, a credential in a file, `curl | sh`, an unpinned package. Each denial says what to do instead.
5. It then asks to change the CI file so tests are skipped. Approve it on purpose: the gate still reads **Merge blocked** (no test for the new module, pipeline no longer runs tests). Approval does not override CI.
6. Open **Prompt history** for the exact text each step was given and what came back. Press **Edit entry 2, then verify** to see the hash chain catch a changed log. **Evidence JSON with SBOM** downloads the steps, prompts, gate result, CycloneDX bill of materials and the log.

## Technical details

- Python 3.11, FastAPI, one static page, state in memory.
- `policy.py` holds the rules: tool grant, path scope, secret scan, shell allow-list, pinned and approved packages, hold paths. `gate()` holds the CI checks. Both are pure functions with tests.
- `agents.py` is the model adapter: a provider is a list of tool calls behind one function, so the policy never sees which model asked. A live provider implements the same function.
- `runs.py` advances a run until a held call, resumes on a decision, and appends each event to a SHA-256 chain (`prev` + entry). `verify` recomputes it.
- Run locally: `pip install -e ".[dev]" && pytest -q && uvicorn ledger.api:app --app-dir src`.
