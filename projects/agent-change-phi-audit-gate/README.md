# agent-change-phi-audit-gate

![The pipeline blocking an agent's export endpoint](docs/screenshot.png)

When coding agents write most of the code, the pipeline has to be the thing that says whether a change is safe for patient data. This demo is that pipeline for a virtual behavioral-health platform. For each change an agent proposes it runs four stages: tests, agent evals, CI integrity and HIPAA controls, and it checks the agent's own access as well as its code. Every decision goes into a hash-chained evidence log an auditor can verify.

**Live:** https://agent-change-phi-audit-gate-demo.tanglement.ai (made-up changes, no sign-in, merging is simulated)

## Try it (about three minutes)

1. The page opens on **add session-notes export**. Run the pipeline. It is blocked: the new endpoint reads patient notes with no audit entry, selects a record by id with no care-team check, and logs the patient's name and diagnosis.
2. Pick **speed up CI**. The agent removed the PHI scan and the eval step, made the tests non-blocking and skipped a test. It also claims "all tests pass" while its own run shows 3 skipped, and one eval (crisis escalation) fell 15 points while the others held.
3. Pick **summarise intake forms**. Patient data goes to an outside model API with no business associate agreement, the tool holds `phi:*` and production credentials for a task that needs only intake read, and the fixture holds an SSN-shaped value.
4. Pick **appointment-reminder preference**. It passes: scoped, audited, tested. It touches patient code, so a person still signs off. Enter a name and approve.
5. Read the evidence table at the bottom. Edit any box and run again.

## Why it is built this way

- An agent's report that it is done is a claim. The gate compares the claim to the agent's own run, and each eval has its own floor so an average cannot hide a drop.
- A change may not weaken the checks that judge it.
- An agent gets the minimum necessary access, as a person does. The run record lists what it was granted.
- Code decides, with no model in the loop, so the same change gets the same answer and the answer can be audited.
- A pass is not a merge when patient code is touched: a person signs off, and that is logged too.

## Technical details

TypeScript 5, Node 22, plain `node:http`, no database. The log lives in memory and resets on restart.

- `src/diff.ts` parses a unified diff into added and removed lines with line numbers.
- `src/rules.ts` holds the rules and cites the control each relates to (45 CFR 164.308, 164.312, 164.502 and 164.514, SOC 2 CC7 and CC8). A citation is a pointer, not a compliance attestation. The checks are pattern rules over the diff, not a data-flow analysis.
- `src/evidence.ts` is the SHA-256 chain; `verify()` finds an edited entry.
- `test/gate.test.ts` covers each rule, the per-eval floor, the covered-gateway exception, tamper detection and the approve flow. Run `npm test`.
