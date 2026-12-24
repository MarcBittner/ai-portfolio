"""Read IAM roles, cluster files, the access log and the inventory, or say what is wrong."""
import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import date

import yaml

MAX_TEXT = {"IAM roles": 300_000, "Cluster files": 200_000, "Access log": 1_200_000, "Inventory": 50_000}
MAX_ROLES, MAX_DOCS, MAX_ROWS, MAX_JEWELS = 150, 300, 8000, 8
UNTRUSTED = "security.example/reads-untrusted-text"
OWNER = "security.example/owner"
IRSA = "eks.amazonaws.com/role-arn"
POD_AT = {"Pod": ("spec",), "CronJob": ("spec", "jobTemplate", "spec", "template", "spec"),
          **{k: ("spec", "template", "spec") for k in ("Deployment", "StatefulSet", "DaemonSet", "Job")}}


class BadInput(ValueError):
    pass


@dataclass(frozen=True)
class Use:
    day: date
    workload: str
    identity: str
    action: str
    resource: str
    count: int


@dataclass(frozen=True)
class Workload:
    name: str
    kind: str
    account: str
    reads_untrusted: str


@dataclass
class World:
    iam: dict[str, dict]
    cluster: list[dict]
    log: list[Use]
    jewels: dict[str, dict]
    credentials: list[dict]
    workloads: dict[str, Workload] = field(default_factory=dict)
    accounts: set[str] = field(default_factory=set)
    warnings: list[str] = field(default_factory=list)

    def iam_text(self) -> str:
        return json.dumps({"RoleDetailList": list(self.iam.values())}, indent=1) + "\n"

    def cluster_text(self) -> str:
        return yaml.safe_dump_all(self.cluster, sort_keys=False)


class _Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        # A few lines of nested aliases can grow to gigabytes.
        if self.check_event(yaml.AliasEvent):
            raise BadInput(f"line {self.peek_event().start_mark.line + 1}: YAML aliases (*name) are not read here.")
        return super().compose_node(parent, index)


def _yaml(text: str, what: str) -> list:
    try:
        return [d for d in yaml.load_all(text, _Loader) if d is not None]  # noqa: S506 (a SafeLoader)
    except BadInput as exc:
        raise BadInput(f"{what}, {exc}") from None
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f", line {mark.line + 1}" if mark else ""
        raise BadInput(f"{what}{where}: not valid YAML. {getattr(exc, 'problem', None) or ''}".strip()) from None
    except (RecursionError, ValueError, TypeError):
        raise BadInput(f"{what}: cannot be read as YAML.") from None


def many(value) -> list:
    return value if isinstance(value, list) else [] if value is None else [value]


def statements(role: dict) -> list[tuple[int, int, dict]]:
    return [(p, s, st) for p, policy in enumerate(role["RolePolicyList"])
            for s, st in enumerate(policy["PolicyDocument"]["Statement"])]


def _policy(doc, where: str, trust: bool, warnings: list[str]) -> dict:
    if not isinstance(doc, dict):
        raise BadInput(f"{where}: the policy document must be JSON, not text.")
    doc["Statement"] = many(doc.get("Statement"))
    for i, st in enumerate(doc["Statement"], 1):
        at = f"{where}, statement {i}"
        if not isinstance(st, dict) or st.get("Effect") not in ("Allow", "Deny"):
            raise BadInput(f"{at}: Effect must be Allow or Deny.")
        for key in ("NotAction", "NotResource", "NotPrincipal"):
            if key in st:
                raise BadInput(f"{at}: {key} is not read here. Write it as a list of what is allowed.")
        for key in ("Action",) if trust else ("Action", "Resource"):
            values = many(st.get(key))
            if not values or not all(isinstance(v, str) for v in values):
                raise BadInput(f"{at}: {key} must be a text or a list of texts.")
        if trust and not isinstance(st.get("Principal"), (dict, str)):
            raise BadInput(f"{at}: Principal is missing.")
        if not isinstance(st.get("Condition", {}), dict):
            raise BadInput(f"{at}: Condition must be a map.")
        if st["Effect"] == "Deny":
            warnings.append(f"{at} is a Deny. It is not counted, so the real reach may be smaller.")
        elif "Condition" in st and not trust:
            warnings.append(f"{at} has a Condition. It is read as if the condition were met.")
    return doc


def _iam(text: str, warnings: list[str]) -> dict[str, dict]:
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as exc:
        where = f", line {exc.lineno}" if isinstance(exc, json.JSONDecodeError) else ""
        raise BadInput(f"IAM roles{where}: not valid JSON.") from None
    roles = data.get("RoleDetailList") if isinstance(data, dict) else None
    if not isinstance(roles, list) or not roles:
        raise BadInput("IAM roles: needs RoleDetailList, as aws iam get-account-authorization-details writes it.")
    if len(roles) > MAX_ROLES:
        raise BadInput(f"IAM roles: more than {MAX_ROLES} roles.")
    out = {}
    for r in roles:
        name = r.get("RoleName") if isinstance(r, dict) else None
        if not isinstance(name, str) or not re.fullmatch(r"[\w+=,.@-]{1,64}", name) or not isinstance(r.get("Arn"), str):
            raise BadInput("IAM roles: each role needs RoleName and Arn.")
        if name in out:
            raise BadInput(f"IAM role {name} appears twice.")
        if r.get("AttachedManagedPolicies"):
            raise BadInput(f"IAM role {name} has attached managed policies. Their text is not in this file, so the answer would "
                           "look too good. Put them inline first.")
        r["AssumeRolePolicyDocument"] = _policy(r.get("AssumeRolePolicyDocument"), f"IAM role {name}, trust", True, warnings)
        for st in r["AssumeRolePolicyDocument"]["Statement"]:
            principal = st["Principal"]
            if st["Effect"] == "Allow" and "*" in (many(principal.get("AWS")) if isinstance(principal, dict) else [principal]):
                raise BadInput(f"IAM role {name} trusts everybody (*), so every role here could become it. "
                               "Name who may use it first.")
        r["RolePolicyList"] = many(r.get("RolePolicyList"))
        for p in r["RolePolicyList"]:
            if not isinstance(p, dict):
                raise BadInput(f"IAM role {name}: each policy needs PolicyName and PolicyDocument.")
            p["PolicyDocument"] = _policy(p.get("PolicyDocument"), f"IAM role {name}", False, warnings)
        tags = many(r.get("Tags"))
        if not all(isinstance(t, dict) for t in tags):
            raise BadInput(f"IAM role {name}: Tags must be a list of Key and Value.")
        out[name] = r
    return out


def namespace(doc: dict) -> str:
    return doc["metadata"].get("namespace") or "default"


def pod_spec(doc: dict):
    for key in POD_AT.get(doc["kind"], ("spec",)):
        doc = doc.get(key) if isinstance(doc, dict) else None
    return doc


def _cluster(text: str) -> list[dict]:
    docs = _yaml(text, "Cluster files")
    if len(docs) > MAX_DOCS:
        raise BadInput(f"Cluster files: more than {MAX_DOCS} resources.")
    for n, d in enumerate(docs, 1):
        meta = d.get("metadata") if isinstance(d, dict) else None
        if not (isinstance(meta, dict) and isinstance(d.get("kind"), str) and isinstance(meta.get("name"), str)):
            raise BadInput(f"Cluster files: resource {n} needs kind and metadata.name.")
        at = f"Cluster files: {d['kind']}/{meta['name']}"
        if not isinstance(meta.get("namespace", ""), str) or not isinstance(meta.get("annotations", {}), dict):
            raise BadInput(f"{at} has a namespace or annotations of the wrong type.")
        if d["kind"] in POD_AT and not isinstance(pod_spec(d), dict):
            raise BadInput(f"{at} has no pod template.")
        if d["kind"] in POD_AT and not isinstance(pod_spec(d).get("serviceAccountName", ""), str):
            raise BadInput(f"{at}: serviceAccountName must be a text.")
        if d["kind"] in ("Role", "ClusterRole"):
            rules = d.get("rules") or []
            ok = isinstance(rules, list) and all(isinstance(r, dict) and all(
                isinstance(r.get(k, []), list) and all(isinstance(x, str) for x in r.get(k, [])) for k in ("verbs", "resources"))
                for r in rules)
            if not ok:
                raise BadInput(f"{at}: each rule needs lists of verbs and resources.")
            d["rules"] = rules
        if d["kind"] in ("RoleBinding", "ClusterRoleBinding"):
            d["subjects"] = d.get("subjects") or []
            if not isinstance(d.get("roleRef"), dict) or not isinstance(d["subjects"], list) or not all(
                    isinstance(s, dict) for s in d["subjects"]):
                raise BadInput(f"{at} needs roleRef and a list of subjects.")
    return docs


def _log(text: str) -> list[Use]:
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff").strip()))
    want = ["day", "workload", "identity", "action", "resource", "count"]
    try:
        missing = [c for c in want if c not in (reader.fieldnames or [])]
        if missing:
            raise BadInput(f"Access log: the header line lacks {', '.join(missing)}. It needs: {','.join(want)}")
        rows = []
        for row in reader:
            at = f"Access log, line {reader.line_num}"
            if len(rows) >= MAX_ROWS:
                raise BadInput(f"Access log: more than {MAX_ROWS} rows. Add up the uses of one day in one row.")
            get = {k: (row.get(k) or "").strip() for k in want}
            try:
                day = date.fromisoformat(get["day"])
            except ValueError:
                raise BadInput(f"{at}: day must look like 2027-01-08.") from None
            if not re.fullmatch(r"(role/[\w+=,.@-]+|sa/[\w.-]+/[\w.-]+)", get["identity"]):
                raise BadInput(f"{at}: identity must be role/NAME or sa/NAMESPACE/NAME.")
            if not get["workload"] or not get["action"] or not get["resource"] or not re.fullmatch(r"\d{1,9}", get["count"]):
                raise BadInput(f"{at}: needs workload, action, resource and a whole number as count.")
            rows.append(Use(day, get["workload"], get["identity"], get["action"], get["resource"], int(get["count"])))
    except csv.Error as exc:
        raise BadInput(f"Access log, line {reader.line_num}: {exc}.") from None
    if not rows:
        raise BadInput("Access log: no rows. Without a log nobody can say what a change would stop.")
    return rows


def _inventory(text: str, iam) -> tuple[dict, list]:
    docs = _yaml(text, "Inventory")
    data = docs[0] if docs and isinstance(docs[0], dict) else {}
    jewels, creds = data.get("crown_jewels"), data.get("credentials") or []
    if not isinstance(jewels, list) or not jewels or len(jewels) > MAX_JEWELS:
        raise BadInput(f"Inventory: crown_jewels needs a list of 1 to {MAX_JEWELS} entries.")
    out = {}
    for j in jewels:
        ok = isinstance(j, dict) and isinstance(j.get("name"), str) and isinstance(j.get("resource"), str) and isinstance(
            j.get("actions"), list) and j["actions"] and all(isinstance(a, str) for a in j["actions"])
        weight = j.get("weight", 5) if ok else None
        if not ok or isinstance(weight, bool) or not isinstance(weight, (int, float)) or not 1 <= weight <= 10:
            raise BadInput("Inventory: each crown jewel needs name, resource, a list of actions, and a weight from 1 to 10.")
        if j["name"] in out:
            raise BadInput(f"Inventory: crown jewel {j['name']} appears twice.")
        out[j["name"]] = {**j, "weight": weight}
    for c in creds if isinstance(creds, list) else [None]:
        if not isinstance(c, dict) or not isinstance(c.get("secret"), str) or not isinstance(c.get("opens"), str):
            raise BadInput("Inventory: each credential needs secret and opens.")
        if not c["opens"].startswith("role/") or c["opens"][5:] not in iam:
            raise BadInput(f"Inventory: {c['opens']} is not a role in the IAM file. Write it as role/NAME.")
    return out, creds


def assemble(iam, cluster, log, jewels, credentials, warnings=()) -> World:
    w = World(iam, cluster, log, jewels, credentials, warnings=list(warnings))
    for d in cluster:
        ns, name = namespace(d), d["metadata"]["name"]
        if d["kind"] in POD_AT:
            account = f"{ns}/{pod_spec(d).get('serviceAccountName') or 'default'}"
            reads = d["metadata"].get("annotations", {}).get(UNTRUSTED, "")
            w.workloads[f"{ns}/{name}"] = Workload(f"{ns}/{name}", d["kind"], account, str(reads))
            w.accounts.add(account)
        elif d["kind"] == "ServiceAccount":
            w.accounts.add(f"{ns}/{name}")
    return w


def _complete(world: World) -> None:
    """A permission that is named but not in the files would make the answer look too good."""
    known = {(d["kind"], namespace(d) if d["kind"] == "Role" else "", d["metadata"]["name"]) for d in world.cluster}
    arns = {r["Arn"] for r in world.iam.values()}
    for d in world.cluster:
        name = d["metadata"]["name"]
        if d["kind"] in ("RoleBinding", "ClusterRoleBinding"):
            kind, ref = d["roleRef"].get("kind"), d["roleRef"].get("name")
            given = any(s.get("kind") in ("ServiceAccount", "Group") for s in d["subjects"])
            if given and (kind, namespace(d) if kind == "Role" else "", ref) not in known:
                raise BadInput(f"Cluster files: {d['kind']}/{name} gives {kind} {ref}, which is not in the files. Add it.")
        elif d["kind"] == "ServiceAccount" and (arn := d["metadata"].get("annotations", {}).get(IRSA)) and arn not in arns:
            raise BadInput(f"Cluster files: ServiceAccount/{name} has the cloud role {arn}, which is not in the IAM file. "
                           "Add it.")
    for name, role in world.iam.items():
        if "pods.eks.amazonaws.com" in json.dumps(role["AssumeRolePolicyDocument"]):
            world.warnings.append(f"IAM role {name} is given to pods outside these files, so the real reach may be larger.")


def load(iam: str, cluster: str, log: str, inventory: str) -> World:
    for what, text in (("IAM roles", iam), ("Cluster files", cluster), ("Access log", log), ("Inventory", inventory)):
        if len(text) > MAX_TEXT[what]:
            raise BadInput(f"{what}: over {MAX_TEXT[what] // 1000} KB.")
        if not text.strip():
            raise BadInput(f"{what}: empty.")
    warnings: list[str] = []
    roles = _iam(iam, warnings)
    jewels, credentials = _inventory(inventory, roles)
    world = assemble(roles, _cluster(cluster), _log(log), jewels, credentials, warnings)
    _complete(world)
    if not world.workloads:
        raise BadInput("Cluster files: no workload found, so there is nothing that could be stolen.")
    return world
