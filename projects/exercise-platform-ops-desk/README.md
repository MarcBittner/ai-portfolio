# exercise-platform-ops-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://exercise-platform-ops-desk-demo.tanglement.dev

![cyber range operations desk](docs/screenshot.png)

A company that runs live cyber attack training for customers has two things it cannot miss: the next scheduled exercise and its SOC 2 Type II audit. This desk shows which exercises are at risk and why, which audit controls have failed tests, and what finished exercises are still costing. The customers, staff and numbers are invented.

## Try it

1. Press **Reset sample data**. **Exercises at risk** reads 3 of 3, each with its reason.
2. Open **Releases** and press **Approve and ship**. The release is blocked: its plan opens an admin port to the internet and leaves a disk unencrypted. Press **Use the corrected plan**, then **Approve and ship** again. It ships.
3. Open **Incidents** and press **File review and close**. Then open **Recovery** and press **Run restore test** on **Scoring database** (45 minutes, **Met**) and on **Range image registry** (180 minutes, **Missed**).
4. Open **Exercises**. EX-311 and EX-312 are **Ready**. EX-313 stays **At risk** because the registry restore missed its target.
5. Open **SOC 2 controls** and press **Show tests** next to **A1.3** to see the new exception. Press **Write response**, save one, then press **Download auditor evidence (CSV)**.

## Why it is built this way

- Control results are calculated from releases, accounts, incidents and restore tests. Nobody types in "passing", so the board cannot disagree with the records.
- A response never turns an exception into a pass. A Type II audit covers a whole period, so a failure stays on file with its cause and fix.
- The release gate reads the Terraform plan itself, and the server enforces it. The author cannot approve, and a shipped plan cannot be edited.
- Exercise readiness and audit results come from the same records, so one restore test can clear an exercise and add an audit exception.

## Technical details

- Python 3.11 and FastAPI (`/docs` lists the API). A plain HTML and JavaScript page with no build step.
- `plan.py` reads the `terraform show -json` shape: admin ports open to the internet, unencrypted storage, deletion of a data store. It is a short rule list, not a full policy scanner.
- `controls.py` holds the six controls, exercise readiness, spend and the leadership report.
- Tests (pytest) cover the seeded exceptions, the release gate, plan checks, restore results, responses and the CSV export. CI runs them with ruff.
- Not included: sign-in, a database, or connections to a cloud, ticket system or identity provider. Restore tests are simulated (size divided by an assumed restore rate). Data is in memory, shared by all visitors, and resets on restart.

```sh
docker build -t exercise-platform-ops-desk . && docker run -p 8080:8080 exercise-platform-ops-desk
```
