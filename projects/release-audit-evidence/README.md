# release-audit-evidence

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

Live: https://release-audit-evidence-demo.tanglement.dev

![release gate screen with a blocked release](docs/screenshot.png)

A team that runs a health benefit platform for employers has to ship often and still show an auditor that every change was safe. This demo blocks a release with risky cloud settings or unpatched software, and writes down the proof for SOC 2 and HIPAA while the work happens. All services, people and findings are invented.

## Try it

1. Press **Reset sample data**. On **Releases**, **claims-api** is selected. Press **Run security gate**. It is blocked, and each finding names its SOC 2 criterion and HIPAA safeguard.
2. Press **Apply suggested Terraform fix**, then **Run security gate** again. One finding is left: a critical vulnerability.
3. Open **Vulnerabilities** and press **Patch** on **CVE-SAMPLE-1042**. Go back to **Releases** and press **Run security gate**. It passes.
4. Type `Sam K.` in **Approver name** and press **Approve and release**. Typing the author's name, `Dana R.`, is refused.
5. Open **Audit evidence**. Press **Verify records**, then **Download audit pack** to get the file an auditor would ask for.

## Why it is built this way

- The gate reads the Terraform plan, not the source files, because the plan shows what will really be created.
- Evidence is written by the check itself, so nobody has to collect screenshots before an audit.
- Each record carries the hash of the one before it, so a later edit shows up.
- An accepted risk needs a reason and an end date of 30 days at most. When it ends, the finding blocks again.
- The checks are plain rules with no language model, so the same plan always gets the same answer.

## Technical details

- Python 3.11 and FastAPI, one static page, no database.
- `gate.py` checks RDS, S3 public access, security group ingress, IAM policies, ECS task secrets and CloudWatch log retention. It also runs in a pipeline and exits 1 on any finding. In a GitHub Actions job:

```yaml
- run: terraform show -json tfplan > plan.json
- run: python -m release_evidence.gate plan.json vulns.json
```

- Tests (pytest, run in CI): the gate rules, the whole path from blocked to released, the hash chain and the command's exit code.
- Not included: sign-in, real scanner imports, resource types other than those above. Data is held in memory, shared by all visitors and reset on restart. The control references are a starting map, not an audit opinion.

```sh
docker build -t release-audit-evidence . && docker run -p 8080:8080 release-audit-evidence
```
