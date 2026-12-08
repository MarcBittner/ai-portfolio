# agent-change-landing-gate

When AI agents write most of the changes, the question is no longer "who reviews this pull request" but "which changes can land without anyone looking, and how do we know." This is a small working version of that gate for a Go monorepo.

Twelve changes written by four (fictional) agents are waiting. For each one the gate works out which shipped binaries it can reach, builds them twice in two different environments to prove the result is reproducible, lists what is inside them (an SBOM) and checks it against advisories and a licence policy, signs a statement about the result, and scores the risk. The change then goes to one of four lanes: **land on main**, **merge queue**, **human review**, or **blocked**. A model writes the short review note; code checks the note against the facts before it is shown.

**Live:** https://agent-change-landing-gate.demo.tanglement.ai (synthetic repository, no sign-in)

## Try this (about 3 minutes)

1. **Run the whole queue.** Twelve changes sort themselves into lanes. A documentation typo and a new test land directly because no shipped artifact changes. A rename and two dependency bumps go to the merge queue. Five are blocked, one needs a person.
2. **A build that is not reproducible.** Open *C-06*: an agent adds a build stamp from `time.Now()` at package level. Two builds give two different digests and the page names the file and line. Blocked.
3. **A dependency bump that fixes a vulnerability.** Open *C-05*: the SBOM shows the advisory present before and gone after, so the change is welcome, not merely allowed.
4. **Tamper with the SBOM.** Open *C-04*, press the verify button under the attestation: one component version is changed after signing and the check rejects it.
5. **An auth change goes to a person.** *C-08* lets local runs skip token verification. It is in code owned by the security team, so no score can send it to the merge queue.
6. **Review note from a model.** Tick "ask the shared model" and write the note again. The note is labelled with the model that wrote it. If it names no changed file, invents a number or makes the merge call itself, the code rejects it, shows what was rejected and why, and uses the rule-written note.
7. **Evaluation.** 43 labelled changes with per-lane results, the count of unsafe changes that landed without a person (must be 0), and what a plain "CI is green and the change is small" rule would have let through.
8. **Pipeline health.** A 30-day simulated change stream, every change through a PR versus the gate: lead time, change failure rate, restore time. Two sliders (how often a reviewer misses a defect, how many reviews a team finishes per day) change the comparison.

## Why it is built this way

- **Code decides, the model words.** Lanes, risk, digests and signatures are deterministic and tested. The model only writes the review note, and the note is checked against the computed facts.
- **"No shipped artifact changes" is measured, not guessed.** A comment-only or test-only change leaves every build digest identical to the base, and that is what lets it land directly.
- **Reproducibility is checked by building twice in different environments.** A clock, a host name or a moving base-image tag changes the digest. A signed statement of a non-reproducible build would be worth nothing, so blocked changes are never signed.
- **Owned code is never auto-merged.** Paths with a required owner go to that owner whatever the score.
- **The agent's trust is part of the policy.** Each agent has a scope and a track record; leaving its scope sends the change to a person.
- **Honest limits.** The repository is synthetic and the "builder" is a model of one (it hashes everything the build reads and folds in the environment for nondeterministic constructs), not a real Go toolchain. The signature is an HMAC with a demo key, not a transparency-log signature. The 43 evaluation cases were written next to the rules, so the evaluation is a regression gate, not evidence about unseen changes. The pipeline-health view is a simulation with stated assumptions, not measured data.

## Run locally

```bash
cd projects/agent-change-landing-gate
pip install -e '.[dev]'
pytest -q
LLM_GATEWAY_URL=https://llm-gateway.demo.tanglement.ai uvicorn landing_gate.api:app --port 8080
```

Without `LLM_GATEWAY_URL` the review note comes from the rules and says so.

## Technical details

- Python 3.11, FastAPI, no database; state is rebuilt on start. Image: `python:3.11-slim`, non-root, `$PORT`, `GET /health`, 256 MB.
- `repo.py` holds a synthetic Go monorepo (three services, shared packages, `go.mod`, a pinned-digest Dockerfile, an Actions workflow, CODEOWNERS). `graph.py` parses real Go import blocks and `go.mod` requirements to compute the closure of each release target.
- `build.py`: digest = SHA-256 over the toolchain pin, comment-stripped non-test sources in the closure, the versions of imported modules and the Dockerfile; nondeterministic constructs (package-level `time.Now()`/`os.Hostname()`, `$(date)` in a build step, a base image without `@sha256:`) add the environment to the hash.
- `sbom.py`: components per changed target (purl, licence), advisory check by version, delta against the base, attestation `{subject, sbom_sha256, source, builder, decision}` signed with HMAC-SHA256 (`ATTEST_KEY`, default is a public demo key).
- `policy.py`: hard gates G1 reproducibility, G2 new vulnerable dependency, G3 licence, G4 secret-shaped string in added lines, G5 tests removed; then risk points (artifacts changed, size, owned paths, risky patterns, agent scope, agent trust) and the lane rules: `HUMAN_REVIEW` for owned paths, out-of-scope edits or risk above 45; `LAND_DIRECT` only with no artifact change, risk 10 or less and a trusted in-scope agent.
- `review.py` + `llm.py`: shared gateway client; reply tier and label are shown; validator rejects a note that is too short or long, names no changed file, states a number that was not computed, or says merge/approve.
- `pipeline.py` records a structured trace per run (step, milliseconds, tokens, notional cost against paid cost, always $0 here); `GET /api/traces` summarises recent runs.
- `evaluate.py`: 43 cases from 23 templates, 7 look-alikes; `dora.py`: seeded 30-day queue simulation, deterministic for given sliders.
- Tests: `pytest -q` (graph, builds, gates, attestation tamper, validator, evaluation gate, simulation, API). projects-ci runs `ruff check src tests` and `pytest -q`.
