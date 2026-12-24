"""Edit the reader's own files. Every fix changes as few lines as it can and is checked by a new assessment."""

import difflib
import json
import re

import yaml

from .context import Context
from .controls import assess_context
from .parse import InputError, Map, Terraform, nested

FILES = ("task", "tf", "k8s")


class CannotFix(InputError):
    pass


def _scalar(v):
    return json.dumps(v) if isinstance(v, str) else ("true" if v is True else "false" if v is False else str(v))


def yaml_set(text, mapping: Map, key, lines):
    """Put `key` into a block mapping. `lines` is the value: one scalar, or lines nested under the key."""
    if mapping.flow:
        raise CannotFix("This part of the manifest is written on one line. Change it by hand.")
    rows = text.split("\n")
    pad = " " * mapping.col
    new = [f"{pad}{key}: {lines}"] if isinstance(lines, str) else [f"{pad}{key}:"] + [f"{pad}  {x}" for x in lines]
    if key in mapping:
        first = mapping.key_marks[key]
        node = mapping.value_nodes[key]
        last = node.end_mark.line if node.end_mark.column > first.column or node.end_mark.line == first.line else node.end_mark.line - 1
        while last > first.line and not rows[last].strip():
            last -= 1
        head = rows[first.line][: first.column]
        new[0] = head + new[0][len(pad):]
        rows[first.line:last + 1] = new
        return "\n".join(rows)
    top = mapping.key_marks[next(iter(mapping))]
    at = top.line
    if rows[at][: top.column].strip():
        # The first key sits behind a list dash, so the new key goes after a key that ends on its own line.
        name = next((k for k in mapping if isinstance(mapping.value_nodes[k], yaml.ScalarNode)
                     and mapping.value_nodes[k].end_mark.line == mapping.key_marks[k].line), None)
        if name is None:
            raise CannotFix("No safe place for the new line was found. Change it by hand.")
        at = mapping.key_marks[name].line + 1
    rows[at:at] = new
    return "\n".join(rows)


def tf_set(text, tf: Terraform, block, attr, value):
    """Set one attribute inside a Terraform block given by its line range."""
    rows = text.split("\n")
    start, end = block["__start_line__"], block["__end_line__"]
    for i in range(start, end - 1):
        m = re.match(rf"(\s*{re.escape(attr)}\s*=\s*)(.*)$", rows[i])
        if m:
            if m[2].count("[") != m[2].count("]") or m[2].count("{") != m[2].count("}"):
                raise CannotFix(f"{attr} spans several lines. Change it by hand.")
            rows[i] = m[1] + value
            return "\n".join(rows)
    if start == end:
        raise CannotFix("This Terraform block is written on one line. Change it by hand.")
    pad = re.match(r"\s*", rows[start - 1])[0] + "  "
    rows.insert(end - 1, f"{pad}{attr} = {value}")
    return "\n".join(rows)


def tf_add_rule(text, tf: Terraform, sg_name, direction, body):
    """A rule in the style the group already uses. Mixing inline and separate rules makes them fight."""
    sg = tf.get("aws_security_group", sg_name)
    if sg is None:
        raise CannotFix("The security group is not in this file.")
    if sg.get("ingress") or sg.get("egress"):
        rows = text.split("\n")
        width = max(map(len, body))
        rows[sg["__end_line__"] - 1:sg["__end_line__"] - 1] = [
            f"  {direction} {{", *[f"    {k.ljust(width)} = {v}" for k, v in body.items()], "  }"]
        return "\n".join(rows)
    raise CannotFix(f"{sg_name} has no inline rules. Add the {direction} rule the way your module does it.")


def _append(text, addition):
    return text.rstrip("\n") + "\n\n" + addition.strip("\n") + "\n"


def _fresh(tf, type_, name):
    while tf.get(type_, name):
        name += "_2"
    return name


def _cni(ctx, text, change):
    """Merge a setting into the vpc-cni add-on."""
    if ctx.cni is None:
        raise CannotFix("The vpc-cni add-on is not in this file, so its setting cannot be changed here.")
    if ctx.cni.get("configuration_values") is not None and not ctx.cni_config:
        raise CannotFix("The add-on's configuration_values could not be read. Change it by hand.")
    config = json.loads(json.dumps(ctx.cni_config))
    env = {**(config.get("env") or {}), **change.pop("env", {})}
    config.update(change)
    if env:
        config["env"] = env
    rows = text.split("\n")
    start, end = ctx.cni["__start_line__"], ctx.cni["__end_line__"]
    at = next((i for i in range(start, end - 1) if re.match(r"\s*configuration_values\s*=", rows[i])), None)
    line = f"  configuration_values = jsonencode({_hcl(config)})"
    if at is None:
        rows.insert(end - 1, line)
    else:
        depth, stop = 0, at
        for stop in range(at, end):
            depth += sum(rows[stop].count(c) for c in "([{") - sum(rows[stop].count(c) for c in ")]}")
            if depth <= 0:
                break
        rows[at:stop + 1] = [line]
    return "\n".join(rows)


def _hcl(v):
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{k} = {_hcl(x)}" for k, x in v.items()) + " }"
    return json.dumps(v)


def _imds(ctx, f):
    m = nested(ctx.launch_template, "metadata_options")
    if m is None:
        rows = f["tf"].split("\n")
        at = ctx.launch_template["__end_line__"] - 1
        rows[at:at] = ["  metadata_options {", '    http_tokens                 = "required"',
                       "    http_put_response_hop_limit = 1", "  }"]
        return {"tf": "\n".join(rows)}
    text = tf_set(f["tf"], ctx.tf, m, "http_put_response_hop_limit", "1")
    if ctx.tf.value(m.get("http_tokens")) != "required":
        m = nested(Context(f["task"], text, f["k8s"]).launch_template, "metadata_options")
        text = tf_set(text, ctx.tf, m, "http_tokens", '"required"')
    return {"tf": text}


def _sgp(ctx, f):
    if not ctx.labels:
        raise CannotFix("The pod template has no labels to select.")
    if ctx.small_nodes:
        raise CannotFix(f"{', '.join(ctx.small_nodes)} nodes cannot give a pod its own security group. Use another instance family.")
    if ctx.task_sgs is None:
        raise CannotFix("The service's security groups are not in these files.")
    text = f["tf"]
    if not ctx.pod_eni:
        text = _cni(ctx, text, {"env": {"ENABLE_POD_ENI": "true"}})
    if ctx.sgp is None:
        name = _fresh(ctx.tf, "kubernetes_manifest", "pod_security_group")
        labels = ", ".join(f"{json.dumps(str(k))} = {json.dumps(str(v))}" for k, v in ctx.labels.items())
        groups = ", ".join(f"aws_security_group.{g}.id" for g in ctx.task_sgs)
        text = _append(text, f'''
# The pod carries the security group the Fargate task had
resource "kubernetes_manifest" "{name}" {{
  manifest = {{
    apiVersion = "vpcresources.k8s.aws/v1beta1"
    kind       = "SecurityGroupPolicy"
    metadata   = {{ name = "{ctx.workload_name}", namespace = "{ctx.namespace}" }}
    spec = {{
      podSelector    = {{ matchLabels = {{ {labels} }} }}
      securityGroups = {{ groupIds = [{groups}] }}
    }}
  }}
}}''')
    return {"tf": text}


def _netpol(ctx, f):
    """The literal translation of the task's outbound rules. What it cannot say is left out, on purpose."""
    from . import net

    if ctx.task_sgs is None:
        raise CannotFix("The service's security groups are not in these files.")
    text = f["tf"]
    if not ctx.enforced:
        text = _cni(ctx, text, {"enableNetworkPolicy": "true"})
    out = {"tf": text}
    if not ctx.policies.isolates("Egress"):
        rules = []
        for n in ctx.task_sgs:
            for r in net.sg_rules(ctx.tf, n, "egress"):
                for c in r.cidrs:
                    ports = "" if r.proto in ("-1", "all") else f"\n      ports:\n        - protocol: {r.proto.upper()}\n          port: {r.low}" + (
                        f"\n          endPort: {r.high}" if r.high != r.low else "")
                    rules.append(f"    - to:\n        - ipBlock:\n            cidr: {c}{ports}")
        out["k8s"] = f["k8s"].rstrip("\n") + "\n" + f"""---
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: {ctx.workload_name}-egress
  namespace: {ctx.namespace}
spec:
  podSelector:
    matchLabels:
{chr(10).join(f"      {k}: {_scalar(str(v))}" for k, v in ctx.labels.items())}
  policyTypes: ["Egress"]
  egress:{chr(10) + chr(10).join(rules) if rules else " []"}
"""
    return out


def _dns(ctx, f):
    out = {}
    if ctx.enforced and ctx.policies.isolates("Egress") and not ctx.policies.allows_dns(ctx.node_cidrs)[0]:
        spec = ctx.policies.isolates("Egress")[0]["spec"]
        rules = spec.get("egress")
        rule = ["- to:", "    - namespaceSelector:", "        matchLabels:", "          kubernetes.io/metadata.name: kube-system",
                "      podSelector:", "        matchLabels:", "          k8s-app: kube-dns", "  ports:",
                "    - protocol: UDP", "      port: 53", "    - protocol: TCP", "      port: 53"]
        if not rules:
            out["k8s"] = yaml_set(f["k8s"], spec, "egress", rule)
        else:
            first = rules[0]
            rows = f["k8s"].split("\n")
            if getattr(first, "flow", True) or "- " not in rows[first.line - 1][: first.col]:
                raise CannotFix("The policy is written on one line. Add the DNS rule by hand.")
            pad = " " * (first.col - 2)
            rows[first.line - 1:first.line - 1] = [pad + x for x in rule]
            out["k8s"] = "\n".join(rows)
    if ctx.own_groups:
        if not ctx.node_sgs or not ctx.node_cidrs:
            raise CannotFix("The node group's security group or subnets are not in these files.")
        subnets = [ctx.tf.ref(s)[0] for s in ctx.node_group.get("subnet_ids") or []]
        cidrs = "[" + ", ".join(f"aws_subnet.{s.name}.cidr_block" for s in subnets if s is not None) + "]"
        text = f["tf"]
        for proto in ("udp", "tcp"):
            text = tf_add_rule(text, Terraform(text), ctx.pod_sgs[0], "egress", {
                "description": '"Cluster DNS"', "from_port": "53", "to_port": "53", "protocol": f'"{proto}"', "cidr_blocks": cidrs})
            text = tf_add_rule(text, Terraform(text), ctx.node_sgs[0], "ingress", {
                "description": '"Cluster DNS"', "from_port": "53", "to_port": "53", "protocol": f'"{proto}"',
                "security_groups": f"[aws_security_group.{ctx.pod_sgs[0]}.id]"})
        out["tf"] = text
    return out


def _probe(ctx, f):
    command = (ctx.ecs_main.get("healthCheck") or {}).get("command") or []
    if not command:
        raise CannotFix("The task definition has no health check command to carry over.")
    head, rest = command[0], command[1:]
    argv = ["/bin/sh", "-c", " ".join(rest)] if head == "CMD-SHELL" else (rest if head == "CMD" else command)
    text = f["k8s"]
    for _ in range(12):
        now = Context(f["task"], f["tf"], text, ctx.workload_name)
        probe = next((p for _, _, kind, p in now.probes() if kind in ("httpGet", "tcpSocket", "grpc")), None)
        if probe is None:
            return {"k8s": text}
        kind = next(k for k in ("httpGet", "tcpSocket", "grpc") if k in probe)
        if probe.flow:
            raise CannotFix("The probe is written on one line. Change it by hand.")
        replaced = yaml_set(text, probe, kind, [f"command: {json.dumps(argv)}"])
        rows = replaced.split("\n")
        at = probe.key_marks[kind].line
        rows[at] = rows[at].replace(f"{kind}:", "exec:", 1)
        text = "\n".join(rows)
    return {"k8s": text}


def _dbnode(ctx, f):
    text = f["tf"]
    if not ctx.node_sgs:
        raise CannotFix("The node security group is not in these files.")
    for d in ctx.databases():
        if d["sgs"]:
            port = str(d["port"])
            text = tf_add_rule(text, Terraform(text), d["sgs"][0], "ingress", {
                "from_port": port, "to_port": port, "protocol": '"tcp"',
                "security_groups": f"[aws_security_group.{ctx.node_sgs[0]}.id]"})
    return {"tf": text}


def _logs(ctx, f):
    if ctx.cluster is None:
        raise CannotFix("No cluster is in these files.")
    name = _fresh(ctx.tf, "aws_eks_addon", "observability")
    return {"tf": _append(f["tf"], f'''
resource "aws_eks_addon" "{name}" {{
  cluster_name = aws_eks_cluster.{ctx.cluster.name}.name
  addon_name   = "amazon-cloudwatch-observability"
}}''')}


def _retention(ctx, f):
    options = ctx.ecs_main["logConfiguration"]["options"]
    groups = {ctx.tf.value(g.get("name")): g for g in ctx.tf.all("aws_cloudwatch_log_group")}
    days = ctx.tf.value(groups[options["awslogs-group"]].get("retention_in_days")) or 0
    new = next(g for n, g in groups.items() if re.match(r"/aws/(containerinsights|eks)/.*application", str(n)))
    return {"tf": tf_set(f["tf"], ctx.tf, new, "retention_in_days", str(days))}


def _api_audit(ctx, f):
    types = [str(t) for t in ctx.tf.values(ctx.cluster.get("enabled_cluster_log_types"))]
    types += [t for t in ("audit", "authenticator") if t not in types]
    return {"tf": tf_set(f["tf"], ctx.tf, ctx.cluster, "enabled_cluster_log_types", json.dumps(types))}


def _api_public(ctx, f):
    return {"tf": tf_set(f["tf"], ctx.tf, nested(ctx.cluster, "vpc_config"), "endpoint_public_access", "false")}


def _disk(ctx, f):
    text = f["tf"]
    for _ in range(12):
        lt = Context(f["task"], text, f["k8s"]).launch_template
        todo = next((nested(m, "ebs") for m in lt["block_device_mappings"]
                     if nested(m, "ebs") and nested(m, "ebs").get("encrypted") not in (True, "true")), None)
        if todo is None:
            return {"tf": text}
        text = tf_set(text, ctx.tf, todo, "encrypted", "true")
    raise CannotFix("The volume block could not be changed here.")


def _fips(ctx, f):
    env = ctx.main.get("env")
    if not env:
        return {"k8s": yaml_set(f["k8s"], ctx.main, "env", ["- name: AWS_USE_FIPS_ENDPOINT", '  value: "true"'])}
    old = next((e for e in env if e.get("name") == "AWS_USE_FIPS_ENDPOINT"), None)
    if old is not None:
        return {"k8s": yaml_set(f["k8s"], old, "value", '"true"')}
    rows, first = f["k8s"].split("\n"), env[0]
    if first.flow or "- " not in rows[first.line - 1][: first.col]:
        raise CannotFix("The variables are written on one line. Change them by hand.")
    pad = " " * (first.col - 2)
    rows[first.line - 1:first.line - 1] = [f"{pad}- name: AWS_USE_FIPS_ENDPOINT", f'{pad}  value: "true"']
    return {"k8s": "\n".join(rows)}


def _image(ctx, f):
    digest = ctx.image_digest(ctx.ecs_main.get("image"))
    if not digest:
        raise CannotFix("The task definition has no digest to carry over.")
    repo = re.sub(r"(@sha256:\w+|:[\w.-]+)$", "", str(ctx.main.get("image")))
    return {"k8s": yaml_set(f["k8s"], ctx.main, "image", f"{repo}@{digest}")}


def _containers(key, value):
    def fix(ctx, f):
        text = f["k8s"]
        for i in range(len(ctx.containers)):
            c = Context(f["task"], f["tf"], text, ctx.workload_name).containers[i]
            own = c.get("securityContext")
            if isinstance(own, Map) and own:
                if own.get(key) != value:
                    text = yaml_set(text, own, key, _scalar(value))
            else:
                text = yaml_set(text, c, "securityContext", [f"{key}: {_scalar(value)}"])
        return {"k8s": text}
    return fix


def _endpoint(service):
    def fix(ctx, f):
        like = next((e for e in ctx.tf.all("aws_vpc_endpoint")
                     if ctx.tf.value(e.get("vpc_endpoint_type")) == "Interface" and e.get("subnet_ids")), None)
        if like is None:
            raise CannotFix("There is no interface endpoint in this file to copy the network settings from.")

        def expr(v):
            if isinstance(v, list):
                return "[" + ", ".join(expr(x) for x in v) + "]"
            m = re.match(r"^\$\{(.*)\}$", v) if isinstance(v, str) else None
            return m[1] if m else json.dumps(v)

        name = _fresh(ctx.tf, "aws_vpc_endpoint", service.replace(".", "_").replace("-", "_"))
        return {"tf": _append(f["tf"], f'''
resource "aws_vpc_endpoint" "{name}" {{
  vpc_id              = {expr(like.get("vpc_id"))}
  service_name        = "com.amazonaws.{ctx.region()}.{service}"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = {expr(like.get("subnet_ids"))}
  security_group_ids  = {expr(like.get("security_group_ids"))}
}}''')}
    return fix


FIXES = {
    "imds": ("Set the hop limit to 1", _imds),
    "sgp": ("Give the pod the task's security group", _sgp),
    "netpol": ("Copy the rules into a NetworkPolicy", _netpol),
    "dns": ("Allow cluster DNS", _dns),
    "probe": ("Run the probe inside the container", _probe),
    "dbnode": ("Admit the node group to the database", _dbnode),
    "logs": ("Add the log collector", _logs),
    "retention": ("Keep logs as long as before", _retention),
    "api-audit": ("Turn on audit logs", _api_audit),
    "api-public": ("Turn off the public endpoint", _api_public),
    "disk": ("Encrypt the node volume", _disk),
    "fips": ("Set the FIPS variable", _fips),
    "image": ("Pin the scanned digest", _image),
    "rootfs": ("Make the root file system read-only", _containers("readOnlyRootFilesystem", True)),
    "escalation": ("Forbid privilege escalation", _containers("allowPrivilegeEscalation", False)),
    "ep-sts": ("Add the STS endpoint", _endpoint("sts")),
    "ep-ec2": ("Add the EC2 endpoint", _endpoint("ec2")),
    "ep-eks-auth": ("Add the EKS Auth endpoint", _endpoint("eks-auth")),
}
ROUTES = ("sgp", "netpol", "dbnode")


def _changed_lines(old, new):
    """1-based lines of `new` that were added or changed."""
    out = []
    for tag, _, _, a, b in difflib.SequenceMatcher(None, old.split("\n"), new.split("\n"), autojunk=False).get_opcodes():
        if tag in ("insert", "replace"):
            out += range(a + 1, b + 1)
    return out


def _step(files, ctx, fix_id, workload):
    """One fix: the new files and their context. An edit that no longer loads raises and is never shown."""
    new = {**files, **FIXES[fix_id][1](ctx, files)}
    if new == files:
        raise CannotFix("This is already in place. Nothing was changed.")
    return new, Context(new["task"], new["tf"], new["k8s"], workload)


def _answer(old, new, ctx, applied):
    return {"files": new, "changed": {k: _changed_lines(old[k], new[k]) for k in FILES}, "applied": applied,
            "report": assess_context(ctx)}


def apply(files, fix_id, workload=None):
    if fix_id not in FIXES:
        raise InputError("This fix does not exist.")
    new, ctx = _step(files, Context(files["task"], files["tf"], files["k8s"], workload), fix_id, workload)
    return _answer(files, new, ctx, [FIXES[fix_id][0]])


def apply_rest(files, workload=None):
    """Every open fix that needs no choice between the two network routes."""
    new, applied, tried = files, [], set()
    ctx = Context(files["task"], files["tf"], files["k8s"], workload)
    while True:
        report = assess_context(ctx)
        offered = [x for row in report["controls"] + report["connections"] for x in row["fixes"]]
        todo = next((x for x in offered if x not in ROUTES and x not in tried), None)
        if todo is None:
            break
        tried.add(todo)
        try:
            new, ctx = _step(new, ctx, todo, workload)
            applied.append(FIXES[todo][0])
        except CannotFix:
            continue
    if not applied:
        raise CannotFix("No fix is left that needs no choice.")
    return _answer(files, new, ctx, applied)
