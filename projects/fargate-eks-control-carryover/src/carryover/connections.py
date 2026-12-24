"""What the service needs to reach, before and after the move."""

from . import net
from .context import cite

# Endpoints used by the node or its agents. The pod itself does not call them.
NODE_SIDE = ("ec2", "ecr.api", "ecr.dkr", "logs", "secretsmanager", "eks", "eks-auth", "sts", "ec2messages",
             "ssm", "ssmmessages", "monitoring", "elasticloadbalancing", "autoscaling", "kms")


def _state(v):
    return {True: "open", False: "blocked", None: "unknown"}[v]


def _row(id_, title, before, after, why, cites, fixes=(), needed=True):
    return {"id": id_, "title": title, "fargate": before, "eks": after, "why": why, "cites": [c for c in cites if c],
            "fixes": list(fixes), "needed": needed}


def pod_out(ctx, port, cidrs, dest_sgs):
    """Pod -> address inside the VPC, through pod or node group, NetworkPolicy, then the target's group."""
    tf = ctx.tf
    if ctx.pod_sgs is None or not cidrs:
        return None, "The security group on the pod's side, or the target's subnet, is not in these files.", []
    who = "the pod's own security group" if ctx.own_groups else "the node security group"
    ok, line = net.sg_allows(tf, ctx.pod_sgs, "egress", port, cidrs=cidrs, groups=dest_sgs or ())
    if not ok:
        return ok, f"No outbound rule in {who} covers port {port}.", [cite("tf", line) if line else None]
    seen = [cite("tf", line)]
    if ctx.enforced:
        ok, at = ctx.policies.allows_cidrs("Egress", cidrs, port)
        if not ok:
            return False, f"The NetworkPolicy blocks port {port} to {', '.join(cidrs)}.", [cite("k8s", at)]
        if at:
            seen.append(cite("k8s", at))
    if dest_sgs is None:
        return None, "The target's security group is not in these files.", seen
    ok, line = net.sg_allows(tf, dest_sgs, "ingress", port, cidrs=ctx.node_cidrs, groups=ctx.pod_sgs)
    if not ok:
        why = (f"The target's security group ({', '.join(dest_sgs)}) does not admit the group {', '.join(ctx.pod_sgs)}. "
               "On EKS a pod arrives with the node's group unless it is given its own.")
        return ok, why, [cite("tf", tf.get("aws_security_group", dest_sgs[0]).line)]
    return True, f"Allowed for security group {', '.join(ctx.pod_sgs)}.", seen + [cite("tf", line)]


def task_out(ctx, port, cidrs, dest_sgs):
    if ctx.task_sgs is None or not cidrs or dest_sgs is None:
        return None
    ok, _ = net.sg_allows(ctx.tf, ctx.task_sgs, "egress", port, cidrs=cidrs, groups=dest_sgs)
    if not ok:
        return ok
    return net.sg_allows(ctx.tf, dest_sgs, "ingress", port, cidrs=ctx.task_cidrs, groups=ctx.task_sgs)[0]


def _dns(ctx):
    why = "Pods ask CoreDNS, which runs as pods in kube-system. "
    before = "open"
    if ctx.enforced:
        ok, line = ctx.policies.allows_dns(ctx.node_cidrs)
        if not ok:
            return _row("dns", "Cluster DNS", before, "blocked", why + "The outbound NetworkPolicy has no rule for port 53, "
                        "so no name resolves. Fargate needed no such rule: security groups do not filter the VPC resolver.",
                        [cite("k8s", line)], ["dns"])
    if ctx.own_groups:
        ok, line = net.sg_allows(ctx.tf, ctx.pod_sgs, "egress", 53, "udp", ctx.node_cidrs, ctx.node_sgs or ())
        back = ctx.node_sgs and net.sg_allows(ctx.tf, ctx.node_sgs, "ingress", 53, "udp", ctx.node_cidrs, ctx.pod_sgs)[0]
        if not ok or not back:
            side = "The pod's security group has no outbound rule" if not ok else "The node security group has no inbound rule"
            return _row("dns", "Cluster DNS", before, "blocked", why + side + " for port 53, so no name resolves. "
                        "Fargate needed no such rule: security groups do not filter the VPC resolver.",
                        [cite("tf", ctx.tf.get("aws_security_group", ctx.pod_sgs[0] if not ok else ctx.node_sgs[0]).line)],
                        ["dns"])
        return _row("dns", "Cluster DNS", before, "open", why + "Port 53 is open to the nodes.", [cite("tf", line)])
    if ctx.pod_sgs is None:
        return _row("dns", "Cluster DNS", before, "unknown", why + "The node security group is not in these files.", [])
    return _row("dns", "Cluster DNS", before, "open", why + "Nothing in these files blocks port 53.", [])


def _balancer(ctx):
    found = ctx.load_balancer()
    if not found or not ctx.port:
        return None
    _, sgs, cidrs = found
    before = net.sg_allows(ctx.tf, ctx.task_sgs, "ingress", ctx.port, cidrs=cidrs, groups=sgs)[0]
    if ctx.pod_sgs is None:
        after, why, line = None, "The node security group is not in these files.", None
    else:
        after, line = net.sg_allows(ctx.tf, ctx.pod_sgs, "ingress", ctx.port, cidrs=cidrs, groups=sgs)
        why = f"Security group {', '.join(ctx.pod_sgs)} {'admits' if after else 'does not admit'} the balancer on port {ctx.port}."
    cites = [cite("tf", line)] if line else []
    if after and ctx.enforced:
        ok, at = ctx.policies.allows_cidrs("Ingress", cidrs, ctx.port)
        if at:
            cites.append(cite("k8s", at))
        if not ok:
            after, why = False, f"The inbound NetworkPolicy does not cover the balancer's subnets {', '.join(cidrs)}."
    return _row("lb", "Load balancer to the app", _state(before), _state(after), why, cites)


def _probe(ctx):
    network = [p for p in ctx.probes() if p[2] in ("httpGet", "tcpSocket", "grpc")]
    if not network:
        execs = [p for p in ctx.probes() if p[2] == "exec"]
        if not execs:
            return None
        return _row("probe", "Health probe", "open", "open", "The probe runs inside the container, as it did on Fargate.",
                    [cite("k8s", execs[0][3].line)])
    c, key, kind, p = network[0]
    at = cite("k8s", c.line_of(key))
    port = net._number((p[kind] or {}).get("port") if isinstance(p[kind], dict) else None, ctx.port or 0)
    if not ctx.own_groups:
        return _row("probe", "Health probe", "open", "open", "The kubelet probes pods on its own node directly.", [at])
    ok, line = net.sg_allows(ctx.tf, ctx.pod_sgs, "ingress", port, cidrs=ctx.node_cidrs, groups=ctx.node_sgs or ())
    if ok:
        return _row("probe", "Health probe", "open", "open", f"The nodes are admitted on port {port}.", [at, cite("tf", line)])
    fixes = ["probe"] if (ctx.ecs_main.get("healthCheck") or {}).get("command") else []
    return _row("probe", "Health probe", "open", "blocked",
                f"The kubelet now has to cross the pod's security group to reach port {port}, and only the load balancer is "
                "admitted. Pods would restart or never turn ready. Fargate ran its health check inside the container.",
                [at], fixes)


def _databases(ctx):
    for d in ctx.databases():
        before = task_out(ctx, d["port"], d["cidrs"], d["sgs"])
        if before is False:
            continue
        after, why, cites = pod_out(ctx, d["port"], d["cidrs"], d["sgs"])
        refused = after is False and "does not admit" in why
        yield _row(f"db-{d['block'].name}", f"Database {d['block'].name}, port {d['port']}", _state(before), _state(after), why,
                   cites, ["sgp", "dbnode"] if refused and not ctx.own_groups else [])


def _services(ctx):
    tf = ctx.tf
    for e in tf.all("aws_vpc_endpoint"):
        service = str(tf.value(e.get("service_name"))).split(".", 3)[-1]
        if service in NODE_SIDE:
            continue
        title = f"AWS service {service}"
        if tf.value(e.get("vpc_endpoint_type")) in (None, "Gateway"):
            before = net.sg_allows(tf, ctx.task_sgs, "egress", 443, prefix=e.name)[0] if ctx.task_sgs else None
            if before is False:
                continue
            after, line = (net.sg_allows(tf, ctx.pod_sgs, "egress", 443, prefix=e.name)
                           if ctx.pod_sgs is not None else (None, None))
            why, cites = "Allowed through the gateway endpoint.", [cite("tf", line) if line else None]
            if not after:
                why = "The outbound security group rules do not cover this gateway endpoint."
            elif ctx.enforced:
                ok, at = ctx.policies.allows_prefix_list(443, ctx.vpc_cidrs)
                if ok is not True:
                    after = ok
                    cites = [cite("k8s", at)]
                    why = ("A gateway endpoint is reached on public address ranges. The security group names them with a prefix "
                           "list. A NetworkPolicy cannot, so the ranges must be typed in and kept current by hand."
                           if ok is False else
                           "The NetworkPolicy opens some ranges outside the VPC. Compare them with "
                           "`aws ec2 describe-prefix-lists`: these files cannot tell if they are complete.")
            yield _row(f"svc-{service}", title, _state(before), _state(after), why, cites)
            continue
        cidrs = net.subnet_cidrs(tf, e.get("subnet_ids"))
        sgs = net.group_names(tf, e.get("security_group_ids"))
        before = task_out(ctx, 443, cidrs, sgs)
        if before is False:
            continue
        after, why, cites = pod_out(ctx, 443, cidrs, sgs)
        yield _row(f"svc-{service}", title, _state(before), _state(after), why, cites)


def _new_service(ctx, id_, service, title, purpose, by_pod):
    """An AWS service nobody needed on Fargate."""
    e = ctx.endpoint(service)
    if e is None:
        if ctx.nat is not None:
            return _row(id_, title, "not needed", "unknown", f"{purpose} There is no VPC endpoint. A NAT gateway may carry it; "
                        "routes are not checked here.", [cite("tf", ctx.nat.line)])
        return _row(id_, title, "not needed", "blocked",
                    f"{purpose} There is no VPC endpoint for {service} and no NAT gateway.", [], [f"ep-{service}"])
    if not by_pod:
        return _row(id_, title, "not needed", "open", f"{purpose} The endpoint is there.", [cite("tf", e.line)])
    ok, why, cites = pod_out(ctx, 443, net.subnet_cidrs(ctx.tf, e.get("subnet_ids")),
                             net.group_names(ctx.tf, e.get("security_group_ids")))
    return _row(id_, title, "not needed", _state(ok), f"{purpose} {why}", [cite("tf", e.line), *cites])


def _mounted_secret(ctx):
    """The CSI driver reads with the pod's role. Without the permission the volume fails and the pod never starts."""
    volume = ctx.mounts_secrets()
    if volume is None:
        return None
    name = ctx.role_name()[0]
    role = ctx.role_block(name) if name else None
    ok = ctx.reads_secrets(role) if name else False
    why = {True: f"{name} may read Secrets Manager.",
           False: f"{name or 'The pod has no role, so it'} lacks secretsmanager:GetSecretValue. The volume would not mount and "
                  "the pod would not start.",
           None: f"The policies of {name} are not all in these files."}[ok]
    return _row("secret", "Secrets Manager, for the mounted secret", "open", _state(ok),
                "On Fargate the execution role fetched the secret. Here the pod's role does. " + why,
                [cite("k8s", volume.line), cite("tf", role.line) if role is not None else None])


def connections(ctx):
    rows = [_balancer(ctx), _probe(ctx), _dns(ctx), *_databases(ctx), *_services(ctx), _mounted_secret(ctx)]
    if ctx.role_name()[2] == "irsa":
        rows.append(_new_service(ctx, "sts", "sts", "STS, for the pod's role",
                                 "The pod trades its service account token for role credentials at STS. "
                                 "On Fargate they came from inside the task.", True))
    if ctx.role_name()[2] == "pod identity":
        rows.append(_new_service(ctx, "eks-auth", "eks-auth", "EKS Auth, for the pod's role",
                                 "The pod identity agent on the node gets role credentials here.", False))
    if ctx.node_group:
        rows.append(_new_service(ctx, "ec2", "ec2", "EC2 API, for the nodes",
                                 "Nodes and the network plugin call it to start and to attach addresses.", False))
    return [r for r in rows if r]
