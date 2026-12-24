"""Sixteen control checks. Each one reads what Fargate gave and what the EKS files give instead."""

import re
from collections import Counter

from . import net
from .connections import connections, task_out
from .context import Context, cite
from .parse import nested

HIGH, MODERATE, LOW = "High", "Moderate", "Low"
NEW = "new"  # the question does not exist on Fargate


def side(held, why, *cites):
    return {"held": held, "why": why, "cites": [c for c in cites if c]}


def _result(before, after, changed):
    if after is None:
        return "unknown"
    if before == NEW:
        return "new_ok" if after else "new_gap"
    if before is None:  # nobody can say it was open before, so it counts as open now
        return "carried" if after else "unknown"
    if after:
        return "changed" if changed else ("carried" if before else "improved")
    return "lost" if before else "already_open"


RESULTS = []


def control(id_, number, title, risk, change, evidence):
    def register(fn):
        RESULTS.append((id_, number, title, risk, change, evidence, fn))
        return fn
    return register


# Each check returns (fargate side, eks side, sentence for the security plan, fixes[, changed]).

@control("role", "AC-6", "The app gets its own role and no more", HIGH,
         "Annotate the service account with the role's ARN and limit the role's trust policy to that one service account.",
         "aws iam get-role --role-name {role} --query Role.AssumeRolePolicyDocument")
def _role(ctx: Context):
    arn = ctx.task.get("taskRoleArn")
    before = side(bool(arn), f"taskRoleArn names {str(arn).rsplit('/', 1)[-1]}." if arn else "The task has no role.",
                  cite("task", ctx.task.line_of("taskRoleArn")))
    name, pod_arn, how, at = ctx.role_name()
    if not name:
        return before, side(False, f"Service account {ctx.sa_name} is bound to no role."), "", []
    say = f"Pods of {ctx.workload_name} assume {name} through their service account. No other service account is trusted."
    if pod_arn and ctx.region().startswith("us-gov") and not str(pod_arn).startswith("arn:aws-us-gov:"):
        return before, side(False, "The role ARN is not in the aws-us-gov partition, so it names no role here.", at), say, []
    role = ctx.role_block(name)
    if role is None:
        return before, side(None, f"Role {name} is not in these files, so its trust policy cannot be read.", at), say, []
    line = cite("tf", role.line)
    if how == "irsa":
        trust = str(role.get("assume_role_policy"))
        subjects = re.findall(r"system:serviceaccount:([\w*?.-]+):([\w*?.-]+)", trust)
        if not subjects and "sts:" not in trust:
            return before, side(None, f"The trust policy of {name} is written outside this block, so it cannot be read.",
                                at, line), say, []
        if not subjects:
            return before, side(False, f"The trust policy of {name} names no service account, so every pod in the cluster "
                                "could assume it.", at, line), say, []
        if any("*" in a + b for a, b in subjects):
            return before, side(False, f"The trust policy of {name} uses a wildcard for the service account.", at, line), say, []
        if (ctx.namespace, ctx.sa_name) not in subjects:
            return before, side(False, f"The trust policy of {name} does not name {ctx.namespace}:{ctx.sa_name}.", at, line), say, []
        others = sorted({f"{a}:{b}" for a, b in subjects} - {f"{ctx.namespace}:{ctx.sa_name}"})
    else:
        others = ctx.others_with_role(role)
    if others:
        return before, side(False, f"Other service accounts can use {name} too: {', '.join(others)}.", at, line), say, []
    old = ctx.role_block(str(arn).rsplit("/", 1)[-1]) if arn else None
    if old is None:
        return before, side(None, "The task role is not in these files, so the two sets of policies cannot be compared.",
                            at, line), say, []
    # On Fargate the execution role fetched the secrets. On EKS the pod's own role does.
    had = {**ctx.role_policies(old), **ctx.role_policies(ctx.execution_role())}
    extra = {label for key, label in ctx.role_policies(role).items() if key not in had}
    if extra:
        return before, side(False, f"{name} carries policies the task did not have: {', '.join(sorted(extra))}.",
                            line), say, []
    return before, side(True, f"Only {ctx.namespace}:{ctx.sa_name} may assume {name}, and it has no policy the task did not "
                        "have.", at, line), say, []


@control("imds", "AC-6", "The app cannot borrow the host's role", HIGH,
         "Set http_put_response_hop_limit to 1 and http_tokens to required in the node launch template.",
         "aws ec2 describe-instances --filters Name=tag:eks:cluster-name,Values={cluster} "
         "--query 'Reservations[].Instances[].MetadataOptions'")
def _imds(ctx):
    before = side(True, "A Fargate task has no host role within reach. Its credentials come from inside the task.",
                  cite("task", ctx.task.line_of("requiresCompatibilities")))
    say = "Node metadata answers only over one network hop with a session token, so a pod cannot obtain the node's role."
    if ctx.host_network:
        return before, side(False, "The pod uses hostNetwork, so it reaches node metadata like the node itself.",
                            cite("k8s", ctx.pod.line_of("hostNetwork"))), say, []
    lt = ctx.launch_template
    if lt is None:
        return before, side(None, "No launch template is in these files, so the metadata hop limit is not known."), say, []
    m = nested(lt, "metadata_options")
    if m is None:
        return before, side(None, "The launch template sets no metadata_options, so the hop limit is a default these files do "
                            "not show.", cite("tf", lt.line)), say, ["imds"]
    if ctx.tf.value(m.get("http_endpoint")) == "disabled":
        return before, side(True, "Node metadata is switched off.", cite("tf", m["__start_line__"])), say, []
    hops, tokens = ctx.tf.value(m.get("http_put_response_hop_limit")), ctx.tf.value(m.get("http_tokens"))
    if hops is None:
        return before, side(None, "The launch template sets no hop limit, so the default of the machine image decides.",
                            cite("tf", m["__start_line__"])), say, ["imds"]
    if str(hops) == "1" and tokens == "required":
        return before, side(True, "Hop limit 1 with a required token: the answer dies before it reaches a pod.",
                            cite("tf", ctx.tf.line_of(m, "http_put_response_hop_limit"))), say, []
    node = ctx.tf.ref(ctx.node_group.get("node_role_arn"))[0]
    gains = sorted(ctx.role_policies(node).values())
    what = f" The node role carries {', '.join(gains)}." if gains else ""
    reason = f"hop limit {hops}" if str(hops) != "1" else "a session token is optional"
    return before, side(False, f"With {reason}, any process in the pod can ask node metadata for the node's credentials."
                        + what, cite("tf", ctx.tf.line_of(m, "http_put_response_hop_limit")),
                        cite("tf", node.line) if node is not None else None), say, ["imds"]


def _limited(ctx, direction):
    """The line of the EKS layer that names its peers, when the Fargate rule was open to every address. Else None."""
    if ctx.own_groups:
        rules = [r for n in ctx.pod_sgs for r in net.sg_rules(ctx.tf, n, direction.lower())]
        if not any(net.ANYWHERE in r.cidrs or r.unresolved for r in rules):
            return cite("tf", ctx.sgp[0].line)
    chosen = ctx.policies.isolates(direction)
    if chosen and ctx.enforced and not any(
            peers is None or any((p.get("ipBlock") or {}).get("cidr") == net.ANYWHERE for p in peers)
            for _, _, peers, _ in ctx.policies.rules(direction)):
        return cite("k8s", chosen[0].line)
    return None


def _known_source(ctx, rule, base, lb_cidrs):
    """An inbound rule that admits nobody the task did not already admit."""
    if rule.unresolved or rule.prefixes:
        return False
    names = {g for r in base for g in r.groups}
    ranges = [c for r in base for c in r.cidrs] + list(lb_cidrs)
    return set(rule.groups) <= names and all(net.covers(ranges, c) for c in rule.cidrs)


@control("ingress", "SC-7", "Only the load balancer can connect", HIGH,
         "Give the pod the task's security group, or enforce an inbound NetworkPolicy limited to the balancer's subnets.",
         "kubectl get networkpolicy,securitygrouppolicy -n {ns} -o yaml")
def _ingress(ctx):
    if ctx.task_sgs is None:
        before, base = side(None, "The service's security groups are not in these files."), []
    else:
        base = [r for n in ctx.task_sgs for r in net.sg_rules(ctx.tf, n, "ingress")]
        wide = [r for r in base if net.ANYWHERE in r.cidrs]
        before = side(not wide, f"Security group {', '.join(ctx.task_sgs)} admits " + ("; ".join(r.label() for r in base) or "nobody") + ".",
                      *[cite("tf", r.line) for r in (wide or base)[:3]])
    lb = ctx.load_balancer()
    lb_cidrs = lb[2] if lb else []
    if before["held"] is False:
        at = _limited(ctx, "Ingress")
        if at:
            return before, side(True, "The rule on Fargate let every address in. This one names who may connect.", at), \
                f"Only the listed sources can open a connection to {ctx.workload_name}.", []
        return before, side(False, "The rule on Fargate already lets every address in, and nothing on EKS limits it. Limit it to "
                            "the balancer's group first.", *before["cites"]), "", []
    say = f"Only the load balancer can open a connection to {ctx.workload_name}. Other pods on the same nodes cannot."
    if ctx.own_groups:
        rules = [r for n in ctx.pod_sgs for r in net.sg_rules(ctx.tf, n, "ingress")]
        extra = [r for r in rules if not _known_source(ctx, r, base, lb_cidrs)] if ctx.pod_sgs != ctx.task_sgs else []
        if not extra:
            return before, side(True, f"The pod carries security group {', '.join(ctx.pod_sgs)}, the same rules as the task.",
                                cite("tf", ctx.sgp[0].line)), say, []
    chosen = ctx.policies.isolates("Ingress")
    if chosen and ctx.enforced:
        ranges = [c for r in base for c in r.cidrs] + lb_cidrs
        for _, _, peers, at in ctx.policies.rules("Ingress"):
            if peers is None or not all(net.covers(ranges, (p.get("ipBlock") or {}).get("cidr")) for p in peers):
                return before, side(False, "An inbound NetworkPolicy rule admits more than the load balancer's subnets.",
                                    cite("k8s", at)), say, ["sgp"]
        return before, side(True, "An enforced NetworkPolicy admits only the load balancer's subnets.",
                            cite("k8s", chosen[0].line)), say, []
    if chosen:
        if ctx.host_network:
            why = "The pod uses hostNetwork, and NetworkPolicy does not apply to it."
        else:
            why = ("The NetworkPolicy is in the manifests, but nothing enforces it: the vpc-cni add-on does not set "
                   "enableNetworkPolicy. Every pod on the node group can connect.")
        return before, side(False, why, cite("k8s", chosen[0].line), cite("tf", ctx.cni.line) if ctx.cni else None), \
            say, ["sgp", "netpol"]
    if ctx.own_groups:
        return before, side(False, f"The pod's security group {', '.join(ctx.pod_sgs)} admits more than the load balancer.",
                            *[cite("tf", r.line) for r in extra[:3]]), say, []
    return before, side(False, "No inbound NetworkPolicy selects the pod, and it shares the node's security group.",
                        cite("k8s", ctx.workload.line)), say, ["sgp", "netpol"]


def _extra_egress(ctx, base):
    """Per layer, the first outbound rule wider than the task's rules. None: the layer does not restrict."""
    base_cidrs = {}
    for r in base:
        for c in r.cidrs:
            base_cidrs.setdefault((r.proto, r.low, r.high), []).append(c)

    def as_before(cidr, proto, low, high):
        ranges = [c for (p, lo, hi), cs in base_cidrs.items() if p in ("-1", "all") or (p == proto and lo <= low and high <= hi)
                  for c in cs]
        return net.covers(ranges, cidr)

    sg_extra = None
    if ctx.own_groups:
        sg_extra = []
        for n in ctx.pod_sgs:
            for r in net.sg_rules(ctx.tf, n, "egress"):
                dns = r.low == r.high == 53
                same = [b for b in base if (b.proto, b.low, b.high) == (r.proto, r.low, r.high)]
                fine = all(as_before(c, r.proto, r.low, r.high) for c in r.cidrs) and not r.unresolved and all(
                    any(g in b.groups for b in same) for g in r.groups) and all(any(p in b.prefixes for b in same) for p in r.prefixes)
                if not (fine or (dns and net.ANYWHERE not in r.cidrs)):
                    sg_extra.append(cite("tf", r.line))
    np_extra = None
    if ctx.enforced and ctx.policies.isolates("Egress"):
        np_extra = []
        for _, rule, peers, at in ctx.policies.rules("Egress"):
            ports = rule.get("ports") or []
            if peers is None or not ports:
                np_extra.append(cite("k8s", at))
                continue
            for p in ports:
                low = net._number(p.get("port"), None)
                high = net._number(p.get("endPort"), low)
                proto = str(p.get("protocol", "TCP")).lower()
                for peer in peers:
                    dns = low == high == 53 and (net.is_dns_peer(peer) or (peer.get("ipBlock") or {}).get("cidr") not in (None, net.ANYWHERE))
                    cidr = (peer.get("ipBlock") or {}).get("cidr")
                    if not dns and (low is None or cidr is None or not as_before(cidr, proto, low, high)):
                        np_extra.append(cite("k8s", at))
    return sg_extra, np_extra


@control("egress", "SC-7(5)", "Outbound traffic is denied by default", HIGH,
         "Carry the task's outbound rules over, as a security group for the pod or as an enforced outbound NetworkPolicy.",
         "aws ec2 describe-security-group-rules --filters Name=group-id,Values=<pod security group>")
def _egress(ctx):
    if ctx.task_sgs is None:
        before, base = side(None, "The service's security groups are not in these files."), []
    else:
        base = [r for n in ctx.task_sgs for r in net.sg_rules(ctx.tf, n, "egress")]
        wide = [r for r in base if net.ANYWHERE in r.cidrs]
        before = side(not wide, f"Security group {', '.join(ctx.task_sgs)} allows " + ("; ".join(r.label() for r in base) or "nothing") + ".",
                      *[cite("tf", r.line) for r in (wide or base)[:4]])
    if before["held"] is False:
        at = _limited(ctx, "Egress")
        if at:
            return before, side(True, "The rule on Fargate allowed every destination. This one lists them.", at), \
                f"{ctx.workload_name} can open connections only to the listed destinations.", []
        return before, side(False, "The rule on Fargate already allows every destination, and nothing on EKS limits it. List the "
                            "destinations the app needs first.", *before["cites"]), "", []
    say = f"{ctx.workload_name} can open connections only to the listed services. All other outbound traffic is denied."
    sg_extra, np_extra = _extra_egress(ctx, base)
    if sg_extra == []:
        return before, side(True, f"The pod carries security group {', '.join(ctx.pod_sgs)}: same outbound rules, plus DNS where it is listed.",
                            cite("tf", ctx.sgp[0].line)), say, []
    if np_extra == []:
        return before, side(True, "An enforced NetworkPolicy allows only what the task could reach, plus DNS where it is listed.",
                            cite("k8s", ctx.policies.isolates("Egress")[0].line)), say, []
    if sg_extra or np_extra:
        return before, side(False, "An outbound rule is wider than the task's rules were.", *(sg_extra or []), *(np_extra or [])), \
            say, []
    node = "the node security group" + (f" ({', '.join(ctx.node_sgs)})" if ctx.node_sgs else "")
    line = next((r.line for n in ctx.node_sgs or [] for r in net.sg_rules(ctx.tf, n, "egress")), None)
    if ctx.policies.isolates("Egress"):
        why = "There is an outbound NetworkPolicy, but nothing enforces it."
        if ctx.host_network:
            why = "The pod uses hostNetwork, and NetworkPolicy does not apply to it."
    elif ctx.sgp:
        why = "A SecurityGroupPolicy selects the pod, but it does not take effect: " + (
            f"{', '.join(ctx.small_nodes)} nodes cannot give a pod its own group."
            if ctx.small_nodes else "ENABLE_POD_ENI is not set on the vpc-cni add-on, or the group is not in these files.")
    else:
        why = "No outbound NetworkPolicy selects the pod."
    return before, side(False, f"{why} It leaves with {node}" + (", which allows everything." if any(
        net.ANYWHERE in r.cidrs for n in ctx.node_sgs or [] for r in net.sg_rules(ctx.tf, n, "egress")) else "."),
        cite("tf", line) if line else None), say, ["sgp", "netpol"]


@control("db", "AC-4", "The database admits only this app", MODERATE,
         "Give the pod its own security group and remove the node group from the database's inbound rules.",
         "aws ec2 describe-security-group-rules --filters Name=group-id,Values=<database security group>")
def _db(ctx):
    # A database the task cannot reach belongs to another app.
    dbs = [d for d in ctx.databases() if d["sgs"] and task_out(ctx, d["port"], d["cidrs"], d["sgs"]) is not False
           or any(set(r.groups) & set(ctx.node_sgs or []) for n in d["sgs"] for r in net.sg_rules(ctx.tf, n, "ingress"))]
    say = f"The database accepts connections from {ctx.workload_name} and from no other workload on the cluster."
    if not dbs:
        return None
    before = side(True, "Its security group names the task's group, not an address range.")
    for d in dbs:
        rules = [r for n in d["sgs"] for r in net.sg_rules(ctx.tf, n, "ingress") if r.hits(d["port"])]
        before["cites"] += [cite("tf", r.line) for r in rules[:1]]
        for r in rules:
            if set(r.groups) & set(ctx.node_sgs or []):
                return before, side(False, "The node security group is admitted, so every pod on those nodes passes, not only "
                                    "this app. The password is the only thing left between them.", cite("tf", r.line)), say, []
            if r.cidrs:
                return side(False, "An address range is admitted, not a workload.", cite("tf", r.line)), side(
                    False, "An address range is admitted, and it stays that way.", cite("tf", r.line)), say, []
            others = sorted(set(r.groups) - set(ctx.task_sgs or []) - set(ctx.pod_sgs or []))
            if others or r.unresolved or r.prefixes:
                why = "It also admits " + (f"group {', '.join(others)}" if others else "a source that is not in these files") + "."
                return side(False, why, cite("tf", r.line)), side(False, why + " That does not change.", cite("tf", r.line)), \
                    say, []
    who = "the pod's own group" if ctx.own_groups else "the task's group. The pod does not carry it yet, see the connections"
    return before, side(True, f"It still admits only {who}.", *before["cites"]), \
        say if ctx.own_groups else "", []


def _collector(ctx):
    for a in ctx.tf.all("aws_eks_addon"):
        if ctx.tf.value(a.get("addon_name")) == "amazon-cloudwatch-observability":
            return cite("tf", a.line)
    for d in ctx.docs:
        name = str((d.get("metadata") or {}).get("name"))
        if d.get("kind") == "DaemonSet" and re.search(r"fluent-?bit|fluentd|vector|cloudwatch|otel|splunk", name):
            return cite("k8s", d.line)
    return None


@control("logs", "AU-12", "Container logs leave the host", HIGH,
         "Install a log collector on every node, for example the amazon-cloudwatch-observability add-on.",
         "aws eks describe-addon --cluster-name {cluster} --addon-name amazon-cloudwatch-observability")
def _logs(ctx):
    log = ctx.ecs_main.get("logConfiguration")
    ok = bool(log) and log.get("logDriver") in ("awslogs", "awsfirelens", "splunk")
    before = side(ok, f"The {log.get('logDriver')} driver ships every line." if ok else "The task ships no logs.",
                  cite("task", ctx.ecs_main.line_of("logConfiguration")))
    say = "A collector on every node sends the container's output off the node."
    at = _collector(ctx)
    if at:
        return before, side(True, "A log collector runs on the nodes.", at), say, []
    return before, side(False, "Nothing collects container output. It stays on the node's disk, is rotated there and goes when "
                        "the node goes.", cite("k8s", ctx.main.line)), say, ["logs"]


@control("retention", "AU-11", "Logs are kept as long as before", LOW,
         "Set retention_in_days on the new log group to at least the old value.",
         "aws logs describe-log-groups --log-group-name-prefix /aws/containerinsights/{cluster}")
def _retention(ctx):
    options = (ctx.ecs_main.get("logConfiguration") or {}).get("options") or {}
    groups = {ctx.tf.value(g.get("name")): g for g in ctx.tf.all("aws_cloudwatch_log_group")}
    old = groups.get(options.get("awslogs-group"))
    days = ctx.tf.value(old.get("retention_in_days")) if old is not None else None
    # CloudWatch keeps logs for ever when no retention is set.
    span = (float("inf") if days in (None, 0) else net._number(days, 0)) if old is not None else None
    before = side(old is not None or None, f"{options.get('awslogs-group')} keeps "
                  f"{'logs without an end date' if days in (None, 0) else f'{days} days'}." if old is not None
                  else "The task's log group is not in these files.",
                  cite("tf", ctx.tf.line_of(old, "retention_in_days")) if old is not None else None)
    new = next((g for n, g in groups.items() if re.match(r"/aws/(containerinsights|eks)/.*application", str(n))), None)
    say = "The cluster's application logs are kept for the period the security plan requires."
    if new is None or span is None:
        return before, side(None, "No application log group for the cluster is in these files."), say, []
    raw = ctx.tf.value(new.get("retention_in_days"))
    new_span = float("inf") if raw in (None, 0) else net._number(raw, 0)
    at = cite("tf", ctx.tf.line_of(new, "retention_in_days"))
    if new_span >= span:
        return before, side(True, f"The new group keeps {'logs without an end date' if raw in (None, 0) else f'{raw} days'}.",
                            at), say, []
    return before, side(False, f"The new group keeps {raw} days.", at), say, ["retention"]


@control("api-audit", "AU-2", "Kubernetes API calls are recorded", MODERATE,
         "Add audit and authenticator to enabled_cluster_log_types.",
         "aws eks describe-cluster --name {cluster} --query cluster.logging")
def _api_audit(ctx):
    before = side(NEW, "There is no Kubernetes API on Fargate. CloudTrail covers the ECS calls.")
    say = "Kubernetes API audit and authenticator logs are sent to CloudWatch Logs."
    if ctx.cluster is None:
        return before, side(None, "No aws_eks_cluster is in these files."), say, []
    types = ctx.tf.values(ctx.cluster.get("enabled_cluster_log_types"))
    at = cite("tf", ctx.tf.line_of(ctx.cluster, "enabled_cluster_log_types"))
    missing = [t for t in ("audit", "authenticator") if t not in types]
    if missing:
        return before, side(False, f"The cluster does not send: {', '.join(missing)}.", at), say, ["api-audit"]
    return before, side(True, f"The cluster sends {', '.join(types)}.", at), say, []


SECRET_WORDS = re.compile(r"(?i)(password|passwd|secret|token|api_?key|private_?key|credential)")


def _literal_secret(ctx):
    for c in ctx.containers:
        for e in c.get("env") or []:
            v = e.get("value")
            if v and (SECRET_WORDS.search(str(e.get("name"))) and not str(v).startswith(("arn:", "/")) or re.search(r"://[^/\s:]+:[^@\s]+@", str(v))):
                return f"Environment variable {e.get('name')} holds a value in the manifest.", cite("k8s", e.line)
    for d in ctx.docs:
        if d.get("kind") == "Secret" and (d.get("data") or d.get("stringData")):
            return "A Secret object with its data is in the manifest. Base64 is not encryption.", cite("k8s", d.line)
    return None


@control("secrets", "IA-5(7)", "No password is stored in a file", HIGH,
         "Read the value from Secrets Manager at start, for example through the Secrets Store CSI driver.",
         "kubectl get secretproviderclass -n {ns} -o yaml")
def _secrets(ctx):
    plain = [e for c in ctx.ecs_containers for e in c.get("environment") or []
             if SECRET_WORDS.search(str(e.get("name"))) and e.get("value") and not str(e["value"]).startswith("arn:")]
    refs = ctx.ecs_main.get("secrets") or []
    before = side(not plain, "Secrets come from Secrets Manager by reference." if refs and not plain else
                  ("A secret is written into the task definition." if plain else "The task definition holds no secret."),
                  cite("task", plain[0].line if plain else ctx.ecs_main.line_of("secrets")))
    say = "Secrets are read from Secrets Manager when the pod starts and are not stored in the manifests."
    found = _literal_secret(ctx)
    if found:
        return before, side(False, *found), say, []
    csi = ctx.mounts_secrets()
    if csi is not None:
        return before, side(True, "The pod mounts them from Secrets Manager through the CSI driver.", cite("k8s", csi.line)), say, []
    if refs:
        return before, side(None, f"The task reads {len(refs)} secret(s). These manifests do not show where the pod gets them.",
                            cite("k8s", ctx.main.line)), say, []
    return before, side(True, "No secret value was found in the manifests.", cite("k8s", ctx.main.line)), say, []


@control("disk", "SC-28", "Scratch files are encrypted at rest", MODERATE,
         "Set encrypted = true on the node's root volume in the launch template.",
         "aws ec2 describe-volumes --filters Name=tag:eks:cluster-name,Values={cluster} --query 'Volumes[].Encrypted'")
def _disk(ctx):
    version = str(ctx.tf.value(ctx.service.get("platform_version")) if ctx.service else "LATEST")
    old = re.match(r"1\.[0-3]\.", version)
    before = side(not old, "Fargate encrypts the task's scratch storage itself from platform version 1.4.0." if not old else
                  f"Platform version {version} is older than the one that encrypts scratch storage.",
                  cite("tf", ctx.tf.line_of(ctx.service, "platform_version")) if ctx.service else None)
    say = "Node volumes, which hold container layers and scratch files, are encrypted."
    lt = ctx.launch_template
    if lt is None:
        return before, side(None, "No launch template is in these files."), say, []
    maps = [m for m in lt.get("block_device_mappings") or [] if isinstance(m, dict)]
    if not maps:
        return before, side(None, "The launch template does not describe the volume. The account default decides.",
                            cite("tf", lt.line)), say, []
    for m in maps:
        ebs = nested(m, "ebs") or {}
        encrypted, at = ctx.tf.value(ebs.get("encrypted")), cite("tf", ebs.get("__start_line__", m["__start_line__"]))
        if encrypted is None:
            return before, side(None, "The node volume does not ask for encryption, so an account default decides, and that is "
                                "not in these files. Scratch files land on this volume.", at), say, ["disk"]
        if encrypted not in (True, "true"):
            return before, side(False, "The node volume is not encrypted. Scratch files land on it.", at), say, ["disk"]
        at = cite("tf", ctx.tf.line_of(ebs, "encrypted"))
    return before, side(True, "The node volume is encrypted.", at), say, []


def _env(container, key, name, value_key="value"):
    for e in container.get(key) or []:
        if e.get("name") == name:
            return str(e.get(value_key)).lower(), e.line
    return None, None


@control("fips", "SC-13", "AWS calls use FIPS endpoints", HIGH,
         "Set AWS_USE_FIPS_ENDPOINT to true in the pod, as the task had it.",
         "kubectl get {kind} {name} -n {ns} -o jsonpath='{{.spec.template.spec.containers[*].env}}'")
def _fips(ctx):
    v, line = _env(ctx.ecs_main, "environment", "AWS_USE_FIPS_ENDPOINT")
    before = side(v == "true", "The task sets AWS_USE_FIPS_ENDPOINT." if v == "true" else "The task does not ask for FIPS endpoints.",
                  cite("task", line or ctx.ecs_main.line_of("environment")))
    v, line = _env(ctx.main, "env", "AWS_USE_FIPS_ENDPOINT")
    say = "The application's AWS SDK is told to use FIPS endpoints."
    if v == "true":
        return before, side(True, "The pod sets AWS_USE_FIPS_ENDPOINT.", cite("k8s", line)), say, []
    if ctx.main.get("envFrom"):
        return before, side(None, "The pod loads variables with envFrom. The setting may be there.",
                            cite("k8s", ctx.main.line_of("envFrom"))), say, ["fips"]
    return before, side(False, "The variable did not make it into the manifest, so the SDK picks its default endpoints.",
                        cite("k8s", ctx.main.line_of("env"))), say, ["fips"]


@control("image", "SI-7", "The scanned image is the one that runs", MODERATE,
         "Use the digest from the task definition in the manifest.",
         "kubectl get pods -n {ns} -o jsonpath='{{.items[*].status.containerStatuses[*].imageID}}'")
def _image(ctx):
    old, new = ctx.image_digest(ctx.ecs_main.get("image")), ctx.image_digest(ctx.main.get("image"))
    before = side(bool(old), f"Pinned to sha256:{old[7:19]}..." if old else "The task uses a tag, which can move.",
                  cite("task", ctx.ecs_main.line_of("image")))
    at = cite("k8s", ctx.main.line_of("image"))
    say = "The pod runs the image digest that was scanned and approved."
    if new and old and new != old:
        return before, side(False, "A digest is set, but it is a different image from the one on Fargate.", at), say, ["image"]
    if new:
        return before, side(True, f"Pinned to sha256:{new[7:19]}...", at), say, []
    tag = str(ctx.main.get("image")).rsplit(":", 1)[-1]
    return before, side(False, f"The manifest uses the tag {tag}. A tag can point to another image tomorrow, and the scan "
                        "evidence would no longer match.", at), say, ["image"] if old else []


def _ctx_value(ctx, container, key):
    own = container.get("securityContext") or {}
    return own[key] if key in own else (ctx.pod.get("securityContext") or {}).get(key)


@control("rootfs", "CM-7", "The container cannot change its own files", LOW,
         "Set readOnlyRootFilesystem to true on every container.",
         "kubectl get {kind} {name} -n {ns} -o yaml | grep readOnlyRootFilesystem")
def _rootfs(ctx):
    bad = next((c for c in ctx.ecs_containers if c.get("readonlyRootFilesystem") is not True), None)
    before = side(bad is None, "The root file system is read-only." if bad is None else f"{bad.get('name')} may write to its root "
                  "file system.", cite("task", (bad if bad is not None else ctx.ecs_main).line_of("readonlyRootFilesystem")))
    say = "Every container runs with a read-only root file system."
    for c in ctx.containers:
        if (c.get("securityContext") or {}).get("readOnlyRootFilesystem") is not True:
            return before, side(False, f"Container {c.get('name')} may write to its root file system.", cite("k8s", c.line)), \
                say, ["rootfs"]
    return before, side(True, "Every container has a read-only root file system.",
                        cite("k8s", ctx.main["securityContext"].line_of("readOnlyRootFilesystem"))), say, []


@control("isolation", "SC-39", "Neighbours on the host stay separated", MODERATE,
         "Run as non-root, drop all capabilities, forbid privilege escalation, use the RuntimeDefault seccomp profile and no "
         "host namespaces.",
         "kubectl get {kind} {name} -n {ns} -o yaml | grep -A8 -E 'securityContext|host(Network|PID|IPC)'")
def _isolation(ctx):
    before = side(True, "Each Fargate task has its own kernel. No other workload is on the machine.",
                  cite("task", ctx.task.line_of("requiresCompatibilities")))
    say = "Pods share a node kernel. They run as non-root, without added capabilities or privilege escalation, under the " \
          "runtime's seccomp profile."
    problems, at = [], None
    for key in ("hostNetwork", "hostPID", "hostIPC"):
        if ctx.pod.get(key) is True:
            problems.append(key)
            at = at or cite("k8s", ctx.pod.line_of(key))
    for v in ctx.pod.get("volumes") or []:
        if "hostPath" in v:
            problems.append("a hostPath volume")
            at = at or cite("k8s", v.line)
    fixable = not problems
    for c in ctx.containers:
        own = c.get("securityContext") or {}
        drops = [str(x).upper() for x in (own.get("capabilities") or {}).get("drop") or []]
        tests = [
            (own.get("privileged") is True, "privileged mode", False),
            (_ctx_value(ctx, c, "runAsNonRoot") is not True, "runAsNonRoot is not set", False),
            (own.get("allowPrivilegeEscalation") is not False, "privilege escalation is allowed", True),
            ("ALL" not in drops, "capabilities are not dropped", False),
            ((_ctx_value(ctx, c, "seccompProfile") or {}).get("type") not in ("RuntimeDefault", "Localhost"),
             "no seccomp profile", False),
        ]
        for bad, what, _ in tests:
            if bad:
                problems.append(f"{what} ({c.get('name')})")
                at = at or cite("k8s", c.line)
        fixable = fixable and all(auto for bad, _, auto in tests if bad)
    if problems:
        return before, side(False, "The pod shares a kernel with others, and: " + "; ".join(problems) + ".", at), say, \
            ["escalation"] if fixable else []
    return before, side(True, "The pod now shares a kernel with others. The settings that limit an escape are all set. "
                        "The plan must say that the separation is weaker.", cite("k8s", ctx.main.line_of("securityContext"))), \
        say, [], True


@control("api-public", "AC-17", "The cluster API is not on the internet", HIGH,
         "Set endpoint_public_access to false.",
         "aws eks describe-cluster --name {cluster} --query cluster.resourcesVpcConfig.endpointPublicAccess")
def _api_public(ctx):
    before = side(NEW, "Fargate has no cluster API of your own to expose.")
    say = "The Kubernetes API is reachable only from inside the VPC."
    v = nested(ctx.cluster, "vpc_config") if ctx.cluster is not None else None
    if v is None:
        return before, side(None, "No cluster vpc_config is in these files."), say, []
    at = cite("tf", ctx.tf.line_of(v, "endpoint_public_access"))
    # AWS turns the public endpoint on when nothing is said.
    if ctx.tf.value(v.get("endpoint_public_access")) in (False, "false"):
        return before, side(True, "The public endpoint is off.", at), say, []
    return before, side(False, "The public endpoint is on. That is also the default when nothing is set.", at), say, ["api-public"]


@control("patching", "SI-2", "The host operating system is patched", MODERATE,
         "Let release_version follow the image AWS recommends (an SSM parameter). Write down who applies it and how often.",
         "aws eks describe-nodegroup --cluster-name {cluster} --nodegroup-name {nodegroup} --query nodegroup.releaseVersion")
def _patching(ctx):
    before = side(True, "AWS patches the host under a Fargate task. The plan inherits it.",
                  cite("task", ctx.task.line_of("requiresCompatibilities")))
    say = "Each Terraform run moves the node group to the image AWS recommends. It is applied by ________ every ____ days."
    g = ctx.node_group
    if g is None:
        return before, side(None, "No node group is in these files."), say, []
    if "aws_ssm_parameter" in str(g.get("release_version")):
        return before, side(True, "This becomes your job. The node group follows the image AWS recommends at each Terraform run. "
                            "The plan must name who runs it and how often.", cite("tf", ctx.tf.line_of(g, "release_version"))), \
            say, [], True
    return before, side(None, f"This becomes your job. AWS publishes images for {ctx.tf.value(g.get('ami_type')) or 'the node group'}, "
                        "but you must roll them out. These files do not show who does that, or when.", cite("tf", g.line)), say, []


OPEN = ("lost", "new_gap", "unknown", "already_open")
CAUSED = ("lost", "new_gap", "unknown")


def assess(task_text, tf_text, k8s_text, workload=None):
    return assess_context(Context(task_text, tf_text, k8s_text, workload))


def assess_context(ctx):
    names = {
        "role": ctx.role_name()[0] or "<role>", "ns": ctx.namespace, "name": ctx.workload_name,
        "kind": ctx.workload["kind"].lower(),
        "cluster": ctx.tf.value(ctx.cluster.get("name")) if ctx.cluster is not None else "<cluster>",
        "nodegroup": (ctx.tf.value(ctx.node_group.get("node_group_name")) or "<node group>") if ctx.node_group else "<node group>",
    }
    rows = []
    for id_, number, title, risk, change, evidence, fn in RESULTS:
        got = fn(ctx)
        if got is None:
            continue
        before, after, sentence, fixes = got[:4]
        result = _result(before["held"], after["held"], len(got) > 4)
        rows.append({
            "id": id_, "control": number, "title": title, "risk": risk, "result": result, "fargate": before, "eks": after,
            "sentence": sentence, "change": change, "evidence": evidence.format(**names),
            "fixes": fixes if result in OPEN else [],
        })
    links = connections(ctx)
    return {
        "service": ctx.family, "workload": ctx.workload_name, "workloads": ctx.workloads, "namespace": ctx.namespace,
        "cluster": names["cluster"], "controls": rows, "connections": links, "notes": _notes(ctx),
        **verdict(rows, links),
    }


def _notes(ctx):
    """Things that matter and that these files cannot settle."""
    out = []
    if ctx.tf.has_modules:
        out.append("The Terraform file calls modules. Their contents are not read, so resources inside them count as missing.")
    if ctx.own_groups:
        role = ctx.tf.ref(ctx.cluster.get("role_arn"))[0] if ctx.cluster is not None else None
        if "AmazonEKSVPCResourceController" not in ctx.role_policies(role):
            out.append("Security groups for pods also need the AmazonEKSVPCResourceController policy on the cluster role. "
                       "These files do not show it.")
    if ctx.mounts_secrets():
        out.append("The pod mounts secrets through the Secrets Store CSI driver. The driver, its AWS provider and the sync into "
                   "a Kubernetes Secret must be installed on the cluster. These files do not show them.")
    if ctx.sgp_unresolved:
        out.append("A SecurityGroupPolicy in the manifests names groups by id. The rules behind an id are not in these files.")
    return out


def verdict(rows, links):
    """Blocked connections and High findings stop the move. Lesser ones need a signature."""
    counts = Counter(r["result"] for r in rows)
    caused = [r for r in rows if r["result"] in CAUSED]
    high = [r for r in caused if r["risk"] == HIGH]
    broken = [c for c in links if c["eks"] == "blocked" and c["fargate"] != "blocked"]
    unsure = [c for c in links if c["eks"] == "unknown"]
    if broken or high:
        code = "stop"
    elif caused or unsure:
        code = "accept"
    else:
        code = "ready"
    return {"verdict": code, "counts": {k: counts.get(k, 0) for k in
                                        ("carried", "changed", "lost", "new_ok", "new_gap", "unknown", "already_open", "improved")},
            "high": len(high), "broken": len(broken), "unsure": len(unsure)}
