"""Read `terraform show -json` output into the few facts that decide what survives an audit.

A new plan leaves ids and ARNs unknown, so links between resources are read from the
references in `configuration` when the planned value is missing.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field

from .iam import Statement, statements

MAX_RESOURCES = 1000


class PlanError(ValueError):
    pass


@dataclass
class Resource:
    address: str
    type: str
    values: dict
    expressions: dict
    account: str
    module: str


@dataclass
class Bucket:
    key: str
    name: str
    account: str
    versioned: bool = False
    lock_mode: str | None = None
    lock_days: int = 0
    expiry_days: int | None = None
    policy: list[Statement] | None = field(default_factory=list)
    kms: str | None = None
    phi: bool = False


@dataclass
class Key:
    key: str
    account: str
    policy: list[Statement] | None = field(default_factory=list)


@dataclass
class Trail:
    name: str
    account: str
    logging: bool
    multi_region: bool
    global_events: bool
    validation: bool
    data_values: list[str]
    bucket: str | None
    kms: str | None
    # What the selectors leave out of management events: "" is nothing, None is all of them.
    management_gap: str | None = ""


@dataclass
class Source:
    name: str
    account: str
    log_types: list[str] = field(default_factory=list)


@dataclass
class Route:
    group: str
    pattern: str
    stream: str | None
    stream_account: str
    bucket: str | None


@dataclass
class Role:
    name: str
    account: str
    statements: list[Statement] = field(default_factory=list)
    unknown: bool = False


@dataclass
class Facts:
    trail: Trail | None
    clusters: list[Source]
    log_groups: dict[str, Source]
    app_groups: list[str]
    routes: dict[str, Route]
    buckets: dict[str, Bucket]
    keys: dict[str, Key]
    phi: list[str]
    roles: dict[str, Role]
    scps: list[Statement]
    workload: str
    account_ids: dict[str, str]
    notes: list[str]


def _walk(module: dict, config: dict, prefix: str, passed: dict, out: list[Resource]) -> None:
    configured = {r["address"]: r for r in config.get("resources", [])}
    for r in module.get("resources", []):
        if r.get("mode", "managed") != "managed":
            continue
        local = r["address"][len(prefix):]
        cfg = configured.get(re.sub(r"\[[^\]]*\]", "", local), {})
        provider = str(cfg.get("provider_config_key", "aws")).split(":")[-1]
        expressions = dict(cfg.get("expressions", {}))
        for name, expr in expressions.items():
            expressions[name] = _through_variables(expr, passed)
        out.append(Resource(r["address"], r["type"], r.get("values") or {}, expressions, provider, prefix))
    for child in module.get("child_modules", []):
        name = re.sub(r"\[[^\]]*\]", "", child["address"][len(prefix):]).removeprefix("module.")
        call = config.get("module_calls", {}).get(name, {})
        inputs = {f"var.{k}": v for k, v in call.get("expressions", {}).items()}
        parent = {k: [prefix + ref for ref in v.get("references", [])] for k, v in inputs.items()}
        _walk(child, call.get("module", {}), child["address"] + ".", parent, out)


def _through_variables(expr, passed: dict):
    if isinstance(expr, list):
        return [_through_variables(e, passed) for e in expr]
    if not isinstance(expr, dict):
        return expr
    if "references" in expr:
        outer = [o for ref in expr["references"] for o in passed.get(ref, [])]
        return {**expr, "outer": outer} if outer else expr
    return {k: _through_variables(v, passed) for k, v in expr.items()}


class _Index:
    def __init__(self, resources: list[Resource]):
        self.resources = resources
        self.by_address = {r.address: r for r in resources}

    def of(self, *types: str) -> list[Resource]:
        return [r for r in self.resources if r.type in types]

    def link(self, res: Resource, path: tuple, kind: str, *names: str) -> Resource | None:
        """The resource of type `kind` that the attribute at `path` points to."""
        value, expr = res.values, res.expressions
        for step in path:
            if isinstance(step, int):
                value = value[step] if isinstance(value, list) and len(value) > step else None
                expr = expr[step] if isinstance(expr, list) and len(expr) > step else {}
            else:
                value = value.get(step) if isinstance(value, dict) else None
                expr = expr.get(step, {}) if isinstance(expr, dict) else {}
        if isinstance(value, str):
            for other in self.of(kind):
                for attr in (*names, "arn", "id"):
                    mine = other.values.get(attr)
                    if isinstance(mine, str) and (value == mine or value == f"arn:aws:s3:::{mine}"):
                        return other
        refs = []
        if isinstance(expr, dict):
            refs = [res.module + r for r in expr.get("references", [])] + expr.get("outer", [])
        for ref in refs:
            for other in self.of(kind):
                bare = re.sub(r"\[[^\]]*\]$", "", other.address)
                if any(ref == a or ref.startswith(a + ".") for a in (other.address, bare)):
                    return other
        return None


def _merge_region_aliases(resources: list[Resource], providers: dict, notes: list[str]) -> None:
    """An alias is another account only if it brings its own credentials."""
    merged = set()
    for r in resources:
        if r.account == "aws":
            continue
        settings = providers.get(r.account, {}).get("expressions", {})
        if not set(settings) & {"assume_role", "profile", "allowed_account_ids"}:
            merged.add(r.account)
            r.account = "aws"
    for alias in sorted(merged):
        notes.append(f"Provider {alias} brings no role or profile of its own, so it is treated as the "
                     "same account. A region is not a boundary.")


def _block(values: dict, name: str) -> dict:
    block = values.get(name)
    return block[0] if isinstance(block, list) and block and isinstance(block[0], dict) else {}


def _policy(res: Resource, attribute: str, source: str) -> list[Statement] | None:
    """Statements, [] when nothing is configured, None when configured but not in the plan."""
    text = res.values.get(attribute)
    if isinstance(text, str) and text.strip():
        try:
            return statements(json.loads(text), source)
        except (ValueError, AttributeError):
            return None
    return None if attribute in res.expressions else []


def _management_gap(values: dict) -> str | None:
    basic, advanced = values.get("event_selector") or [], values.get("advanced_event_selector") or []
    if advanced:
        gap = None
        for selector in advanced:
            fields = {f.get("field"): f for f in selector.get("field_selector") or []}
            if "Management" in (fields.get("eventCategory", {}).get("equals") or []):
                narrowed = sorted(str(f) for f in set(fields) - {"eventCategory"})
                if not narrowed:
                    return ""
                gap = f"some management events (its selector narrows {', '.join(narrowed)})"
        return gap
    if not basic:
        return ""  # CloudTrail records all management events by default
    kept, excluded = set(), []
    for selector in basic:
        if selector.get("include_management_events") is not False:
            kept.add(selector.get("read_write_type") or "All")
            excluded += [str(x) for x in selector.get("exclude_management_event_sources") or []]
    if not kept:
        return None
    if excluded:
        return f"management events of {', '.join(sorted(set(excluded)))}"
    if "All" in kept or {"ReadOnly", "WriteOnly"} <= kept:
        return ""
    return f"management events other than {kept.pop()}"


def extract(plan) -> Facts:
    if not isinstance(plan, dict) or not isinstance(plan.get("planned_values"), dict):
        raise PlanError("This is not a plan. Paste the output of: terraform show -json <planfile>.")
    try:
        return _extract(plan)
    except PlanError:
        raise
    except (AttributeError, TypeError, KeyError, ValueError, IndexError, RecursionError) as exc:
        raise PlanError(f"The plan has a shape this tool cannot read ({type(exc).__name__}).") from exc


def _extract(plan: dict) -> Facts:
    resources: list[Resource] = []
    root = plan["planned_values"].get("root_module", {})
    configuration = plan.get("configuration", {})
    _walk(root, configuration.get("root_module", {}), "", {}, resources)
    if not resources:
        raise PlanError("The plan holds no resources to trace.")
    if len(resources) > MAX_RESOURCES:
        raise PlanError(f"More than {MAX_RESOURCES} resources. Trace the audit logging stack on its own.")
    notes: list[str] = []
    _merge_region_aliases(resources, configuration.get("provider_config", {}), notes)
    ix = _Index(resources)

    ids: Counter[tuple[str, str]] = Counter()
    scp_accounts = set()
    for r in resources:
        delivery = _block(r.values, "extended_s3_configuration")
        for value in (r.values.get("role_arn"), delivery.get("role_arn")):
            if isinstance(value, str) and (m := re.match(r"arn:aws:iam::(\d{12}):", value)):
                ids[r.account, m[1]] += 1
        if r.type == "aws_organizations_policy_attachment":
            target = str(r.values.get("target_id") or "")
            if re.fullmatch(r"\d{12}", target):
                scp_accounts.add(target)
        if r.type == "aws_iam_role":
            for number in re.findall(r"arn:aws:iam::(\d{12}):", str(r.values.get("assume_role_policy"))):
                ids[r.account, number] += 1

    keys: dict[str, Key] = {}
    for r in ix.of("aws_kms_key"):
        keys[r.address] = Key(r.address, r.account, _policy(r, "policy", f"{r.address} key policy"))
    for r in ix.of("aws_kms_key_policy"):
        if key := ix.link(r, ("key_id",), "aws_kms_key", "key_id"):
            keys[key.address].policy = _policy(r, "policy", f"{r.address}")

    buckets: dict[str, Bucket] = {}
    for r in ix.of("aws_s3_bucket"):
        name = r.values.get("bucket") or r.address
        tags = {**(r.values.get("tags") or {}), **(r.values.get("tags_all") or {})}
        buckets[r.address] = Bucket(r.address, str(name), r.account,
                                    phi=str(tags.get("DataClass", "")).lower() == "phi")

    def bucket_of(r: Resource, path: tuple = ("bucket",)) -> Bucket | None:
        found = ix.link(r, path, "aws_s3_bucket", "bucket")
        return buckets[found.address] if found else None

    for r in ix.of("aws_s3_bucket_versioning"):
        if b := bucket_of(r):
            b.versioned = _block(r.values, "versioning_configuration").get("status") == "Enabled"
    for r in ix.of("aws_s3_bucket_object_lock_configuration"):
        if b := bucket_of(r):
            rule = _block(_block(r.values, "rule"), "default_retention")
            b.lock_mode = rule.get("mode")
            b.lock_days = int(rule.get("days") or 0) or 365 * int(rule.get("years") or 0)
            b.versioned = True  # AWS refuses Object Lock without versioning
    for r in ix.of("aws_s3_bucket_lifecycle_configuration"):
        if b := bucket_of(r):
            for rule in r.values.get("rule") or []:
                days = _block(rule, "expiration").get("days")
                if rule.get("status") == "Enabled" and days:
                    b.expiry_days = min(int(days), b.expiry_days or int(days))
    for r in ix.of("aws_s3_bucket_policy"):
        if b := bucket_of(r):
            b.policy = _policy(r, "policy", f"{r.address}")
    for r in ix.of("aws_s3_bucket_server_side_encryption_configuration"):
        if b := bucket_of(r):
            path = ("rule", 0, "apply_server_side_encryption_by_default", 0, "kms_master_key_id")
            if key := ix.link(r, path, "aws_kms_key", "key_id"):
                b.kms = key.address

    trail = None
    trails = ix.of("aws_cloudtrail")
    if trails:
        r = trails[0]
        if len(trails) > 1:
            notes.append(f"{len(trails)} trails in the plan. Only {r.address} is traced.")
        data = []
        for selector in r.values.get("event_selector") or []:
            if selector.get("read_write_type", "All") == "All":
                for d in selector.get("data_resource") or []:
                    if d.get("type") == "AWS::S3::Object":
                        data += [str(v) for v in d.get("values") or []]
        for selector in r.values.get("advanced_event_selector") or []:
            fields = {f.get("field"): f for f in selector.get("field_selector") or []}
            if "AWS::S3::Object" in (fields.get("resources.type", {}).get("equals") or []):
                if set(fields) <= {"eventCategory", "resources.type"}:
                    data.append("arn:aws:s3")
                else:
                    notes.append("A narrowed advanced event selector was not counted as covering PHI.")
        dest = bucket_of(r, ("s3_bucket_name",))
        key = ix.link(r, ("kms_key_id",), "aws_kms_key", "key_id")
        trail = Trail(
            str(r.values.get("name") or r.address), r.account,
            r.values.get("enable_logging", True) is not False,
            bool(r.values.get("is_multi_region_trail")),
            r.values.get("include_global_service_events", True) is not False,
            bool(r.values.get("enable_log_file_validation")),
            data, dest.key if dest else None, key.address if key else None, _management_gap(r.values),
        )

    clusters = [
        Source(str(r.values.get("name") or r.address), r.account,
               [str(t) for t in r.values.get("enabled_cluster_log_types") or []])
        for r in ix.of("aws_eks_cluster")
    ]
    log_groups, app_groups, group_of = {}, [], {}
    for r in ix.of("aws_cloudwatch_log_group"):
        name = str(r.values.get("name") or r.address)
        log_groups[name] = Source(name, r.account)
        group_of[r.address] = name
        if str((r.values.get("tags") or {}).get("AuditSource", "")).lower() == "application":
            app_groups.append(name)

    routes: dict[str, Route] = {}
    for r in ix.of("aws_cloudwatch_log_subscription_filter"):
        found = ix.link(r, ("log_group_name",), "aws_cloudwatch_log_group", "name")
        group = group_of[found.address] if found else r.values.get("log_group_name")
        if not isinstance(group, str):
            continue
        stream = ix.link(r, ("destination_arn",), "aws_kinesis_firehose_delivery_stream", "name")
        dest = None
        if stream:
            dest = bucket_of(stream, ("extended_s3_configuration", 0, "bucket_arn"))
        route = Route(group, str(r.values.get("filter_pattern") or ""),
                      str(stream.values.get("name")) if stream else None,
                      stream.account if stream else r.account, dest.key if dest else None)
        # Two filters on one group: the unfiltered one carries everything.
        if group not in routes or routes[group].pattern:
            routes[group] = route

    managed = {r.address: r for r in ix.of("aws_iam_policy")}
    roles: dict[str, Role] = {}
    role_of = {}
    for r in ix.of("aws_iam_role"):
        name = str(r.values.get("name") or r.address)
        roles[name] = Role(name, r.account)
        role_of[r.address] = name
        for inline in r.values.get("inline_policy") or []:
            if inline.get("policy"):
                roles[name].statements += statements(json.loads(inline["policy"]), r.address)
    for r in ix.of("aws_iam_role_policy", "aws_iam_role_policy_attachment"):
        found = ix.link(r, ("role",), "aws_iam_role", "name")
        role = roles.get(role_of[found.address] if found else r.values.get("role"))
        if not role:
            continue
        if r.type == "aws_iam_role_policy":
            doc = _policy(r, "policy", r.address)
        else:
            arn = str(r.values.get("policy_arn") or "")
            policy = ix.link(r, ("policy_arn",), "aws_iam_policy", "name")
            if policy:
                doc = _policy(managed[policy.address], "policy", policy.address)
            elif arn.endswith(":policy/AdministratorAccess"):
                doc = statements({"Statement": {"Effect": "Allow", "Action": "*", "Resource": "*"}},
                                 "AdministratorAccess")
            else:
                doc = None
        if doc is None:
            role.unknown = True
        else:
            role.statements += doc

    sources = [*(c.account for c in clusters), *([trail.account] if trail else []), "aws"]
    workload = sources[0]
    account_ids: dict[str, str] = {}
    for (account, number), _ in ids.most_common():
        account_ids.setdefault(account, number)
    if workload not in account_ids and len(scp_accounts) == 1:
        account_ids[workload] = next(iter(scp_accounts))
        notes.append(f"The platform account id {account_ids[workload]} was taken from the service control "
                     "policy target. Nothing else in the plan shows it.")
    ours = account_ids.get(workload)

    attached: dict[str, set[str]] = {}
    for r in ix.of("aws_organizations_policy_attachment"):
        if found := ix.link(r, ("policy_id",), "aws_organizations_policy", "name"):
            attached.setdefault(found.address, set()).add(str(r.values.get("target_id") or "a target "
                                                              "the plan does not show yet"))
    scps: list[Statement] = []
    for r in ix.of("aws_organizations_policy"):
        if r.values.get("type", "SERVICE_CONTROL_POLICY") != "SERVICE_CONTROL_POLICY":
            continue
        if r.address not in attached:
            notes.append(f"{r.address} is not attached to any target in this plan, so it protects nothing.")
            continue
        targets = attached[r.address]
        if ours not in targets:
            wider = sorted(x for x in targets if not re.fullmatch(r"\d{12}", x))
            if not wider:
                notes.append(f"{r.address} is attached to {', '.join(sorted(targets))}, which is not the "
                             "platform account, so it was not counted.")
                continue
            notes.append(f"{r.address} is attached to {', '.join(wider)}. The trace assumes the platform "
                         "account is under it. Check that.")
        doc = _policy(r, "content", r.address)
        if doc is None:
            notes.append(f"{r.address} content is not in the plan and was not counted.")
        scps += doc or []

    if workload not in account_ids:
        account_ids[workload] = "111111111111"
        # Without the id, a grant to a numbered account may or may not be a grant to the attacker.
        unsure = [b for b in buckets.values() if any(
            st.effect == "Allow" and any(re.search(r"\d{12}", p) for p in st.principals or ())
            for st in b.policy or [])]
        for b in unsure:
            b.policy = None
        if unsure:
            notes.append("The plan does not show the platform account id, so bucket grants to numbered "
                         "accounts are reported as unverified.")
    if len(roles) > 200 or len(log_groups) + len(buckets) + len(clusters) > 200 or len(app_groups) > 20 \
            or len(clusters) > 10 or len(scps) + sum(len(r.statements) for r in roles.values()) \
            + sum(len(b.policy or []) for b in buckets.values()) > 600:
        raise PlanError("Too many sources or policy statements for one trace. "
                        "Trace the audit logging stack on its own.")
    if not any(b.phi for b in buckets.values()):
        notes.append('No bucket is tagged DataClass = "phi", so object-level events are not traced.')
    if not app_groups:
        notes.append('No log group is tagged AuditSource = "application", so application events are '
                     "not traced.")
    return Facts(trail, clusters, log_groups, app_groups, routes, buckets, keys,
                 [b.key for b in buckets.values() if b.phi], roles, scps, workload, account_ids, notes)
