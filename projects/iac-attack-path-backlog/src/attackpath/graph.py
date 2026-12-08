"""Attacker moves between resources, and every path from the internet to sensitive data."""

from __future__ import annotations

from dataclasses import dataclass

from .repo import ADMIN_PORTS, DB_PORTS, SENSITIVE, Repo, as_list

INTERNET = "internet"
MAX_HOPS = 6
MAX_PATHS = 50


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    how: str
    technique: str
    needs: tuple[str, ...] = ()  # finding keys this move depends on; empty means it is by design


def _matches(repo: Repo, resource_value, target: str) -> bool:
    return any(v == "*" for v in as_list(resource_value)) or target in repo.refs(resource_value)


def _grants(statement: dict, *wanted: str) -> bool:
    actions = [str(a).lower() for a in as_list(statement.get("Action", []))]
    return any(a == "*" or a == w or (a.endswith("*") and w.startswith(a[:-1])) for a in actions for w in wanted)


def bucket_is_public(repo: Repo, bucket: str) -> bool:
    acl_public = any(
        bucket in repo.refs(b.attrs.get("bucket")) and str(b.attrs.get("acl", "")).startswith("public")
        for _, b in repo.of("aws_s3_bucket_acl")
    ) or str(repo.resources[bucket].attrs.get("acl", "")).startswith("public")
    return acl_public and not block_public_access(repo, bucket)


def block_public_access(repo: Repo, bucket: str) -> bool:
    flags = ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")
    return any(
        bucket in repo.refs(b.attrs.get("bucket")) and all(b.attrs.get(f) is True for f in flags)
        for _, b in repo.of("aws_s3_bucket_public_access_block")
    )


def edges(repo: Repo) -> list[Edge]:
    out: list[Edge] = []
    computes = [a for t in ("aws_instance", "aws_lambda_function") for a, _ in repo.of(t)]

    for address, block in repo.of("aws_instance"):
        if block.attrs.get("associate_public_ip_address") is True:
            for group in repo.groups_of(address):
                ports = repo.open_ports(group, ADMIN_PORTS)
                if ports:
                    out.append(Edge(INTERNET, address, f"brute-force or reuse a stolen key on open port {ports[0]}",
                                    "T1133 External Remote Services", (f"admin-port:{group}",)))
                if repo.open_ports(group, (80, 443)):
                    out.append(Edge(INTERNET, address, "exploit the public web app (SSRF, RCE)",
                                    "T1190 Exploit Public-Facing Application"))
    for _, block in repo.of("aws_lambda_function_url"):
        if block.attrs.get("authorization_type") != "NONE":
            continue
        for fn in repo.refs(block.attrs.get("function_name")):
            how, technique = "call the unauthenticated function URL", "T1190 Exploit Public-Facing Application"
            if repo.calls_a_model(fn):
                how = "prompt-inject the assistant through its unauthenticated URL"
                technique = "ATLAS AML.T0051 LLM Prompt Injection"
            out.append(Edge(INTERNET, fn, how, technique, (f"open-url:{fn}",)))

    for address in repo.sensitive():
        if address.startswith("aws_s3_bucket.") and bucket_is_public(repo, address):
            out.append(Edge(INTERNET, address, "list and download the public bucket",
                            "T1530 Data from Cloud Storage", (f"public-bucket:{address}",)))
        if address.startswith("aws_db_instance.") and repo.resources[address].attrs.get("publicly_accessible") is True:
            for group in repo.groups_of(address):
                if repo.open_ports(group, DB_PORTS):
                    out.append(Edge(INTERNET, address, "connect to the database port from anywhere",
                                    "T1190 Exploit Public-Facing Application",
                                    (f"public-db:{address}", f"open-db-port:{group}")))

    for compute in computes:
        role = repo.role_of(compute)
        if not role:
            continue
        options = repo.resources[compute].child("metadata_options")
        if compute.startswith("aws_instance.") and (not options or options.attrs.get("http_tokens") != "required"):
            out.append(Edge(compute, role, "read role credentials from instance metadata (IMDSv1)",
                            "T1552.005 Cloud Instance Metadata API", (f"imdsv1:{compute}",)))
        else:
            out.append(Edge(compute, role, "code running here acts with this role", "T1078.004 Valid Cloud Accounts"))

    for role, _ in repo.of("aws_iam_role"):
        for policy, statement in repo.statements(role):
            resource = statement.get("Resource", [])
            broad = any(v == "*" for v in as_list(resource))
            needs = (f"wildcard-iam:{policy}",) if broad else ()
            for target in repo.sensitive():
                bucket = target.startswith("aws_s3_bucket.") and _grants(statement, "s3:getobject")
                if bucket and _matches(repo, resource, target):
                    out.append(Edge(role, target, "read every object the policy allows", "T1530 Data from Cloud Storage", needs))
                if (target.startswith("aws_secretsmanager_secret.") and _grants(statement, "secretsmanager:getsecretvalue")
                        and _matches(repo, resource, target)):
                    out.append(Edge(role, target, "read the secret value", "T1555.006 Cloud Secrets Management Stores", needs))

    for target in repo.sensitive():
        if not target.startswith("aws_db_instance."):
            continue
        for compute in computes:
            if target in repo.db_passwords(compute):
                out.append(Edge(compute, target, "use the database password found in the workload's configuration",
                                "T1552.001 Credentials In Files", (f"plain-secret:{compute}",)))
        for _, block in repo.of("aws_secretsmanager_secret_version"):
            if target in repo.refs(block.attrs.get("secret_string")):
                for parent in repo.refs(block.attrs.get("secret_id")):
                    out.append(Edge(parent, target, "log in with the credentials held in the secret", "T1078 Valid Accounts"))
    return list(dict.fromkeys(out))


def paths(repo: Repo) -> list[list[Edge]]:
    graph: dict[str, list[Edge]] = {}
    for edge in edges(repo):
        graph.setdefault(edge.src, []).append(edge)
    for src, out in graph.items():
        merged: dict[str, Edge] = {}
        for e in out:
            prior = merged.get(e.dst)
            merged[e.dst] = e if not prior else Edge(src, e.dst, f"{prior.how} or {e.how}",
                                                     f"{prior.technique} / {e.technique}", prior.needs + e.needs)
        graph[src] = list(merged.values())
    goals = set(repo.sensitive())
    found: list[list[Edge]] = []

    def walk(node: str, trail: list[Edge], seen: set[str]) -> None:
        if len(found) >= MAX_PATHS or len(trail) >= MAX_HOPS:
            return
        for edge in graph.get(node, []):
            if edge.dst in seen:
                continue
            if edge.dst in goals:
                found.append([*trail, edge])
            walk(edge.dst, [*trail, edge], seen | {edge.dst})

    walk(INTERNET, [], {INTERNET})
    found.sort(key=lambda p: (-SENSITIVE[repo.data_class(p[-1].dst)], len(p)))
    return found
