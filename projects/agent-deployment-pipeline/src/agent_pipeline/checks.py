"""24 deterministic checks in six gates. Each has a rule, a patch that fixes it, and a seeded-defect mutation."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import yaml

from .files import MODEL_ARN, OTHER_MODEL_ARN, REGISTRY_SOURCE, STUBS, WORKSPACES, action_sha
from .hcl import attr, blocks, line_of

Files = dict[str, str]
MAIN = "modules/agent_service/main.tf"
VARS = "modules/agent_service/variables.tf"
WF = ".github/workflows/deploy.yml"
AUTH = "app/auth.py"
AGENT = "app/agent.yaml"
ENV = "environments/{}/main.tf"
REQUIRED = [
    "README.md", "CODEOWNERS", "VERSION", "CHANGELOG.md", "docs/runbook.md", WF, MAIN, VARS, AUTH, AGENT,
]
GATES = [
    ("template", "Repository template"),
    ("module", "OpenTofu module"),
    ("ci", "CI pipeline"),
    ("auth", "JWT / OIDC auth"),
    ("runtime", "Agent runtime"),
    ("monitoring", "Monitoring"),
]
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
SAFE_ALGS = {"RS256", "RS384", "RS512", "ES256", "ES384", "ES512"}
ALARM_METRICS = {"5XXError", "Latency", "OutputTokenCount"}
WEIGHT = {"high": 12, "medium": 6, "low": 3}


@dataclass
class Check:
    id: str
    gate: str
    severity: str
    title: str
    rule: Callable[[Files], tuple[bool, str, list[str]]]
    fix: Callable[[Files, list[str]], Files]
    mutate: Callable[[Files], None]
    scoped: bool = False


def _q(v: str | None) -> str:
    return (v or "").strip().strip('"')


def _module(f: Files) -> list:
    return blocks(f.get(MAIN, ""), "resource")


def _res(f: Files, rtype: str) -> list:
    return [b for b in _module(f) if b.type == rtype]


def _ln(path: str, line: int) -> str:
    return f"{path}:{line}"


def _wf(f: Files) -> dict[str, Any]:
    try:
        d = yaml.safe_load(f.get(WF, "")) or {}
    except yaml.YAMLError:
        return {}
    return d if isinstance(d, dict) else {}


def _steps(f: Files):
    for jname, job in (_wf(f).get("jobs") or {}).items():
        for s in job.get("steps") or []:
            yield jname, s


def _sub(text: str, pat: str, rep: str, count: int = 0) -> str:
    return re.sub(pat, rep, text, count=count, flags=re.M)


def _drop_step(text: str, name: str) -> str:
    lines, out, skip = text.split("\n"), [], False
    for ln in lines:
        if re.match(r"^      - ", ln):
            skip = bool(re.match(rf"^      - (name|id): {re.escape(name)}\s*$", ln))
        elif skip and not re.match(r"^        ", ln):
            skip = False
        if not skip:
            out.append(ln)
    return "\n".join(out)


def _insert_before(text: str, pat: str, block: str) -> str:
    m = re.search(pat, text, re.M)
    return text[:m.start()] + block + text[m.start():] if m else text + block


def _set(f: Files, path: str, text: str) -> Files:
    return {**f, path: text}


def _env_files(f: Files) -> dict[str, str]:
    return {w: f[ENV.format(w)] for w in WORKSPACES if ENV.format(w) in f}


def _changelog_top(f: Files) -> str:
    m = re.search(r"^## (\S+)", f.get("CHANGELOG.md", ""), re.M)
    return m.group(1) if m else ""


# ---- template -------------------------------------------------------------------------------
def r_files(f):
    miss = [p for p in REQUIRED if p not in f]
    return not miss, f"{len(miss)} of {len(REQUIRED)} required template files missing: {', '.join(miss)}.", [
        f"missing {p}" for p in miss]


def x_files(f, scope):
    return {**f, **{p: STUBS[p] for p in REQUIRED if p not in f and p in STUBS}}


def m_files(f):
    f.pop("CODEOWNERS", None)


def r_version(f):
    v, top = f.get("VERSION", "").strip(), _changelog_top(f)
    ok = bool(SEMVER.match(v)) and v == top
    return ok, f"VERSION is '{v}' but the newest CHANGELOG entry is '{top}': a published module version must match its changelog.", [
        "VERSION:1", _ln("CHANGELOG.md", line_of(f.get("CHANGELOG.md", ""), "## "))]


def x_version(f, scope):
    return _set(f, "VERSION", _changelog_top(f) + "\n")


def m_version(f):
    f["VERSION"] = "1.5.0\n"


def r_runbook(f):
    t = f.get("docs/runbook.md", "").lower()
    miss = [h for h in ("on-call", "rollback", "approvals") if f"## {h}" not in t]
    return not miss, f"Runbook has no section for: {', '.join(miss)}.", ["docs/runbook.md:1"]


def x_runbook(f, scope):
    t = f.get("docs/runbook.md", "")
    for h, body in (("On-call", "Page the platform rota."), ("Rollback", "Re-run the previous signed digest."),
                    ("Approvals", "Production applies need a CODEOWNERS reviewer.")):
        if f"## {h.lower()}" not in t.lower():
            t += f"\n## {h}\n{body}\n"
    return _set(f, "docs/runbook.md", t)


def m_runbook(f):
    f["docs/runbook.md"] = "# Runbook: reference agent service\n\n## On-call\nPage the platform rota.\n"


# ---- module ---------------------------------------------------------------------------------
def r_pin(f):
    t = f.get(MAIN, "")
    prov = re.search(r"required_providers\s*\{(.*?)\n  \}", t, re.S)
    rv = re.search(r'required_version\s*=\s*"([^"]+)"', t)
    probs = []
    if not rv:
        probs.append("no required_version")
    if not prov or not re.search(r'version\s*=\s*"[^"]*\d', prov.group(1)):
        probs.append("provider has no version constraint")
    return not probs, "Module is not reproducible: " + "; ".join(probs) + ".", [_ln(MAIN, line_of(t, "required_providers"))]


def x_pin(f, scope):
    t = f[MAIN]
    if not re.search(r"required_version", t):
        t = 'terraform {\n  required_version = ">= 1.6.0"\n' + t.split("terraform {\n", 1)[-1]
    if not re.search(r'version\s*=\s*"~>', t):
        t = _sub(t, r'(source\s*=\s*"hashicorp/aws")', r'\1\n      version = "~> 5.60"', 1)
    return _set(f, MAIN, t)


def m_pin(f):
    f[MAIN] = _sub(f[MAIN], r'^\s*version\s*=\s*"~> 5\.60"\n', "", 1)


def r_vars(f):
    bad = [(b.name or b.type, b.line) for b in blocks(f.get(VARS, ""), "variable")
           if not attr(b.body, "description") or not attr(b.body, "type")]
    return not bad, f"{len(bad)} variable(s) lack a type or description: {', '.join(n for n, _ in bad)}.", [
        _ln(VARS, ln) for _, ln in bad]


def x_vars(f, scope):
    out = f[VARS]
    for b in blocks(out, "variable"):
        if not attr(b.body, "description"):
            out = out.replace(f'variable "{b.type}" {{', f'variable "{b.type}" {{\n  description = "{b.type}"', 1)
        if not attr(b.body, "type"):
            out = out.replace(f'variable "{b.type}" {{', f'variable "{b.type}" {{\n  type = string', 1)
    return _set(f, VARS, out)


def m_vars(f):
    f[VARS] = _sub(f[VARS], r'^  description = "The one Bedrock model[^\n]*\n', "", 1)


def r_kms(f):
    bad = [b for b in _res(f, "aws_kms_key") if attr(b.body, "enable_key_rotation") != "true"]
    return not bad, "KMS key rotation is off: the key never changes for the life of the data.", [
        _ln(MAIN, b.line) for b in bad]


def x_kms(f, scope):
    t = _sub(f[MAIN], r"enable_key_rotation\s*=\s*false", "enable_key_rotation = true")
    return _set(f, MAIN, t)


def m_kms(f):
    f[MAIN] = _sub(f[MAIN], r"enable_key_rotation(\s*)=\s*true", r"enable_key_rotation\1= false", 1)


def r_s3(f):
    probs, ev = [], []
    pab = {attr(b.body, "bucket"): b for b in _res(f, "aws_s3_bucket_public_access_block")}
    sse = {attr(b.body, "bucket"): b for b in _res(f, "aws_s3_bucket_server_side_encryption_configuration")}
    for b in _res(f, "aws_s3_bucket"):
        ref = f"aws_s3_bucket.{b.name}.id"
        p, s = pab.get(ref), sse.get(ref)
        flags = ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")
        if not p or any(attr(p.body, k) != "true" for k in flags):
            probs.append(f"bucket '{b.name}' can be made public")
            ev.append(_ln(MAIN, (p or b).line))
        if not s or "aws:kms" not in s.body:
            probs.append(f"bucket '{b.name}' is not encrypted with a KMS key")
            ev.append(_ln(MAIN, b.line))
    return not probs, "; ".join(probs).capitalize() + ".", ev


_SSE = '''
resource "aws_s3_bucket_server_side_encryption_configuration" "docs" {
  bucket = aws_s3_bucket.docs.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.agent.arn
    }
  }
}
'''


def x_s3(f, scope):
    t = f[MAIN]
    t = re.sub(r"(block_public_acls|block_public_policy|ignore_public_acls|restrict_public_buckets)(\s*)=\s*false",
               r"\1\2= true", t)
    if not _res({MAIN: t}, "aws_s3_bucket_server_side_encryption_configuration"):
        t = _insert_before(t, r'^resource "aws_iam_role" "runtime"', _SSE.lstrip("\n") + "\n")
    return _set(f, MAIN, t)


def m_s3(f):
    f[MAIN] = _sub(f[MAIN], r"(block_public_policy\s*)=\s*true", r"\1= false", 1)


def r_ecr(f):
    probs, ev = [], []
    for b in _res(f, "aws_ecr_repository"):
        if _q(attr(b.body, "image_tag_mutability")) != "IMMUTABLE":
            probs.append("tags are mutable, so a signed digest can be re-pointed")
            ev.append(_ln(MAIN, b.line))
        if attr(b.body, "scan_on_push") != "true":
            probs.append("images are not scanned on push")
            ev.append(_ln(MAIN, b.line))
    return not probs, "ECR repository: " + "; ".join(probs) + ".", ev


def x_ecr(f, scope):
    t = _sub(f[MAIN], r'image_tag_mutability(\s*)=\s*"MUTABLE"', r'image_tag_mutability\1= "IMMUTABLE"')
    t = _sub(t, r"scan_on_push(\s*)=\s*false", r"scan_on_push\1= true")
    return _set(f, MAIN, t)


def m_ecr(f):
    f[MAIN] = _sub(f[MAIN], r'"IMMUTABLE"', '"MUTABLE"', 1)


_WILD = re.compile(r'"(\*|[A-Za-z0-9-]+:\*)"')


def r_iam(f):
    hits = []
    for b in _res(f, "aws_iam_role_policy"):
        for m in _WILD.finditer(b.body):
            hits.append((m.group(1), _ln(MAIN, b.line + b.body.count("\n", 0, m.start()))))
    return not hits, f"Runtime role policy has {len(hits)} wildcard(s) ({', '.join(sorted({h for h, _ in hits}))}): the agent could call any model or touch any resource.", [
        e for _, e in hits]


def x_iam(f, scope):
    t = f[MAIN]
    t = _sub(t, r'"bedrock:\*"', '"bedrock:InvokeModel"')
    t = _sub(t, r'(Action\s*=\s*\["bedrock:InvokeModel"\],\s*Resource\s*=\s*)\["\*"\]', r"\1[var.model_arn]")
    t = _sub(t, r'"s3:\*"', '"s3:GetObject"')
    t = _sub(t, r'(Action\s*=\s*\["s3:GetObject"\],\s*Resource\s*=\s*)\["\*"\]', r'\1["${aws_s3_bucket.docs.arn}/*"]')
    return _set(f, MAIN, t)


def m_iam(f):
    f[MAIN] = _sub(f[MAIN], r'Action = \["bedrock:InvokeModel"\], Resource = \[var\.model_arn\]',
                   'Action = ["bedrock:*"], Resource = ["*"]', 1)


def r_logs(f):
    bad = []
    for b in _res(f, "aws_cloudwatch_log_group"):
        ret = attr(b.body, "retention_in_days")
        if not (ret and ret.isdigit() and 1 <= int(ret) <= 365) or not attr(b.body, "kms_key_id"):
            bad.append(b)
    return not bad, "Log group keeps logs forever or unencrypted; agent prompts and tool output end up there.", [
        _ln(MAIN, b.line) for b in bad]


def x_logs(f, scope):
    t = f[MAIN]
    if not re.search(r"retention_in_days", t):
        t = _sub(t, r'(resource "aws_cloudwatch_log_group" "agent" \{\n  name\s*=[^\n]*\n)', r"\1  retention_in_days = 30\n")
    return _set(f, MAIN, t)


def m_logs(f):
    f[MAIN] = _sub(f[MAIN], r"^  retention_in_days\s*=\s*30\n", "", 1)


def unpinned(f: Files) -> list[str]:
    bad = []
    for ws, t in _env_files(f).items():
        mb = blocks(t, "module")
        if mb:
            src, ver = _q(attr(mb[0].body, "source")), _q(attr(mb[0].body, "version"))
            if src.startswith((".", "/")) or "ref=" in src or not SEMVER.match(ver):
                bad.append(ws)
    return bad


def r_consume(f):
    bad = unpinned(f)
    ev = [_ln(ENV.format(ws), blocks(f[ENV.format(ws)], "module")[0].line) for ws in bad]
    total = len(_env_files(f))
    return not bad, (f"{len(bad)} of {total} workspaces consume the module from a local path or without an exact "
                     f"registry version ({', '.join(bad)}): a change to the module reaches them unreviewed."), ev


def x_consume(f, scope):
    out, ver = dict(f), f.get("VERSION", "").strip() or "1.4.2"
    for ws in scope or unpinned(f):
        p = ENV.format(ws)
        if p not in f:
            continue
        t = re.sub(r'source\s*=\s*"[^"]*"', f'source  = "{REGISTRY_SOURCE}"', f[p], count=1)
        t = re.sub(r'^\s*version\s*=\s*"[^"]*"\n', "", t, flags=re.M)
        t = t.replace(f'source  = "{REGISTRY_SOURCE}"', f'source  = "{REGISTRY_SOURCE}"\n  version = "{ver}"', 1)
        out[p] = t
    return out


def m_consume(f):
    for ws in WORKSPACES:
        p = ENV.format(ws)
        t = re.sub(r'source(\s*)=\s*"[^"]*"', 'source\\1= "../../modules/agent_service"', f[p], count=1)
        f[p] = re.sub(r'^\s*version\s*=\s*"[^"]*"\n', "", t, flags=re.M)


# ---- ci -------------------------------------------------------------------------------------
def r_oidc(f):
    t, probs = f.get(WF, ""), []
    perms = _wf(f).get("permissions")
    if re.search(r"AWS_(ACCESS_KEY_ID|SECRET_ACCESS_KEY)", t):
        probs.append("long-lived AWS keys are read from repository secrets")
    if not (perms == "write-all" or (isinstance(perms, dict) and perms.get("id-token") == "write")):
        probs.append("no id-token: write permission, so the job cannot get an OIDC token")
    cfg = [s for _, s in _steps(f) if str(s.get("uses", "")).startswith("aws-actions/configure-aws-credentials")]
    if not any("role-to-assume" in (s.get("with") or {}) for s in cfg):
        probs.append("no role-to-assume on the AWS credentials step")
    ln = line_of(t, re.compile(r"AWS_ACCESS_KEY_ID|configure-aws-credentials"))
    return not probs, "CI does not use OIDC: " + "; ".join(probs) + ".", [_ln(WF, ln)]


def x_oidc(f, scope):
    t = f[WF]
    t = _sub(t, r"^( +)aws-access-key-id:.*\n +aws-secret-access-key:.*\n", r"\1role-to-assume: ${{ vars.AWS_DEPLOY_ROLE_ARN }}\n")
    if "id-token" not in t:
        t = _sub(t, r"^(  contents: read\n)", r"\1  id-token: write\n", 1)
    return _set(f, WF, t)


def m_oidc(f):
    t = _sub(f[WF], r"^( +)role-to-assume:.*\n",
             r"\1aws-access-key-id: ${{ secrets.AWS_ACCESS_KEY_ID }}\n\1aws-secret-access-key: ${{ secrets.AWS_SECRET_ACCESS_KEY }}\n")
    f[WF] = _sub(t, r"^  id-token: write\n", "")


def r_perms(f):
    p = _wf(f).get("permissions")
    ok = isinstance(p, dict) and p.get("contents") != "write"
    why = "permissions: write-all gives every job write access to the repo" if p == "write-all" else (
        "no top-level permissions block, so jobs get the repository default")
    return ok, f"Workflow token is over-scoped: {why}.", [_ln(WF, line_of(f.get(WF, ""), "permissions"))]


def x_perms(f, scope):
    t = _sub(f[WF], r"^permissions:.*\n(  .*\n)*", "permissions:\n  contents: read\n  id-token: write\n", 1)
    return _set(f, WF, t)


def m_perms(f):
    f[WF] = _sub(f[WF], r"^permissions:\n(  .*\n)+", "permissions: write-all\n", 1)


def _third_party(f):
    out = []
    for _, s in _steps(f):
        u = str(s.get("uses", ""))
        if "@" in u and not u.startswith("./"):
            out.append(u)
    return out


def r_pin_actions(f):
    us = _third_party(f)
    bad = [u for u in us if not re.fullmatch(r"[0-9a-f]{40}", u.split("@", 1)[1].split()[0])]
    return not bad, f"{len(bad)} of {len(us)} action references use a movable tag, not a commit SHA: {', '.join(sorted({u.split('@')[0] for u in bad}))}.", [
        _ln(WF, line_of(f.get(WF, ""), u)) for u in bad[:4]]


def x_pin_actions(f, scope):
    def rep(m):
        a, ref = m.group(1), m.group(2)
        return m.group(0) if re.fullmatch(r"[0-9a-f]{40}", ref) else f"{a}@{action_sha(a)}  # {ref}"
    return _set(f, WF, re.sub(r"(?<=uses: )([\w./-]+)@(\S+)(?=\s*$)", rep, f[WF], flags=re.M))


def m_pin_actions(f):
    f[WF] = re.sub(r"(uses: [\w./-]+)@[0-9a-f]{40}", r"\1@v4", f[WF])


def r_sign(f):
    order = [(j, s) for j, s in _steps(f)]
    push = next((i for i, (_, s) in enumerate(order) if "docker push" in str(s.get("run", ""))), None)
    sign = next((i for i, (_, s) in enumerate(order) if "cosign sign" in str(s.get("run", ""))), None)
    ok = push is not None and sign is not None and sign > push
    return ok, "Images are pushed to ECR but never signed, so nothing proves what was deployed came from this pipeline.", [
        _ln(WF, line_of(f.get(WF, ""), "docker push"))]


_SIGN = '''      - name: sign
        run: cosign sign --yes "$REGISTRY/$IMAGE_REPO@${{ steps.push.outputs.digest }}"
'''


def x_sign(f, scope):
    return _set(f, WF, _insert_before(f[WF], r"^  plan:", _SIGN))


def m_sign(f):
    f[WF] = _drop_step(f[WF], "sign")


def r_scan(f):
    ok = any(re.search(r"trivy|checkov|tfsec|conftest", str(s.get("uses", "")) + str(s.get("run", "")))
             for _, s in _steps(f))
    return ok, "No policy or vulnerability scan step (Checkov, tfsec, Trivy or OPA) runs before apply.", [
        _ln(WF, line_of(f.get(WF, ""), "- id: push"))]


_SCAN = f'''      - name: scan
        uses: aquasecurity/trivy-action@{action_sha("aquasecurity/trivy-action")}
        with:
          scan-type: config
          scan-ref: modules
'''


def x_scan(f, scope):
    return _set(f, WF, _insert_before(f[WF], r"^      - id: push", _SCAN))


def m_scan(f):
    f[WF] = _drop_step(f[WF], "scan")


def r_approval(f):
    jobs, probs = _wf(f).get("jobs") or {}, []
    ap = next((j for j in jobs.values() if any("tofu apply" in str(s.get("run", "")) for s in j.get("steps") or [])), None)
    if ap is None:
        return False, "No job applies the plan.", [_ln(WF, 1)]
    if not ap.get("environment"):
        probs.append("the apply job has no protected environment, so nothing waits for a human")
    if "plan" not in (ap.get("needs") if isinstance(ap.get("needs"), list) else [ap.get("needs")]):
        probs.append("apply does not depend on the plan job")
    if "refs/heads/main" not in str(ap.get("if", "")):
        probs.append("apply is not limited to main")
    return not probs, "Approval workflow is open: " + "; ".join(probs) + ".", [_ln(WF, line_of(f.get(WF, ""), "tofu apply"))]


def x_approval(f, scope):
    t = f[WF]
    if "environment:" not in t:
        t = _sub(t, r"^(    if: github.ref == 'refs/heads/main'\n)", r"\1    environment: production\n", 1)
    return _set(f, WF, t)


def m_approval(f):
    f[WF] = _sub(f[WF], r"^    environment: production\n", "", 1)


# ---- auth -----------------------------------------------------------------------------------
def _decode(f):
    m = re.search(r"jwt\.decode\((.*?)\n    \)", f.get(AUTH, ""), re.S)
    return m.group(1) if m else ""


def r_verify(f):
    d = _decode(f)
    off = re.search(r"verify_(signature|exp|aud)[\"']?\s*[:=]\s*False", d)
    return bool(d) and not off, "Token signature or claim verification is switched off: any forged token is accepted.", [
        _ln(AUTH, line_of(f.get(AUTH, ""), re.compile(r"verify_\w+")))]


def x_verify(f, scope):
    t = re.sub(r'options=\{[^}]*"verify_(signature|exp|aud)":\s*False[^}]*\}', 'options={"require": ["exp", "iat", "sub"]}', f[AUTH])
    return _set(f, AUTH, t)


def m_verify(f):
    f[AUTH] = re.sub(r'options=\{"require": \[[^\]]*\]\}', 'options={"verify_signature": False}', f[AUTH])


def _algs(f) -> list[str] | None:
    m = re.search(r"algorithms=\[([^\]]*)\]", _decode(f))
    return None if not m else [a.strip().strip("\"'") for a in m.group(1).split(",") if a.strip()]


def r_alg(f):
    a = _algs(f)
    bad = None if a is None else [x for x in a if x not in SAFE_ALGS]
    ok = a is not None and not bad
    why = "no algorithms allowlist" if a is None else f"allowlist includes {', '.join(bad)}"
    return ok, f"JWT algorithm allowlist is unsafe: {why}; Okta signs with RS256 only, anything else is an algorithm-confusion path.", [
        _ln(AUTH, line_of(f.get(AUTH, ""), "algorithms"))]


def x_alg(f, scope):
    return _set(f, AUTH, re.sub(r"algorithms=\[[^\]]*\]", 'algorithms=["RS256"]', f[AUTH]))


def m_alg(f):
    f[AUTH] = f[AUTH].replace('algorithms=["RS256"]', 'algorithms=["RS256", "HS256"]')


def r_claims(f):
    d, probs = _decode(f), []
    if "audience=" not in d:
        probs.append("audience not checked")
    if "issuer=" not in d:
        probs.append("issuer not checked")
    lw = re.search(r"leeway=(\d+)", d)
    if lw and int(lw.group(1)) > 60:
        probs.append(f"clock leeway {lw.group(1)} s is over 60 s")
    return not probs, "JWT claims policy is incomplete: " + "; ".join(probs) + ".", [_ln(AUTH, line_of(f.get(AUTH, ""), "jwt.decode"))]


def x_claims(f, scope):
    t = f[AUTH]
    if "audience=" not in _decode(f):
        t = t.replace("        algorithms=", "        audience=AUDIENCE,\n        algorithms=", 1)
    if "issuer=" not in _decode({AUTH: t}):
        t = t.replace("        leeway=", "        issuer=ISSUER,\n        leeway=", 1)
    return _set(f, AUTH, re.sub(r"leeway=\d+", "leeway=30", t))


def m_claims(f):
    f[AUTH] = f[AUTH].replace("        audience=AUDIENCE,\n", "", 1)


# ---- runtime / monitoring -------------------------------------------------------------------
def _agent(f) -> dict[str, Any]:
    try:
        d = yaml.safe_load(f.get(AGENT, "")) or {}
    except yaml.YAMLError:
        return {}
    return d if isinstance(d, dict) else {}


def r_digest(f):
    img = str(_agent(f).get("image", ""))
    return bool(re.search(r"@sha256:[0-9a-f]{64}$", img)), f"Agent image '{img.split('/')[-1]}' is referenced by tag, not digest: the runtime can start an image that was never signed.", [
        _ln(AGENT, line_of(f.get(AGENT, ""), "image:"))]


def x_digest(f, scope):
    from .files import DIGEST
    return _set(f, AGENT, re.sub(r"^image: (\S+?)(:[\w.-]+)?$", rf"image: \1@{DIGEST}", f[AGENT], flags=re.M))


def m_digest(f):
    f[AGENT] = re.sub(r"@sha256:[0-9a-f]{64}", ":latest", f[AGENT])


def r_guard(f):
    g = _agent(f).get("guardrail") or {}
    ok = bool(g.get("id")) and str(g.get("version", "")).upper() not in ("", "DRAFT")
    return ok, "No versioned Bedrock guardrail is attached to the agent runtime.", [_ln(AGENT, 1)]


def x_guard(f, scope):
    t = f[AGENT]
    if "guardrail:" not in t:
        t = _sub(t, r"^(model_arn: .*\n)", r'\1guardrail:\n  id: gr-0a1b2c3d4e\n  version: "3"\n', 1)
    return _set(f, AGENT, t)


def m_guard(f):
    f[AGENT] = _sub(f[AGENT], r"^guardrail:\n(  .*\n)+", "", 1)


def r_scope(f):
    want = str(_agent(f).get("model_arn", ""))
    prod = blocks(f.get(ENV.format("prod"), ""), "module")
    have = _q(attr(prod[0].body, "model_arn")) if prod else ""
    return want == have, f"Manifest asks for {want.split('/')[-1]} but the production role is only allowed {have.split('/')[-1]}: the agent would be denied at runtime.", [
        _ln(AGENT, line_of(f.get(AGENT, ""), "model_arn")), _ln(ENV.format("prod"), 1)]


def x_scope(f, scope):
    prod = blocks(f.get(ENV.format("prod"), ""), "module")
    have = _q(attr(prod[0].body, "model_arn")) if prod else MODEL_ARN
    return _set(f, AGENT, _sub(f[AGENT], r"^model_arn: .*$", f"model_arn: {have}", 1))


def m_scope(f):
    f[AGENT] = _sub(f[AGENT], r"^model_arn: .*$", f"model_arn: {OTHER_MODEL_ARN}", 1)


def r_alarms(f):
    have = {}
    for b in _res(f, "aws_cloudwatch_metric_alarm"):
        if attr(b.body, "alarm_actions"):
            have[_q(attr(b.body, "metric_name"))] = b.line
    miss = sorted(ALARM_METRICS - set(have))
    return not miss, f"{len(miss)} of 3 required alarms missing or without an action: {', '.join(miss)}.", [
        _ln(MAIN, line_of(f.get(MAIN, ""), "aws_cloudwatch_metric_alarm"))]


_ALARM = '''
resource "aws_cloudwatch_metric_alarm" "{name}" {{
  alarm_name    = "${{var.name}}-{label}"
  metric_name   = "{metric}"
  alarm_actions = [var.alarm_topic_arn]
}}
'''


def x_alarms(f, scope):
    t = f[MAIN]
    have = {_q(attr(b.body, "metric_name")) for b in _res(f, "aws_cloudwatch_metric_alarm") if attr(b.body, "alarm_actions")}
    for metric, name, label in (("5XXError", "errors", "5xx"), ("Latency", "latency", "latency"),
                                ("OutputTokenCount", "tokens", "output-tokens")):
        if metric not in have:
            t = _sub(t, rf'resource "aws_cloudwatch_metric_alarm" "{name}" \{{(.*?)\n\}}\n', "", 1) if f'"{name}"' in t else t
            t = t.rstrip("\n") + "\n" + _ALARM.format(name=name, label=label, metric=metric)
    return _set(f, MAIN, t)


def m_alarms(f):
    f[MAIN] = re.sub(r'\nresource "aws_cloudwatch_metric_alarm" "tokens" \{.*?\n\}\n', "", f[MAIN], flags=re.S)


CHECKS: list[Check] = [
    Check("TPL-FILES", "template", "low", "Template files complete", r_files, x_files, m_files),
    Check("TPL-VERSION", "template", "low", "Module version matches changelog", r_version, x_version, m_version),
    Check("TPL-RUNBOOK", "template", "low", "Runbook covers on-call, rollback, approvals", r_runbook, x_runbook, m_runbook),
    Check("MOD-PIN", "module", "medium", "Providers and tool version pinned", r_pin, x_pin, m_pin),
    Check("MOD-VARS", "module", "low", "Variables typed and described", r_vars, x_vars, m_vars),
    Check("MOD-KMS", "module", "medium", "KMS key rotation on", r_kms, x_kms, m_kms),
    Check("MOD-S3", "module", "high", "S3 bucket private and KMS-encrypted", r_s3, x_s3, m_s3),
    Check("MOD-ECR", "module", "medium", "ECR immutable tags and scan on push", r_ecr, x_ecr, m_ecr),
    Check("MOD-IAM", "module", "high", "Runtime role has no wildcards", r_iam, x_iam, m_iam),
    Check("MOD-LOGS", "module", "low", "Log retention set and encrypted", r_logs, x_logs, m_logs),
    Check("MOD-CONSUME", "module", "medium", "Workspaces consume a pinned registry version", r_consume, x_consume, m_consume, True),
    Check("CI-OIDC", "ci", "high", "CI assumes the AWS role through OIDC", r_oidc, x_oidc, m_oidc),
    Check("CI-PERMS", "ci", "medium", "Workflow token least privilege", r_perms, x_perms, m_perms),
    Check("CI-PIN", "ci", "medium", "Actions pinned to commit SHAs", r_pin_actions, x_pin_actions, m_pin_actions),
    Check("CI-SIGN", "ci", "medium", "Image signed after push", r_sign, x_sign, m_sign),
    Check("CI-SCAN", "ci", "medium", "Policy scan before apply", r_scan, x_scan, m_scan),
    Check("CI-APPROVAL", "ci", "high", "Apply waits for an approval", r_approval, x_approval, m_approval),
    Check("AUTH-VERIFY", "auth", "high", "JWT verification enabled", r_verify, x_verify, m_verify),
    Check("AUTH-ALG", "auth", "high", "JWT algorithm allowlist", r_alg, x_alg, m_alg),
    Check("AUTH-CLAIMS", "auth", "medium", "Issuer, audience and leeway checked", r_claims, x_claims, m_claims),
    Check("RT-DIGEST", "runtime", "medium", "Agent image pinned by digest", r_digest, x_digest, m_digest),
    Check("RT-GUARDRAIL", "runtime", "medium", "Versioned guardrail attached", r_guard, x_guard, m_guard),
    Check("RT-SCOPE", "runtime", "medium", "Manifest model matches the role's model", r_scope, x_scope, m_scope),
    Check("MON-ALARMS", "monitoring", "medium", "5xx, latency and token alarms", r_alarms, x_alarms, m_alarms),
]
BY_ID = {c.id: c for c in CHECKS}


def assess(f: Files) -> dict[str, Any]:
    findings, passed = [], []
    for c in CHECKS:
        ok, cause, ev = c.rule(f)
        (passed if ok else findings).append(
            {"check": c.id, "gate": c.gate, "severity": c.severity, "title": c.title,
             **({} if ok else {"cause": cause, "evidence": list(dict.fromkeys(ev))[:4]})})
    score = max(0, 100 - sum(WEIGHT[x["severity"]] for x in findings))
    gates = []
    for gid, gname in GATES:
        bad = [x["check"] for x in findings if x["gate"] == gid]
        total = sum(1 for c in CHECKS if c.gate == gid)
        gates.append({"id": gid, "name": gname, "total": total, "failed": len(bad), "failing": bad})
    return {"score": score, "findings": findings, "passed": [p["check"] for p in passed], "gates": gates,
            "deploy_ready": not findings}
