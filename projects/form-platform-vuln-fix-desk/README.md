# Fix desk for critical vulnerabilities in a multi-tenant form platform

A security engineer on a forms, documents and eSignature platform has four findings open. Each one is taken from triage to a fix that the engineering team reviews: the attack is run against the current code, the change is shown as a diff, and a merge gate decides whether it can go in. The scanner that should have caught it is tuned on the same page.

**Live demo:** https://form-platform-vuln-fix-desk-demo.tanglement.dev (two fictional tenants, no sign-in)

## What it shows

- **Triage.** Priority comes from severity, who can exploit it and what is at risk. Each finding has an owner, a due time, an interim mitigation and a fix.
- **The findings.** A submission read that ignores the tenant, SQL injection in search, an outbound webhook that reaches the cloud metadata address, and an eSignature callback anyone can forge.
- **Hands-on fix.** For each, a quick patch and a proposed fix. The quick patch looks reasonable and is still exploitable.
- **Review.** A change can be approved only if every attack is blocked, legitimate requests still work and the scanner has no blocking finding. The request text carries the impact, mitigation, evidence and diff.
- **Security tooling.** Turn rules on or off, move the blocking severity, and suppress a finding with a reason and an expiry of 90 days or less. A score on 12 hand-labelled snippets shows what each setting catches, misses and raises falsely.

## Guided path

1. Press **Work it** on VULN-104 and read the forged callbacks that succeed.
2. Press **Quick patch**, then **Approve**: the review is refused.
3. Press **Proposed fix**, enter a reviewer, **Approve**.
4. In **Security tooling**, add the SEC001 suppression for `esign` with a reason, then untick NET001 and watch the score.

## Run locally

```bash
cd projects/form-platform-vuln-fix-desk
./run.sh setup && ./run.sh test
./run.sh serve        # http://127.0.0.1:8080
```

## Technical details

- Python 3.11, FastAPI, SQLite in memory, one static page. No model calls and nothing stored between requests.
- `before/`, `quick/`, `after/`: three versions of each platform module. The diffs are generated from these files.
- `probes.py` runs attacks and legitimate requests; DNS and HTTP are fakes, so nothing leaves the process.
- `scanner.py` is a small AST scanner written for this demo, not a replacement for a commercial SAST tool. It has one known false alarm on the labelled set.
- API: `GET /api/queue`, `POST /api/evaluate`, `POST /api/review`, `POST /api/tooling`, `GET /health`.
