"""GitHub Actions pipeline templates and audit rules: OIDC, reusable workflows, environment-scoped roles, promote by digest."""

from __future__ import annotations

import re

REUSABLE_BUILD = """name: reusable container build
on:
  workflow_call:
    inputs:
      image:
        type: string
        required: true
    outputs:
      digest:
        value: ${{ jobs.build.outputs.digest }}
permissions:
  contents: read
  packages: write
  id-token: write
jobs:
  build:
    runs-on: ubuntu-latest
    outputs:
      digest: ${{ steps.push.outputs.digest }}
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.BUILD_ROLE_ARN }}
          aws-region: ${{ vars.AWS_REGION }}
      - id: push
        env:
          IMAGE: ${{ inputs.image }}
        run: |
          docker build -t "$IMAGE:$GITHUB_SHA" .
          docker push "$IMAGE:$GITHUB_SHA"
          echo "digest=$(docker inspect --format='{{index .RepoDigests 0}}' "$IMAGE:$GITHUB_SHA" | cut -d@ -f2)" >> "$GITHUB_OUTPUT"
"""

RELEASE = """name: release
on:
  push:
    branches: [main]
permissions:
  contents: read
  id-token: write
jobs:
  build:
    uses: ./.github/workflows/reusable-build.yml
    with:
      image: ghcr.io/platform/{service}
  deploy-dev:
    needs: build
    environment: development
    runs-on: ubuntu-latest
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.DEPLOY_ROLE_DEV }}
          aws-region: ${{ vars.AWS_REGION }}
      - run: ./scripts/deploy.sh --cluster claims-dev --service {service} --image "ghcr.io/platform/{service}@${{ needs.build.outputs.digest }}" --rollback-on-failure
  promote-staging:
    needs: [build, deploy-dev]
    environment: staging
    runs-on: ubuntu-latest
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.DEPLOY_ROLE_STAGING }}
          aws-region: ${{ vars.AWS_REGION }}
      - run: ./scripts/deploy.sh --cluster claims-staging --service {service} --image "ghcr.io/platform/{service}@${{ needs.build.outputs.digest }}" --rollback-on-failure
  promote-prod:
    needs: [build, promote-staging]
    environment: production
    # required reviewers: production
    runs-on: ubuntu-latest
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.DEPLOY_ROLE_PROD }}
          aws-region: ${{ vars.AWS_REGION }}
      - run: ./scripts/deploy.sh --cluster claims-prod --service {service} --image "ghcr.io/platform/{service}@${{ needs.build.outputs.digest }}" --rollback-on-failure
"""

WORKFLOWS: dict[str, dict] = {
    "oidc-digest-release": {
        "title": "OIDC build, then promote the same digest across dev, staging and production",
        "guided": True,
        "files": {"reusable-build.yml": REUSABLE_BUILD, "release.yml": RELEASE.replace("{service}", "claims-api")},
        "expect": {"verdict": "pass", "rules": []},
    },
    "static-keys-latest": {
        "title": "Legacy export: static AWS keys and a mutable latest tag",
        "guided": True,
        "files": {
            "release.yml": """name: deploy
on:
  push:
    branches: [main]
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}
          aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}
          aws-region: us-east-1
      - run: |
          docker build -t ghcr.io/platform/claims-api:latest .
          docker push ghcr.io/platform/claims-api:latest
          ./scripts/deploy.sh --cluster claims-prod --service claims-api --image ghcr.io/platform/claims-api:latest
"""
        },
        "expect": {"verdict": "block", "rules": ["static-keys", "oidc-missing", "mutable-tag", "no-reusable-workflow", "no-auto-rollback", "no-environment"]},
    },
    "shared-role-tag-promote": {
        "title": "OIDC is on, but one role deploys every environment and staging rebuilds the image",
        "guided": True,
        "files": {
            "release.yml": """name: release
on:
  push:
    branches: [main]
permissions:
  id-token: write
  contents: read
jobs:
  deploy-dev:
    environment: development
    runs-on: ubuntu-latest
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.DEPLOY_ROLE }}
          aws-region: ${{ vars.AWS_REGION }}
      - run: ./scripts/deploy.sh --cluster claims-dev --service claims-api --image ghcr.io/platform/claims-api:latest --rollback-on-failure
  promote-staging:
    environment: staging
    runs-on: ubuntu-latest
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.DEPLOY_ROLE }}
          aws-region: ${{ vars.AWS_REGION }}
      - run: ./scripts/deploy.sh --cluster claims-staging --service claims-api --image ghcr.io/platform/claims-api:latest --rollback-on-failure
  promote-prod:
    environment: production
    # required reviewers: production
    runs-on: ubuntu-latest
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.DEPLOY_ROLE }}
          aws-region: ${{ vars.AWS_REGION }}
      - run: ./scripts/deploy.sh --cluster claims-prod --service claims-api --image ghcr.io/platform/claims-api:latest --rollback-on-failure
"""
        },
        "expect": {"verdict": "block", "rules": ["shared-deploy-role", "mutable-tag", "no-reusable-workflow"]},
    },
    "prod-without-gates": {
        "title": "Reusable workflow and digest promotion, but production has no reviewer and no rollback",
        "guided": True,
        "files": {
            "release.yml": """name: release
on:
  push:
    branches: [main]
permissions:
  contents: read
  id-token: write
jobs:
  build:
    uses: ./.github/workflows/reusable-build.yml
    with:
      image: ghcr.io/platform/claims-api
  promote-prod:
    needs: build
    environment: production
    runs-on: ubuntu-latest
    steps:
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ vars.DEPLOY_ROLE_PROD }}
          aws-region: ${{ vars.AWS_REGION }}
      - run: ./scripts/deploy.sh --cluster claims-prod --service claims-api --image "ghcr.io/platform/claims-api@${{ needs.build.outputs.digest }}"
"""
        },
        "expect": {"verdict": "block", "rules": ["no-auto-rollback", "prod-unapproved"]},
    },
}
GUIDED = [k for k, v in WORKFLOWS.items() if v.get("guided")]

DEPLOY_ENVS = ("development", "staging", "production")


def _jobs(text: str) -> list[dict]:
    """Split a workflow into per-job blocks (samples use two-space top-level job keys)."""
    lines = text.splitlines()
    jobs: list[dict] = []
    in_jobs = False
    cur: dict | None = None
    for line in lines:
        if line.startswith("jobs:"):
            in_jobs = True
            continue
        if in_jobs and line and not line.startswith(" "):
            in_jobs = False
        if not in_jobs:
            continue
        m = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if m:
            cur = {"name": m.group(1), "lines": []}
            jobs.append(cur)
        elif cur is not None:
            cur["lines"].append(line)
    return jobs


def audit(name: str) -> dict:
    wf = WORKFLOWS[name]
    text = "\n".join(wf["files"].values())
    findings: list[dict] = []

    def add(severity: str, rule: str, text_: str) -> None:
        findings.append({"severity": severity, "rule": rule, "text": text_})

    if re.search(r"aws-access-key-id|AWS_ACCESS_KEY_ID|aws-secret-access-key|AWS_SECRET_ACCESS_KEY", text):
        add("block", "static-keys", "long-lived AWS access key in the workflow; use GitHub OIDC role assumption")
    has_oidc = bool(re.search(r"id-token:\s*write", text)) and "role-to-assume" in text
    if not has_oidc:
        add("block", "oidc-missing", "workflow does not request id-token: write and assume an IAM role through OIDC")
    jobs = _jobs("\n".join(wf["files"].get("release.yml", "").splitlines()))
    roles_by_env: dict[str, set[str]] = {}
    deploy_jobs = [j for j in jobs if any("deploy.sh" in ln for ln in j["lines"])]
    for j in deploy_jobs:
        body = "\n".join(j["lines"])
        env_m = re.search(r"^\s{4}environment:\s*(\S+)", body, re.M)
        env = env_m.group(1) if env_m else None
        role_m = re.search(r"role-to-assume:\s*(.+?)\s*$", body, re.M)
        role = role_m.group(1) if role_m else None
        if env is None:
            add("block", "no-environment", f"job {j['name']} deploys without a GitHub environment, so it has no environment-scoped role or approval")
        if role and env:
            roles_by_env.setdefault(role, set()).add(env)
        for ln in j["lines"]:
            if "deploy.sh" in ln:
                if "@sha256:" not in ln and "@${{" not in ln:
                    add("block", "mutable-tag", f"job {j['name']} deploys a mutable tag instead of an image digest")
                if "--rollback-on-failure" not in ln:
                    add("block", "no-auto-rollback", f"job {j['name']} has no automatic rollback on a failed deploy")
        if env == "production" and "required reviewers" not in body:
            add("block", "prod-unapproved", "production deploy job has no required reviewers marker on the GitHub environment")
    for role, envs in roles_by_env.items():
        if len(envs) > 1:
            add("block", "shared-deploy-role", f"one deploy role ({role}) is used for {', '.join(sorted(envs))}; use one role per environment")
    if "workflow_call" not in text and "uses: ./.github/workflows/" not in text:
        add("warn", "no-reusable-workflow", "build and deploy steps are inline; move the shared build into a reusable workflow_call workflow")
    if re.search(r"image:\s*[^\s]+:latest\b", text):
        add("warn", "latest-image", "an image is tagged latest; push an immutable tag or digest")
    # de-duplicate repeated (rule, job) findings while keeping order
    seen: set[tuple[str, str]] = set()
    unique = []
    for f in findings:
        key = (f["rule"], f["text"])
        if key not in seen:
            seen.add(key)
            unique.append(f)
    verdict = "block" if any(f["severity"] == "block" for f in unique) else ("needs_review" if unique else "pass")
    return {"workflow": name, "title": wf["title"], "files": wf["files"], "findings": unique, "verdict": verdict,
            "checks": {"oidc": has_oidc, "reusable": "workflow_call" in text or "uses: ./.github/workflows/" in text, "digest": "@sha256:" in text or "@${{" in text}}


def generate(service: str) -> dict:
    s = re.sub(r"[^a-z0-9-]", "-", service.strip().lower()) or "service"
    files = {"reusable-build.yml": REUSABLE_BUILD, "release.yml": RELEASE.replace("{service}", s)}
    return {"service": s, "files": files, "notes": [
        "build runs once in a reusable workflow_call workflow and returns the pushed image digest",
        "each deploy job assumes its own environment-scoped role through OIDC (no static keys)",
        "staging and production pull the same digest; production waits for required reviewers",
        "every deploy step uses --rollback-on-failure so a failed health check restores the previous task definition revision",
    ]}
