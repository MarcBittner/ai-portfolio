# key-service-design-review

A design-review gate for a key-management or signing service. Give it an RFC (the prose and the design facts behind it). It runs 18 weighted checks, returns **SHIP**, **SHIP WITH CONDITIONS** or **HOLD**, lists the sign-offs the change needs, writes the questions to put to the author, and points at every sentence in the RFC that the design contradicts.

**Live:** https://key-service-design-review.demo.tanglement.ai (three fictional RFCs; nothing here describes a real system).

## Try this (about 3 minutes)

1. Press **1. A sound RFC with two process gaps**. Score 94, SHIP WITH CONDITIONS: the design is right, but the rotation runbook is missing and nothing has been fuzzed. The required sign-offs and the two questions for the author are listed.
2. Press **2. The RFC whose prose promises more than its design**. Score 47, HOLD. The text says "private keys never leave the enclave", the design says keys are exportable; the text says "dual control", the design needs one approval from one role. Each contradiction is shown next to the finding that caught it.
3. Press **3. Backup rework that was never restored**. HOLD on three high findings together: all shares sit with one team, no restore drill, and a log that cannot prove it was not edited. Two highs alone would only be conditions.
4. Press **4. Show the eval**. 34 cases, 89 seeded defects, precision and recall per check, verdict accuracy, and the regression gate.
5. Tick the optional box and review again to let a free hosted model word the review note. The page says which model answered, and keeps the rule-based note when the model's wording is rejected.

## Why it is built this way

- **The code decides; the model phrases.** Findings, score and verdict come from a tested rubric. The model only writes the short note, and the note is kept only if it opens with the computed verdict and states the computed score (the small CPU model often drops one, in which case the rule-based note stays and the page says so).
- **Paranoia is a checklist, not a mood.** Every check names the design fact it read and the question it puts to the author.
- **Prose is not evidence.** A claim in the RFC counts for nothing until the facts agree; where they do not, the page shows both side by side.
- **A bar with a rule you can read.** Any critical finding holds the change; so do three high findings together. The rule is one function and is restated in the eval, so changing it shows up.
- **Honest limits.** The eval measures the rubric against defects seeded into synthetic designs. It is not a claim about how a real design review would go, and it does not replace one.

## Run locally

```bash
cd projects/key-service-design-review
./run.sh setup
./run.sh serve     # http://127.0.0.1:8040
./run.sh test
./run.sh eval
```

## Technical details

- Python 3.11, FastAPI, pydantic; one static page, no build step; in-memory data, no database. Container: `Dockerfile`, serves on `$PORT`, `GET /health`, 256 MB (`oracle.conf`).
- `checks.py`: 18 checks across key custody (export, hardware-backed storage, attestation before release, per-tenant isolation), signing control (quorum of distinct roles, deny-by-default policy, guarded admin override, mutual auth with replay protection, per-key velocity limits), recovery (backup shares across teams, restore drill within 180 days, rotation with a runbook, compromise runbook with revocation under an hour), integrity (append-only, hash-chained, off-box audit log; log redaction) and delivery (canary, flag and rollback; pinned dependencies and signed builds; threat model and fuzzing). Severities weigh 10, 6 and 3.
- `review.py`: runs every check, scores by lost weight, maps failures to required sign-offs, and matches each failed check's claim pattern against the RFC prose to surface contradictions.
- `evaluate.py`: three hand-labelled RFCs, a clean design, and 30 variants made by seeding 1 to 4 defects into it (fixed seed, identical output every run). Attestation only applies to enclave storage, so it is not seeded together with a non-hardware store. Gate: precision and recall at least 0.95, verdict accuracy 1.0.
- `llm.py`: shared gateway client (`LLM_GATEWAY_URL`); offline on any error; the tier label is shown in the UI.
- Tests: `tests/` (every check triggered by its own mutation, verdict thresholds, contradiction matching, API and model-output handling). CI: `projects-ci`.
