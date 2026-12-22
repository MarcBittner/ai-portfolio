# contract-assessment-desk

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://contract-assessment-desk-demo.tanglement.dev

![assessment schedule and findings](docs/screenshot.png)

A security engineer on a managed cloud service owes each healthcare customer a vulnerability assessment on the schedule in its contract, and fixes within set times. This desk shows which assessments are due, tests the controls, reads the image scan, and keeps a finding open until a retest shows it is gone. The customers and data are invented.

## Try it

1. Press **Reset sample data**. In the table **Assessments due under contract**, Northfield Health Network is overdue.
2. Press **Northfield Health Network**, then **Run assessment**. The findings list fills with failed control tests and scanner results, each with a fix-by date.
3. On the row **No administration port open to the internet**, press **Open ticket**. The service desk payload appears under the table.
4. On the same row press **Apply fix**. The row reads **fix applied, awaiting retest** and stays open. Press **Run assessment** again and it reads **closed by retest**.
5. Press **Write report**. You get the update for the SecOps team: open and overdue findings, every control test mapped to HIPAA and SOC 2, and an evidence hash. Press **Download report** to keep it.

## Why it is built this way

- Applying a fix changes the environment, never the finding. Only a new assessment can close it, so an auditor sees a retest behind every closure.
- A finding keeps the date it was first seen. Running another assessment cannot reset the contract clock.
- A control with nothing to test reads **not tested**, not pass.
- Each run hashes the settings it read and the scanner report, so the written result can be checked against its evidence.

## Technical details

- Python 3.11 and FastAPI (REST, `/docs`). One static HTML page with no build step.
- Seven control tests over a configuration snapshot: public storage, encryption at rest, database TLS, backup retention, open admin ports, MFA, audit logging. Mapped to HIPAA, SOC 2 and ISO 27001.
- Image findings come from a Trivy JSON report (`trivy image --format json`). You can import your own on the page.
- State is held in memory and shared by visitors. **Reset sample data** restores it.
- Tests: pytest on the schedule, fix dates, retest rule, report, parser and API, run in CI.
- Not included: live cloud collection, running the scanner itself, sending tickets, sign-in.

```sh
docker build -t contract-assessment-desk . && docker run -p 8080:8080 contract-assessment-desk
```
