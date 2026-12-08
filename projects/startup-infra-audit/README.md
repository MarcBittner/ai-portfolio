# startup-infra-audit

[![CI](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml/badge.svg)](https://github.com/MarcBittner/ai-portfolio/actions/workflows/projects-ci.yml)

An infrastructure audit for a young company that runs on more than one cloud. It reads a small repo (Terraform for AWS, GCP and Azure, CI workflows, a Dockerfile, a Kubernetes manifest), ranks what to fix first, writes a tested fix for each problem, and has a language model explain each one in plain words. Every fix is re-scanned before it is accepted.

**Live:** https://startup-infra-audit.demo.tanglement.ai. All data is synthetic.

## Try it in three minutes

1. Press **Audit the sample repo**. Seven files load and 23 findings appear in five groups: security, reliability, cost, delivery speed and observability. The list is ordered by severity divided by effort, so the cheap critical fixes come first.
2. Open the first finding (the GCP firewall that lets the whole internet reach SSH). You see the exact lines. Press **Explain for a security questionnaire**: the model answers in two sentences, and a label says which model wrote it and whether it was a small fallback model.
3. Press **Apply the fix**. The file is rewritten, the whole repo is scanned again, and the readiness score moves. A fix is accepted only if its finding disappears and no new one appears.
4. Apply the **oversized staging instance** fix and the **uncached dependency install** fix. The panel shows the monthly bill change and CI minutes saved, using prices and run counts bundled in the code.
5. Open **Production database runs in one zone**. Fixing it makes the bill go up, and the panel says so: the audit shows the tradeoff instead of hiding it.
6. Open **Build pipes a download into a shell**. There is no safe automatic fix, so the button is disabled and the finding says to change it by hand.
7. Press **Show the patch** for one combined diff, or **Write the CEO brief** for a two-sentence summary of the top three. **Bring your files** audits a Dockerfile, workflow, Terraform file or Kubernetes manifest you paste.

## Why it is built this way

- Code finds, the model words. Rules, ranking, dollar and minute figures and patches are plain, tested functions. The model only phrases facts the code already has. Its reply is shown only if every number in it appears in those facts; otherwise a template is shown and the label says so.
- A fix has to prove itself. Applying one re-runs every rule on the patched files. A fix that leaves its finding in place, or creates another, is refused. The tests apply every fixable finding in turn to prove this holds across all rules.
- Honest about what it cannot fix. Findings with no safe automatic change say so instead of guessing.
- Cost and speed are findings too. A repo can be secure and still lose money or slow every pull request, so those sit beside the security rules.
- It runs with no model. If the gateway is missing, busy or offline, templates are shown and labelled. The tests never call a model.

## Run it

```bash
cd projects/startup-infra-audit
pip install -e ".[dev]"
uvicorn infraaudit.api:app --port 8040      # open http://127.0.0.1:8040
pytest -q
```

Set `LLM_GATEWAY_URL` to an OpenAI-compatible gateway to get model wording.

## Technical details

- **Rules** (`rules.py`, 22): Terraform (`SG-ADMIN-OPEN`, `S3-PUBLIC`, `IAM-WILDCARD`, `GCP-FW-OPEN`, `AZ-STORAGE`, `COST-OVERSIZED`, `COST-NO-TAG`, `DB-NO-BACKUP`, `DB-SINGLE-AZ`), GitHub Actions (`GHA-UNPINNED`, `GHA-PRT`, `GHA-SECRET-ECHO`, `GHA-PERMS`, `GHA-NO-CACHE`), Dockerfile (`DOCKER-ROOT`, `DOCKER-LATEST`, `DOCKER-CURL-SH`, `DOCKER-SECRET-ARG`), Kubernetes (`K8S-PRIVILEGED`, `K8S-NO-LIMITS`, `K8S-NO-PROBE`) and observability (`OBS-NO-ALERTS`). Files are matched by name; Terraform is read with a small brace-counting block parser, not a full HCL parser.
- **Fixes.** Each fixable finding carries a function from the file set to a new file set (line replace, line insert, line delete, or a new file for the burn-rate alert rules). The firewall fix uses Google's IAP range, the instance fix a bundled downsize table, and the pin fix a bundled table of synthetic commit ids: a real run would resolve those from the action's repository.
- **Verification** (`audit.py`): findings are fingerprinted by rule, file and facts (not line number). After a fix the count of the target fingerprint must drop and no fingerprint may increase.
- **Ranking.** Severity weight (critical 25, high 12, medium 6, low 2) divided by effort (1 to 3). Pillar score is 100 minus the weights of open findings; overall is the mean.
- **Numbers.** Dollar figures are hourly list prices times 730 hours. CI minutes assume 120 runs a week and a fixed minutes-per-run per package manager. Both are stated in the finding facts and are estimates.
- **Model path.** One call per explanation to `{LLM_GATEWAY_URL}/v1/chat/completions`, `max_tokens` 60, visitor id forwarded; a busy (429) reply is retried twice. The explanation requests for the sample repo and the CEO brief are in the gateway's pre-warm file.
- **Limits.** Session state is in memory (300 sessions, least recently used evicted); uploads are capped at 12 files and 200 KB. This audits text; it does not run Terraform, `kubectl` or a scanner against a live account.
- **Stack.** Python 3.11, FastAPI, one static page. One container, `$PORT`, `GET /health`, 192 MB.
