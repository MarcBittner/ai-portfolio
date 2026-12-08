# secure-delivery-policy-desk

The checks that run in a delivery pipeline, treated as a product for the engineers who use them. It answers the questions a platform security team gets every week: what is actually covered, is it safe to turn this check from "report" to "block", why was my push blocked, can I get an exception, and can a bot fix this dependency without weakening the pipeline.

It runs on a made-up company: five repositories and their delivery paths, six kinds of check (secret scanning, static analysis, dependency, container, infrastructure-as-code, and prompt and model-config lint), twelve findings, 60 recorded builds, a list of exceptions and three dependency advisories. Code makes every decision. A small shared model only words messages and pull request text, its output is checked, and the page says which model answered.

**Live:** https://secure-delivery-policy-desk.demo.tanglement.ai (synthetic data, no sign-in)

## Try this (3 minutes)

1. **What is covered**: a matrix of repositories against checks. Two cells are red (an expired scanner token, an IaC scan that only runs on plan), three are missing. The prompt and model-config files are listed as inventory; tests of AI behaviour are shown as someone else's check, not counted as scanner coverage.
2. **Roll static analysis to block**: the simulation over 60 recorded builds says *stay and tune*: 7 false blocks, mostly one rule firing on test tokens. Step 4 shows the same pattern as three repeated exceptions; the generated policy pull request replaces them with one suppression, and the second simulation says *promote*: no false blocks, 1.8 extra minutes a build. The same page promotes IaC checks with no tuning.
3. **A blocked push**: a diff with a real-looking cloud key and a source-host token is blocked with the file, line, masked value and what to do. A documentation placeholder, a low-entropy test dummy and a lock-file hash are left alone (a "long string" regex flags four lines, the scanner two).
4. **Exceptions**: request three. A high finding for 30 days is refused (14 days maximum), a critical one is escalated to Security leadership, a medium one with an owner, reason and expiry is approved and written to the audit trail. An expired one puts its finding back under enforcement.
5. **A fix pull request**: reproduces the vulnerable version from the lockfile, finds the call site, writes a regression test, and proposes the bump with rollback and review. A major version bump is flagged for a human. A proposal that edits the CI workflow, drops a required check, auto-merges, or has no rollback is refused (shown in the eval).
6. **Metrics**: coverage, finding age by risk, time to triage and fix, false blocks, build delay, bypasses; mitigated findings are counted apart from fixed ones, with the same numbers as GRC evidence lines.
7. **Eval**: the offline gate.

The tick box "let a small shared model word the messages" sends the block message, the policy pull request text and the fix description through the shared model gateway. If the model's text names an id or version the code did not compute, it is discarded and the template text is shown.

## Run locally

```bash
cd projects/secure-delivery-policy-desk
pip install -e ".[dev]"
PYTHONPATH=src uvicorn deliverydesk.api:app --port 8047
PYTHONPATH=src python -m deliverydesk.evaluate   # prints the eval, exits 1 if the gate fails
pytest -q && ruff check src tests
```

## Technical details

- **Stack:** Python 3.11, FastAPI, one static page, no database; state (rollout modes, exceptions, audit log) lives in memory and is shared by all visitors, with reset buttons. 256 MB read-only container, `GET /health`.
- **Decision (`policy.py`):** score = severity (1 to 4) + 1 if exploitable + 1 if internet-facing - 1 per compensating control. 5 or more is block-worthy, 4 is warn-worthy. A live secret with no compensating control is always block-worthy. The check's rollout mode then caps the effect: report-only reports, warn warns, block blocks. The reasons are returned with every decision.
- **Rollout simulation:** replays 60 seeded builds (fixed seed, rule table in `data.py` with a hand-set false-positive flag per rule). Gate: false-block rate at most 3 % and at most 2 extra minutes per build, where delay is the in-path check time plus 9 minutes per false block. Moving back toward report-only is always allowed. `suppress` removes a rule from the replay, as a path-scoped suppression would.
- **Push protection (`secretscan.py`):** reads only the added lines of a unified diff, five patterns, placeholder words ignored, assignments need Shannon entropy of at least 3.0. Values are masked in every output and never sent to the model.
- **Exceptions (`exceptions.py`):** owner must be in the directory, reason at least 30 characters, expiry in the future and within 14 / 90 / 180 days for high / medium / low; critical and live secrets escalate. A pattern of 3 or more approved exceptions for one rule across 2 or more repositories produces a `.delivery/policy.yml` suppression with a review date. "Today" is fixed at 2026-12-08 so the demo is reproducible.
- **Fix proposals (`autofix.py`):** version compare is local semver; `reproduce` checks the lockfile against the advisory range and the call-site table; `validate` allows only manifests, lockfiles and the regression test to change, requires the required-check list unchanged, a rollback and a regression test, forbids auto-merge when review is needed, and checks the bump label against the versions. `check_text` rejects model text that omits the advisory id or the target version, or states any other version. Package names and advisory ids are fictional.
- **Metrics (`metrics.py`):** medians via `statistics.median`; coverage counts only applicable repository/check pairs; mitigated (compensating control in place) and fixed are separate counters.
- **LLM:** `LLM_GATEWAY_URL` points at the shared gateway (cache, hosted models, small CPU model). Offline or on error the template text is used and labelled.
- **Eval (`evaluate.py`):** 10 policy cases, 9 exception cases, scanner precision and recall on a labelled diff against a long-string regex, 6 mutated fix proposals that must be refused, and the rollout verdicts. Expected values are typed by hand and share no code with the functions they check. The 60 builds are synthetic: the false-block numbers show the method, not a measured rate.
- **Not done:** no live GitHub, scanner or cloud connectors (the sandbox data stands in); no Terraform or Go (the same logic is Python here); the scanners themselves are not reimplemented, the demo shows how their output is governed.
