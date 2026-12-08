# Security program assessment assistant

Turns a customer intake and their infrastructure config into three things a security advisor hands over in a first engagement: a scored security posture, a prioritised program with owners and dates, and a progress tracker that only credits a control once there is evidence for it.

Live demo: https://security-program-assessment-assistant.demo.tanglement.ai

The sample customer is a fictional 45-person analytics company on AWS, Kubernetes and Terraform that wants SOC 2 in 90 days and HIPAA safeguards for a health-data pilot. Everything is synthetic.

## Try it (about 3 minutes)

1. The intake is preloaded. Press **Run assessment**. Each framework shows two numbers: what the customer says is in place, and what is actually evidenced. The gap between them is the point.
2. Read **Said yes, config says no**. The customer answered "yes" to ten controls (encryption at rest, no open admin ports, no privileged containers, and so on); the Terraform and Kubernetes they pasted disagree. Click a finding to see the exact file, line and text, the fix, and a plain-English explanation written by a model for a non-technical founder.
3. Open **Program**. Each open control has an owner, a due date and a phase. Dates come from each owner's weekly capacity and from dependencies (alerting waits for logging). The riskiest contradictions land first.
4. Type `trust me` as evidence for one control and press **Mark done**: it is refused. Enter an https link for another and the audit-ready number rises.
5. On **Intake**, press **Try a framework with no mapping**. The tool says so instead of inventing a mapping.
6. **Founder summary** asks the model for three sentences. The page shows which tier answered. A draft that states a number or control that was not in the facts is thrown away and the deterministic summary is shown instead.
7. **Eval** shows the scanner's precision and recall on a labelled sample and on a held-out bundle, with decoys, plus the plan checks.

## Why it is built this way

- **The advisor's judgement is code; the model only phrases it.** Scoring, prioritisation, scheduling and the evidence rule are plain tested functions. The model explains and summarises, and its output is validated against the facts it was given.
- **Said versus shown.** A questionnaire answer is a claim. A control is "audit-ready" only with a link to evidence, or a clean result from the config scan. Customers are routinely more confident than their configuration.
- **One control catalog, five frameworks.** Each control maps to SOC 2, ISO 27001:2022, HIPAA, NIST CSF 2.0 and CMMC Level 2 and to where it shows up in AWS, Kubernetes and Terraform, so one piece of work counts toward several audits.
- **Honest limits.** The scanner has 13 rules, not a complete review. The framework mapping is an illustrative crosswalk for planning, not the standard text. Ground truth was labelled by the author, so the eval is a regression gate, not an accuracy claim.

## Run it

```
pip install -e ".[dev]"
uvicorn spa.api:app --port 8080       # http://localhost:8080
python -m spa.evaluation              # offline eval and gates (exit 1 on failure)
pytest -q
```

Set `LLM_GATEWAY_URL` to enable the model-written text.

## Technical details

- **Stack:** Python 3.11, FastAPI, PyYAML, one static page. Stateless: the page holds the intake and progress and posts them on each call, so nothing is stored server-side and visitors cannot see each other's data.
- **Catalog (`catalog.py`):** 27 controls with risk (1-5), effort in days, an owner role, dependencies, an intake question, framework references and the infrastructure that evidences them.
- **Scan (`scan.py`):** Terraform is parsed into `resource` blocks by brace matching after comments are blanked (line numbers kept); Kubernetes manifests with PyYAML. Rules: unencrypted or public S3, SSH/RDP open to the world, unencrypted, public or short-retention RDS, wildcard IAM, KMS without rotation, no CloudTrail, privileged or host-network containers, unpinned images, Secrets in manifests, no NetworkPolicy. Cross-resource references (a bucket and its separate encryption resource) are followed across files.
- **Posture (`plan.py`):** claimed credit is yes 1, partial 0.5, no 0, halved when the scan contradicts the answer. Evidenced credit needs a valid https link or a clean scan on a scan-covered control. Framework scores are risk-weighted over the controls that framework references.
- **Priority:** `risk x frameworks that reference it / sqrt(remaining effort)`, times 1.5 when the scan contradicts the customer. Scheduling is greedy by priority, with each owner's weekly capacity and dependencies respected. All of it is deterministic and clock-free (start date is part of the intake).
- **Model text (`narrate.py`, `gateway.py`):** calls the shared LLM gateway; a full CPU queue (HTTP 429) is retried up to 75 s. The tier and label are shown. Offline-tier replies are not shown as model text. `check()` rejects any number not present in the facts and any control id not in the catalog.
- **Eval (`evaluation.py`):** 12 seeded issues and 4 decoys in the sample (a public load balancer on 443, a `publicly_accessible = true` that sits in a comment, `privileged: false`, `latest` inside a registry path), plus a held-out bundle of 4 issues and 6 decoys written in different shapes. Gates: precision and recall 1.0, no decoy, plan invariants, validator cases.
- **Hosting:** one container, 256 MB, non-root, read-only root filesystem, `GET /health`, port from `$PORT`.
