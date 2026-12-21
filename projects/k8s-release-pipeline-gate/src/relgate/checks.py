import re
from dataclasses import asdict, dataclass


@dataclass
class Finding:
    artifact: str
    rule: str
    severity: str
    line: int
    message: str
    fix: str


def _f(artifact, rule, sev, line, msg, fix):
    return Finding(artifact, rule, sev, line, msg, fix)


SECRET = re.compile(r"""(?i)\b(\w*(token|password|secret|api_key))\b\s*[:=]\s*["']?([A-Za-z0-9_\-/+]{16,})["']?\s*$""")


def _secrets(artifact, lines, rule):
    out = []
    for i, ln in enumerate(lines, 1):
        m = SECRET.search(ln)
        if m and "$" not in ln and "var." not in ln:
            out.append(_f(artifact, rule, "error", i, f"literal credential in {m.group(1)}", "read it from a masked CI variable or Vault, never from the file"))
    return out


def _jobs(lines):
    jobs, cur = {}, None
    for i, ln in enumerate(lines, 1):
        m = re.match(r"^([A-Za-z0-9_.-]+):\s*$", ln)
        if m and not ln.startswith((" ", "#")):
            cur = (m.group(1), i)
            jobs[cur] = []
        elif cur is not None:
            jobs[cur].append((i, ln))
    return jobs


def check_ci(src: str) -> list[Finding]:
    lines = src.splitlines()
    out = _secrets("gitlab-ci", lines, "CI003")
    for i, ln in enumerate(lines, 1):
        if re.match(r"\s*image:\s*\S+:latest\s*$", ln) or re.match(r"\s*image:\s*[\w./-]+\s*$", ln):
            out.append(_f("gitlab-ci", "CI001", "error", i, "job image is untagged or :latest, so the same pipeline can run different tooling tomorrow", "pin the tag or digest"))
        if re.search(r"docker push\b.*:latest", ln):
            out.append(_f("gitlab-ci", "CI005", "error", i, "pushes :latest to the registry, so a rollback has nothing to roll back to", "tag with $CI_COMMIT_SHORT_SHA"))
        if "terraform apply" in ln and "-auto-approve" in ln and "tfplan" not in ln:
            out.append(_f("gitlab-ci", "CI007", "error", i, "terraform apply with no saved plan applies whatever the state looks like at that moment", "apply the reviewed plan file: terraform apply tfplan"))
    has_check = any(re.search(r"helm (template|lint|diff)", ln) for ln in lines)
    for (name, start), body in _jobs(lines).items():
        text = "\n".join(ln for _, ln in body)
        if "helm upgrade" in text:
            at = next(i for i, ln in body if "helm upgrade" in ln)
            if "--atomic" not in text:
                out.append(_f("gitlab-ci", "CI004", "error", at, f"job {name}: helm upgrade without --atomic leaves a half-rolled release on failure", "add --atomic --timeout 5m"))
            prod = re.search(r"production|prod\b", name + text)
            if prod and not re.search(r"when:\s*manual", text):
                out.append(_f("gitlab-ci", "CI002", "error", start, f"job {name}: production deploy runs with no manual gate", "add when: manual and a protected environment"))
            if not has_check:
                out.append(_f("gitlab-ci", "CI006", "warn", start, "no helm lint, template or diff step before any deploy", "render and diff the chart in a review job on merge requests"))
                has_check = True
    return out


def _yaml_block(lines, key):
    for i, ln in enumerate(lines):
        if re.match(rf"^{key}:", ln):
            j = i + 1
            while j < len(lines) and (lines[j].startswith((" ", "#")) or not lines[j].strip()):
                j += 1
            return i + 1, "\n".join(lines[i:j])
    return None, ""


def check_values(src: str) -> list[Finding]:
    lines = src.splitlines()
    out = []
    ln, img = _yaml_block(lines, "image")
    m = re.search(r"tag:\s*\"?([^\s\"#]*)", img)
    if ln is None or m is None or m.group(1) in ("", "latest"):
        out.append(_f("helm-values", "HV001", "error", ln or 1, "image tag is empty or latest, so a pod restart can pull a different build", "pin the image tag the pipeline pushed"))
    ln, res = _yaml_block(lines, "resources")
    if "limits" not in res or "requests" not in res:
        out.append(_f("helm-values", "HV002", "error", ln or 1, "no resource requests and limits: one runaway pod can starve its node", "set cpu and memory requests and limits"))
    probes = {p for p in ("readinessProbe", "livenessProbe") if p in src}
    if len(probes) < 2:
        out.append(_f("helm-values", "HV003", "error", 1, "readiness or liveness probe missing: traffic reaches pods that are not ready", "define both probes"))
    m = re.search(r"^replicaCount:\s*(\d+)", src, re.M)
    if m and int(m.group(1)) < 2:
        out.append(_f("helm-values", "HV004", "warn", src[: m.start()].count("\n") + 1, "a single replica is a single point of failure during every node upgrade", "run at least two replicas"))
    if not re.search(r"podDisruptionBudget:\s*\n\s+(enabled:\s*true|minAvailable)", src):
        out.append(_f("helm-values", "HV005", "warn", 1, "no PodDisruptionBudget: a node drain can take every replica at once", "enable podDisruptionBudget with minAvailable"))
    if "runAsNonRoot: true" not in src:
        out.append(_f("helm-values", "HV006", "error", 1, "containers may run as root", "set securityContext.runAsNonRoot: true"))
    out += _secrets("helm-values", lines, "HV007")
    return out


def _blocks(lines, kind):
    out = []
    for i, ln in enumerate(lines, 1):
        m = re.match(rf'^{kind}\s+"([^"]+)"(?:\s+"([^"]+)")?\s*\{{', ln)
        if m:
            depth, j = 0, i - 1
            while j < len(lines):
                depth += lines[j].count("{") - lines[j].count("}")
                j += 1
                if depth == 0:
                    break
            out.append((m.group(1), m.group(2), i, "\n".join(lines[i - 1 : j])))
    return out


def _top_block(lines, start):
    depth, out = 0, []
    for ln in lines[start - 1 :]:
        out.append(ln)
        depth += ln.count("{") - ln.count("}")
        if depth <= 0:
            break
    return "\n".join(out)


def check_terraform(src: str) -> list[Finding]:
    lines = src.splitlines()
    out = _secrets("terraform", lines, "TF003")
    for line_no, ln in enumerate(lines, 1):
        if re.search(r"cidr_blocks\s*=\s*\[\s*\"0\.0\.0\.0/0\"", ln) or re.search(r"source_addresses\s*=\s*\[\s*\"0\.0\.0\.0/0\"", ln):
            ctx = "\n".join(lines[max(0, line_no - 6) : line_no + 2])
            if re.search(r"port_range\s*=\s*\"22\"|from_port\s*=\s*22|port_range\s*=\s*\"1-65535\"", ctx):
                out.append(_f("terraform", "TF007", "error", line_no, "SSH open to the whole internet", "restrict to the bastion or VPN range"))
    start = next((i for i, ln in enumerate(lines, 1) if re.match(r"^terraform\s*\{", ln)), 1)
    body = _top_block(lines, start)
    if "backend" not in body:
        out.append(_f("terraform", "TF002", "error", start, "no remote backend: state lives on one laptop and two applies can race", "use a locked remote backend, for example an S3 bucket with a lock table"))
    for prov in ("digitalocean", "aws", "cloudflare"):
        mm = re.search(rf"{prov}\s*=\s*\{{([^}}]*)\}}", body)
        if mm and "version" not in mm.group(1):
            out.append(_f("terraform", "TF001", "error", body[: mm.start()].count("\n") + start, f"provider {prov} has no version constraint", 'add version = "~> x.y"'))
    for rtype, name, line_no, blk in _blocks(lines, "resource"):
        if rtype == "digitalocean_kubernetes_cluster":
            if "auto_upgrade" not in blk or re.search(r"auto_upgrade\s*=\s*false", blk):
                out.append(_f("terraform", "TF004", "error", line_no, f"{name}: cluster auto_upgrade is off, so upgrades wait for a person to remember", "set auto_upgrade = true and a maintenance_policy window"))
            if "auto_scale" not in blk:
                out.append(_f("terraform", "TF006", "warn", line_no, f"{name}: node pool has no autoscaling, capacity is fixed at the number someone guessed", "set auto_scale with min_nodes and max_nodes"))
        if rtype == "aws_s3_bucket" and re.search(r"acl\s*=\s*\"public-read", blk):
            out.append(_f("terraform", "TF005", "error", line_no, f"{name}: bucket is publicly readable", "make it private and serve it through Cloudflare"))
    return sorted(out, key=lambda f: f.line)


CHECKS = {"gitlab-ci": check_ci, "helm-values": check_values, "terraform": check_terraform}


def review(ci: str, values: str, tf: str) -> dict:
    findings = check_ci(ci) + check_values(values) + check_terraform(tf)
    errors = sum(f.severity == "error" for f in findings)
    return {
        "gate": "block" if errors else "pass",
        "errors": errors,
        "warnings": len(findings) - errors,
        "findings": [asdict(f) for f in findings],
        "order": release_order(ci, tf, errors),
    }


def release_order(ci: str, tf: str, errors: int) -> list[dict]:
    steps = []
    if "terraform" in ci:
        steps.append(("terraform plan", "review the plan: DigitalOcean cluster, AWS bucket and Cloudflare record changes"))
        steps.append(("terraform apply tfplan", "apply only the reviewed plan, from the protected branch"))
    steps.append(("docker build and push", "push the image to the GitLab container registry tagged with the commit"))
    steps.append(("helm lint, template, diff", "show the rendered change before anything moves"))
    steps.append(("helm upgrade --atomic to staging", "roll back by itself if readiness fails"))
    steps.append(("helm upgrade --atomic to production", "manual approval, then the same chart and image as staging"))
    return [{"step": i + 1, "name": n, "why": w, "blocked": bool(errors)} for i, (n, w) in enumerate(steps)]
