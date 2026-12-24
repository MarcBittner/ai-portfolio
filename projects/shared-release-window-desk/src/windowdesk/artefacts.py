"""Reads what the pipelines hand over: Terraform plan JSON, CloudFormation change sets, manifests and SQL."""

import json
import re
from dataclasses import dataclass, field

import yaml

from . import kube

COLUMN_NOTE = "release-window/db-columns"

# Deleting one of these loses content or an address that running the pipeline again does not bring back.
KEEPS_DATA = re.compile(
    r"secret|key_vault|kms|queue|topic|bucket|storage|disk|volume|efs|database|_db|dynamodb|rds|sql|redis|elasticache|"
    r"cosmos|public_ip|eip|SQS|SNS|S3|RDS|DynamoDB|KMS|EFS|EIP|Volume|Secret|ElastiCache", re.ASCII)
IDENTIFIERS = ("id", "name", "arn", "url", "fqdn", "endpoint", "address", "repository_url", "bucket", "dns_name",
               "ip_address", "public_ip", "versionless_id", "secret_id", "vault_uri", "primary_blob_endpoint")
MIN_IDENTIFIER = 6


class Unreadable(ValueError):
    pass


@dataclass
class Evidence:
    source: str
    file: str
    line: int
    text: str


@dataclass
class Text:
    """One pasted file, able to point at its own lines."""

    source: str
    file: str
    text: str

    def at(self, pos: int) -> Evidence:
        start = self.text.rfind("\n", 0, pos) + 1
        end = self.text.find("\n", pos)
        end = len(self.text) if end < 0 else end
        if end - start > 200:  # a minified plan is one long line
            start, end = max(start, pos - 40), min(end, pos + 120)
        return Evidence(self.source, self.file, self.text.count("\n", 0, pos) + 1, self.text[start:end].strip())

    def line(self, number: int) -> Evidence:
        lines = self.text.split("\n")
        return Evidence(self.source, self.file, number, lines[number - 1].strip()[:200])

    def find(self, *steps: str) -> Evidence:
        """The place reached by finding each step after the one before it."""
        pos = 0
        for step in steps:
            found = self.text.find(step, pos)
            if found < 0:
                break
            pos = found
        return self.at(pos)


@dataclass
class Obj:
    key: tuple  # cluster, API group, kind, namespace, name
    api: str
    doc: dict
    at: Evidence
    text: Text
    columns: list = field(default_factory=list)

    @property
    def kind(self):
        return self.key[2]

    @property
    def name(self):
        return self.key[4]


@dataclass
class Pool:
    count: int = 0
    cpu: float = 0.0
    memory: float = 0.0
    version: str = ""
    size: str = ""
    sized: bool = True


@dataclass
class Effects:
    """What one change does to the world, whichever tool it is written for."""

    objects: dict = field(default_factory=dict)
    versions: dict = field(default_factory=dict)  # cluster -> (before, after, evidence)
    pools: dict = field(default_factory=dict)  # (cluster, pool) -> (before, after, evidence)
    creates: dict = field(default_factory=dict)  # identifier -> evidence
    deletes: dict = field(default_factory=dict)
    one_way: list = field(default_factory=list)  # (reason, evidence)
    addresses: dict = field(default_factory=dict)  # Terraform address -> evidence
    notes: list = field(default_factory=list)  # (title, detail, evidence)
    unread: list = field(default_factory=list)  # (reason, evidence)


class Lines(dict):
    """A YAML mapping that remembers the line of each key."""

    def __init__(self):
        super().__init__()
        self.lines = {}


def load_yaml(text: Text) -> list:
    loader = yaml.SafeLoader(text.text)
    seen = {}  # holds the nodes themselves, because Python reuses the id of a node it has freed

    def build(item):
        if id(item) in seen:
            raise Unreadable("YAML anchors are not read here. Paste the rendered output instead.")
        seen[id(item)] = item
        if isinstance(item, yaml.MappingNode):
            out = Lines()
            for key, value in item.value:
                if not isinstance(key, yaml.ScalarNode):
                    raise Unreadable("A mapping key is not plain text.")
                out[key.value] = build(value)
                out.lines[key.value] = key.start_mark.line + 1
            return out
        if isinstance(item, yaml.SequenceNode):
            return [build(v) for v in item.value]
        return loader.construct_object(item)

    try:
        docs = []
        while loader.check_node():
            docs.append(build(loader.get_node()))
        return [d for d in docs if d is not None]
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        raise Unreadable(f"Not valid YAML{f' at line {mark.line + 1}' if mark else ''}.") from error
    finally:
        loader.dispose()


def section(doc, *path) -> dict:
    for key in path:
        doc = doc.get(key) if isinstance(doc, dict) else None
    return doc if isinstance(doc, dict) else {}


def read_objects(text: Text, cluster: str) -> list[Obj]:
    out = []
    queue = load_yaml(text)
    while queue:
        doc = queue.pop(0)
        if not isinstance(doc, dict) or not doc.get("apiVersion") or not doc.get("kind"):
            raise Unreadable("Every document needs apiVersion and kind.")
        if doc["kind"] == "List":
            queue = list(doc.get("items") or []) + queue
            continue
        meta = section(doc, "metadata")
        if not meta.get("name"):
            raise Unreadable(f"A {doc['kind']} has no metadata.name.")
        api, kind = str(doc["apiVersion"]), str(doc["kind"])
        key = (cluster, api.rpartition("/")[0], kind, str(meta.get("namespace") or "default"), str(meta["name"]))
        obj = Obj(key, api, doc, text.line(doc.lines["apiVersion"]), text)
        for holder in (meta, section(doc, "spec", "template", "metadata")):
            notes = section(holder, "annotations")
            if notes.get(COLUMN_NOTE):
                where = text.line(notes.lines[COLUMN_NOTE])
                obj.columns += [(c.strip().lower(), where) for c in str(notes[COLUMN_NOTE]).split(",") if c.strip()]
        check_numbers(obj)
        out.append(obj)
    return out


def check_numbers(obj: Obj):
    """Fail while reading, so that no later rule has to guess what a bad number meant."""
    spec = section(obj.doc, "spec")
    try:
        if obj.kind in WORKLOADS:
            replicas(obj)
            requests(obj)
        elif obj.kind == "PodDisruptionBudget":
            for name in ("minAvailable", "maxUnavailable"):
                if spec.get(name) is not None:
                    kube.share(spec[name], 1)
        elif obj.kind == "HorizontalPodAutoscaler":
            int(spec.get("minReplicas") or 1)
        elif obj.kind == "Node":
            size = section(obj.doc, "status", "allocatable")
            kube.quantity(size.get("cpu"))
            kube.quantity(size.get("memory"))
    except (TypeError, ValueError) as error:
        raise Unreadable(f"{obj.kind} {obj.name} has a number that cannot be read: {error}.") from error


WORKLOADS = ("Deployment", "StatefulSet", "DaemonSet", "ReplicaSet")


def replicas(obj: Obj):
    value = section(obj.doc, "spec").get("replicas")
    return None if value is None else int(value)


def requests(obj: Obj) -> tuple[float, float]:
    cpu = memory = 0.0
    for item in section(obj.doc, "spec", "template", "spec").get("containers") or []:
        asked = section(item, "resources", "requests")
        cpu += kube.quantity(asked.get("cpu", 0))
        memory += kube.quantity(asked.get("memory", 0))
    return cpu, memory


# These keys name the Kubernetes object itself, so a match there is a coincidence of names and not a use.
OWN_NAMES = {"labels", "matchLabels", "selector", "name", "namespace", "kind", "apiVersion", "serviceAccountName",
             "secretProviderClass", COLUMN_NOTE}


def strings(value, line=0):
    """Every text value in an object that could point at something outside the cluster."""
    if isinstance(value, dict):
        for key, inner in value.items():
            if key not in OWN_NAMES:
                yield from strings(inner, getattr(value, "lines", {}).get(key, line))
    elif isinstance(value, list):
        for inner in value:
            yield from strings(inner, line)
    elif isinstance(value, str):
        yield value, line


def mentions(name: str) -> re.Pattern:
    return re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(name)}(?![A-Za-z0-9_-])")


def identifiers(values) -> set[str]:
    values = values if isinstance(values, dict) else {}
    return {values[k] for k in IDENTIFIERS if isinstance(values.get(k), str) and len(values[k]) >= MIN_IDENTIFIER}


def first(values, key) -> dict:
    """Terraform writes a nested block as a list of one."""
    block = values.get(key)
    return block[0] if isinstance(block, list) and block and isinstance(block[0], dict) else {}


def pool_of(kind: str, values: dict):
    """(cluster, pool name, Pool) from a node pool resource, or None."""
    if kind == "azurerm_kubernetes_cluster_node_pool":
        cluster = str(values.get("kubernetes_cluster_id") or "").rpartition("/")[2]
        name, version, size = values.get("name"), values.get("orchestrator_version"), values.get("vm_size")
        scaled = values.get("auto_scaling_enabled") or values.get("enable_auto_scaling")
        count = values.get("max_count") if scaled else values.get("node_count")
    elif kind == "azurerm_kubernetes_cluster" and first(values, "default_node_pool"):
        inner = first(values, "default_node_pool")
        cluster = values.get("name")
        name, version, size = inner.get("name"), inner.get("orchestrator_version"), inner.get("vm_size")
        scaled = inner.get("auto_scaling_enabled") or inner.get("enable_auto_scaling")
        count = inner.get("max_count") if scaled else inner.get("node_count")
    elif kind == "aws_eks_node_group":
        cluster, name, version = values.get("cluster_name"), values.get("node_group_name"), values.get("version")
        sizes = values.get("instance_types") or [""]
        size, count = sizes[0], first(values, "scaling_config").get("desired_size")
    else:
        return None
    known = kube.node_size(str(size or "")) or (0, 0)
    return str(cluster), str(name), Pool(int(count or 0), known[0], known[1], str(version or ""), str(size or ""),
                                         bool(known[0]))


def read_plan(doc: dict, text: Text, out: Effects):
    if doc.get("errored") or doc.get("complete") is False:
        raise Unreadable("Terraform marked this plan as errored or incomplete.")
    if not isinstance(doc["resource_changes"], list):
        raise Unreadable("resource_changes is not a list.")
    for item in doc["resource_changes"]:
        change = section(item, "change")
        actions = change.get("actions")
        if not isinstance(actions, list) or not isinstance(item.get("address"), str):
            raise Unreadable("A resource change has no address or no list of actions.")
        if not {"create", "update", "delete"} & set(map(str, actions)):
            continue
        address, kind = item["address"], str(item.get("type") or "")
        steps = (f'"{address}"',)
        out.addresses[address] = text.find(*steps)
        before = change["before"] if isinstance(change.get("before"), dict) else {}
        after = change["after"] if isinstance(change.get("after"), dict) else {}
        old, new = identifiers(before), identifiers(after)
        for name in old - new:
            out.deletes[name] = text.find(*steps, '"before"', json.dumps(name))
        for name in new - old:
            out.creates[name] = text.find(*steps, '"after"', json.dumps(name))
        if "delete" in actions and KEEPS_DATA.search(kind):
            again = "replaces" if "create" in actions else "deletes"
            out.one_way.append((f"It {again} {address}, and what that held does not come back.", out.addresses[address]))
        if kind in ("azurerm_kubernetes_cluster", "aws_eks_cluster") and before and after:
            field_name = "kubernetes_version" if kind.startswith("azurerm") else "version"
            was, now = before.get(field_name), after.get(field_name)
            if was and now and was != now:
                where = text.find(*steps, '"after"', f'"{field_name}"')
                out.versions[str(after.get("name"))] = (kube.minor(was), kube.minor(now), where)
                if kube.minor(was) != kube.minor(now):
                    out.one_way.append((f"A control plane on 1.{kube.minor(now)} is not taken back to 1.{kube.minor(was)}.", where))
        read_pool(kind, before, after, text, steps, "create" in actions and "delete" in actions, out)


def read_pool(kind, before, after, text, steps, replaced, out: Effects):
    was, now = pool_of(kind, before), pool_of(kind, after)
    if not was and not now:
        return
    cluster, name, _ = now or was
    old, new = was[2] if was else None, now[2] if now else None
    if old == new and not replaced:
        return
    key = '"after"'
    wanted = "version" if old and new and old.version != new.version else "count" if old and new else ""
    wanted = {"version": "orchestrator_version" if "azurerm" in kind else "version",
              "count": "node_count" if "azurerm" in kind else "desired_size", "": ""}[wanted]
    where = text.find(*steps, key, f'"{wanted}"') if wanted else out.addresses[steps[0].strip('"')]
    out.pools[(cluster, name)] = (old, new, where, replaced)


def read_changeset(doc: dict, text: Text, out: Effects):
    if not isinstance(doc["Changes"], list):
        raise Unreadable("Changes is not a list.")
    for item in doc["Changes"]:
        change = section(item, "ResourceChange")
        logical, action = change.get("LogicalResourceId"), change.get("Action")
        if not logical or action not in ("Add", "Modify", "Remove", "Import", "Dynamic"):
            raise Unreadable("A change has no logical id or an action this desk does not know.")
        kind, physical = str(change.get("ResourceType") or ""), str(change.get("PhysicalResourceId") or "")
        where = text.find(f'"{logical}"')
        gone = action == "Remove" or (action == "Modify" and str(change.get("Replacement")) == "True")
        if gone:
            for name in {physical, re.split(r"[/:]", physical)[-1]}:
                if len(name) >= MIN_IDENTIFIER:
                    out.deletes[name] = text.find(json.dumps(physical))
            if KEEPS_DATA.search(kind):
                out.one_way.append((f"It removes {logical} ({kind}), and what that held does not come back.", where))
        elif action == "Dynamic" or str(change.get("Replacement")) == "Conditional":
            out.notes.append((f"{logical} may be replaced", "The change set gives it as a possibility. Check which property changed.", where))
        elif action == "Modify" and kind in ("AWS::EKS::Nodegroup", "AWS::EKS::Cluster"):
            out.notes.append((f"{logical}: size and version not shown", "A change set has no new values, so drains and capacity are not checked.", where))


NAME = r'"?[\w$]+"?(?:\."?[\w$]+"?)*'


def rx(pattern: str) -> re.Pattern:
    """SQL words may be apart by any white space, so a space in these patterns stands for all of it."""
    return re.compile(pattern.replace(" ", r"\s+"), re.IGNORECASE)


HARMLESS = rx(
    r"(begin|commit|start transaction|end|set|select|comment|grant|revoke|analyze|vacuum|insert|lock|drop index|reindex|"
    r"create (unique )?index|create (or replace )?view|create sequence|create type|create extension|create schema)\b")


def bare(name: str) -> str:
    return name.replace('"', "").split(".")[-1].lower()


def blank(match) -> str:
    """Hide comments and quoted text but keep every position."""
    return re.sub(r"[^\n]", " ", match[0])


def top_level(text: str):
    """(offset, part) for each comma-separated action that is not inside brackets."""
    depth = start = 0
    for pos, char in enumerate(text + ","):
        depth += (char == "(") - (char == ")")
        if char == "," and depth <= 0:
            yield start, text[start:pos]
            start = pos + 1


def read_sql(text: Text, out: Effects):
    hidden = re.sub(r"--[^\n]*|/\*.*?\*/|'(?:[^']|'')*'|\$(\w*)\$.*?\$\1\$", blank, text.text, flags=re.DOTALL)
    known = 0
    for found in re.finditer(r"[^;]+", hidden):
        body = found[0]
        if not body.strip():
            continue
        start = found.start() + len(body) - len(body.lstrip())
        body, where = body.strip(), text.at(start)
        table = rx(rf"alter table (?:if exists )?(?:only )?({NAME})\s+").match(body)
        if table:
            for offset, action in top_level(body[table.end():]):
                lead = len(action) - len(action.lstrip())
                read_action(bare(table[1]), action.strip(), text.at(start + table.end() + offset + lead), out)
        elif drop := rx(rf"drop table (?:if exists )?({NAME}(?:\s*,\s*{NAME})*)").match(body):
            for name in drop[1].split(","):
                out.deletes[f"db:{bare(name.strip())}.*"] = where
                out.one_way.append((f"It drops table {bare(name.strip())} and its rows.", where))
        elif made := rx(rf"create table (?:if not exists )?({NAME})").match(body):
            out.creates[f"db:{bare(made[1])}.*"] = where
        elif rx(r"(update|delete|truncate)\b").match(body):
            out.one_way.append(("It changes rows in place, and the old values are not kept.", where))
        elif not HARMLESS.match(body):
            out.unread.append((f"This desk does not know what this statement does: {' '.join(body.split())[:60]}", where))
            continue
        known += 1
        if rx(r"create (unique )?index (?!concurrently)").match(body):
            out.notes.append(("Index build blocks writes", "CREATE INDEX without CONCURRENTLY holds writes until it is done.", where))
    if not known and not out.unread:
        raise Unreadable("There is nothing in this file.")


def read_action(table: str, action: str, where: Evidence, out: Effects):
    rename = rx(rf"rename (?:column )?({NAME}) to ({NAME})").match(action)
    if rx(r"(drop constraint|add (constraint|primary|unique|check|foreign)|rename constraint|validate|owner|enable|"
                r"disable|set|reset|attach)\b").match(action):
        return
    if found := rx(rf"drop (?:column )?(?:if exists )?({NAME})").match(action):
        out.deletes[f"db:{table}.{bare(found[1])}"] = where
        out.one_way.append((f"It drops {table}.{bare(found[1])} and the values in it.", where))
    elif found := rx(rf"add (?:column )?(?:if not exists )?({NAME})").match(action):
        out.creates[f"db:{table}.{bare(found[1])}"] = where
        if rx(r"not null").search(action) and not rx(r"default|generated").search(action):
            out.notes.append((f"{table}.{bare(found[1])} is NOT NULL with no default",
                              "The migration fails if the table already has rows.", where))
    elif found := rx(rf"rename to ({NAME})").match(action):
        out.deletes[f"db:{table}.*"], out.creates[f"db:{bare(found[1])}.*"] = where, where
    elif rename:
        out.deletes[f"db:{table}.{bare(rename[1])}"] = where
        out.creates[f"db:{table}.{bare(rename[2])}"] = where
    elif rx(rf"alter (?:column )?{NAME} (?:set data )?type\b").match(action):
        out.one_way.append((f"It rewrites a column of {table} to another type.", where))
    elif not rx(rf"alter (?:column )?{NAME} (set|drop|add)\b").match(action):
        out.unread.append((f"This desk does not know what this does to {table}: {' '.join(action.split())[:60]}", where))


def read_change(change: dict, clusters: set[str]) -> Effects:
    out = Effects()
    for item in change["artefacts"]:
        text = Text(change["id"], item["name"], item["text"])
        try:
            read_one(text, change["cluster"], clusters, out)
        except (Unreadable, ValueError, TypeError, AttributeError) as error:
            reason = str(error) if isinstance(error, Unreadable) else "A value in it has an unexpected form."
            out.unread.append((reason, text.at(0)))
        except RecursionError:
            out.unread.append(("It is nested too deeply to read.", text.at(0)))
    if not change["artefacts"]:
        out.unread.append(("No plan, manifest or migration is attached.", Evidence(change["id"], "", 0, "")))
    return out


def read_one(text: Text, cluster: str, clusters: set[str], out: Effects):
    body = text.text.lstrip()
    if not body:
        raise Unreadable("The file is empty.")
    if body[0] in "{[":
        try:
            doc = json.loads(body)
        except json.JSONDecodeError as error:
            raise Unreadable(f"Not valid JSON at line {error.lineno}.") from error
        if isinstance(doc, dict) and "resource_changes" in doc:
            read_plan(doc, text, out)
        elif isinstance(doc, dict) and "Changes" in doc:
            read_changeset(doc, text, out)
        else:
            raise Unreadable("This JSON is neither `terraform show -json` of a plan nor a CloudFormation change set.")
        for name in {*out.versions, *(c for c, _ in out.pools)} - clusters:
            out.unread.append((f"It changes cluster {name}, and there is no live state for that cluster here.", text.at(0)))
    elif re.search(r"^\s*(-\s*)?apiVersion\s*:", text.text, re.MULTILINE):
        if cluster not in clusters:
            raise Unreadable(f"There is no live state for cluster '{cluster}'.")
        for obj in read_objects(text, cluster):
            out.objects[obj.key] = obj
    else:
        read_sql(text, out)
