"""Reads the four files the check needs: Terraform plan, kubectl output, topic description, write rates."""
import json
import math
import re

import yaml

from .model import Broker, Cluster, Group, Partition, Pdb

ROLLS = ("version", "release_version", "launch_template")  # an update of these makes EKS replace the nodes
MAX_BROKERS, MAX_PARTITIONS = 60, 30_000  # a broker is one bit of a 64 bit number
TOPIC = re.compile(r"Topic:\s*(\S+)\s.*?PartitionCount:\s*\d+.*?(?:Configs:\s*(.*))?$")
PARTITION = re.compile(r"Topic:\s*(\S+)\s+Partition:\s*(\d+)\s+Leader:\s*(\S+)\s+Replicas:\s*([\d,]+)\s+Isr:[ ]*([\d,]*)")


class InputError(Exception):
    def __init__(self, source: str, message: str):
        super().__init__(message)
        self.errors = [{"source": source, "message": message}]


def read(plan: str, cluster: str, topics: str, rates: str = "", default_min_isr: int = 1) -> Cluster:
    sources = (("plan", lambda: _plan(plan)), ("cluster", lambda: _objects(cluster)),
               ("topics", lambda: _topics(topics, default_min_isr)), ("rates", lambda: _rates(rates)))
    parsed, errors = {}, []
    for name, parse in sources:
        try:
            parsed[name] = _guard(name, parse)
        except InputError as e:
            errors += e.errors
    if errors:
        failure = InputError(errors[0]["source"], errors[0]["message"])
        failure.errors = errors
        raise failure
    return _guard("cluster", lambda: _join(**parsed))


def _guard(source: str, fn):
    try:
        return fn()
    except (KeyError, TypeError, ValueError, AttributeError, IndexError, RecursionError) as e:
        where = {"plan": "The plan has a node group this check cannot read",
                 "cluster": "An object in the kubectl output is not in the expected shape",
                 "topics": "The topic description is not in the expected shape",
                 "rates": "The write rates are not in the expected shape"}[source]
        raise InputError(source, f"{where} ({type(e).__name__}: {str(e)[:80]}).") from e


def _json(source: str, text: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise InputError(source, f"Not valid JSON: {e.msg} at line {e.lineno}, column {e.colno}.") from e


def _plan(text: str) -> dict:
    if not text.strip():
        raise InputError("plan", "The plan is empty. Paste the output of terraform show -json <planfile>.")
    doc = _json("plan", text)
    changes = doc.get("resource_changes") if isinstance(doc, dict) else None
    if not isinstance(changes, list):
        raise InputError("plan", "No resource_changes found. Paste the output of terraform show -json <planfile>.")
    groups, creates = [], False
    for r in changes:
        if r.get("type") != "aws_eks_node_group":
            continue
        actions = r["change"]["actions"]
        before, after = r["change"].get("before") or {}, r["change"].get("after") or {}
        unknown = r["change"].get("after_unknown") or {}
        if actions == ["create"]:
            creates = True
            continue
        changed = [k for k in ROLLS if unknown.get(k) is True or before.get(k) != after.get(k, before.get(k))]
        if "create" in actions and "delete" in actions:
            action = "replace" if actions[0] == "delete" else "replace_after"
            changed = [str(p[0]) for p in r["change"].get("replace_paths") or []] or changed
        elif actions == ["delete"]:
            action, changed = "remove", []
        elif actions == ["update"] and changed:
            action = "roll"
        else:
            continue
        cfg = (after.get("update_config") or [{}])[0] or {}
        groups.append({
            "name": str(before["node_group_name"]), "address": str(r["address"]), "action": action,
            "force": after.get("force_update_version") is True,
            "strategy": "MINIMAL" if cfg.get("update_strategy") == "MINIMAL" else "DEFAULT",
            "count": int(cfg.get("max_unavailable") or 0), "share": int(cfg.get("max_unavailable_percentage") or 0),
            "change": "the group is deleted" if action == "remove" else
                      ", ".join(_change(k, before, after, unknown) for k in changed),
        })
    return {"groups": groups, "creates": creates, "after": _order(doc, groups)}


def _change(key: str, before: dict, after: dict, unknown: dict) -> str:
    def show(v):
        if isinstance(v, list):
            return ", ".join(show(x) for x in v)
        return f"version {v.get('version')}" if isinstance(v, dict) else str(v)
    new = "a value known after apply" if unknown.get(key) is True else show(after.get(key))
    return f"{key} {show(before.get(key))} to {new}"


def _order(doc: dict, groups: list[dict]) -> dict[str, set[str]]:
    """Node groups that wait for others, from depends_on and references in the plan's configuration."""
    waits: dict[str, set[str]] = {}

    def walk(module: dict, prefix: str):
        for r in module.get("resources") or []:
            deps = set(r.get("depends_on") or [])
            for e in (r.get("expressions") or {}).values():
                deps |= set(e.get("references") or []) if isinstance(e, dict) else set()
            waits[prefix + r["address"]] = {prefix + d for d in deps if d.startswith("aws_eks_node_group.")}
        for name, call in (module.get("module_calls") or {}).items():
            walk(call.get("module") or {}, f"{prefix}module.{name}.")
    walk((doc.get("configuration") or {}).get("root_module") or {}, "")
    base = {g["name"]: re.sub(r"\[[^\]]*\]", "", g["address"]) for g in groups}
    return {n: {m for m, a in base.items() if m != n and a != base[n] and
                any(d == a or d.startswith(a + ".") for d in waits.get(base[n], ()))} for n in base}


def _objects(text: str) -> list[dict]:
    if not text.strip():
        raise InputError("cluster", "The kubectl output is empty.")
    if text.lstrip().startswith("{"):
        docs = [_json("cluster", text)]
    else:
        try:
            docs = list(yaml.load_all(text, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader)))
        except yaml.YAMLError as e:
            mark = getattr(e, "problem_mark", None)
            place = f" at line {mark.line + 1}" if mark else ""
            raise InputError("cluster", f"Not valid JSON or YAML{place}.") from e
    out = []
    for d in docs:
        if isinstance(d, dict):
            out += d["items"] if isinstance(d.get("items"), list) else [d]
    if not any(isinstance(o, dict) and o.get("kind") for o in out):
        raise InputError("cluster", "No Kubernetes objects found. Paste the output of the kubectl get command shown above the field.")
    return [o for o in out if isinstance(o, dict)]


def _topics(text: str, default_min_isr: int) -> dict:
    partitions, minimum, notes = [], {}, []
    for n, line in enumerate(text.splitlines(), 1):
        if "Topic:" not in line:
            continue
        if m := PARTITION.search(line):
            replicas = tuple(int(x) for x in m[4].split(",") if x)
            isr = tuple(int(x) for x in m[5].split(",") if x)
            partitions.append((n, m[1], int(m[2]), replicas, isr))
        elif m := TOPIC.search(line):
            found = re.search(r"min\.insync\.replicas=(\d+)", m[2] or "")
            if found:
                minimum[m[1]] = int(found[1])
        else:
            raise InputError("topics", f"Cannot read line {n}: {line.strip()[:80]}")
    if not partitions:
        raise InputError("topics", "No partitions found. Paste the output of kafka-topics.sh --describe.")
    if len(partitions) > MAX_PARTITIONS:
        raise InputError("topics", f"{len(partitions):,} partitions. This check takes up to {MAX_PARTITIONS:,}.")
    silent = {p[1] for p in partitions} - set(minimum)
    if silent:
        notes.append(f"{len(silent)} topics show no min.insync.replicas, so Kafka's default of {default_min_isr} is used.")
    return {"lines": partitions, "minimum": minimum, "default": default_min_isr, "notes": notes}


def _rates(text: str) -> dict[str, float]:
    out: dict[str, float] = {}
    if text.lstrip().startswith("{"):
        doc = _json("rates", text)
        data = doc.get("data") or {}
        if doc.get("status") != "success" or data.get("resultType") != "vector":
            raise InputError("rates", "Not the answer of a Prometheus instant query (status success, resultType vector).")
        for i, row in enumerate(data["result"], 1):
            topic = row["metric"].get("topic")
            if topic is None:
                raise InputError("rates", f"Series {i} has no topic label. Sum the query by topic.")
            out[str(topic)] = out.get(str(topic), 0.0) + _positive(row["value"][1], f"series {i}") / 1e6
        return out
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = re.split(r"[\s,;]+", line.strip())
        if len(parts) != 2:
            raise InputError("rates", f"Cannot read line {n}. Write one topic and its MB/s on each line.")
        out[parts[0]] = out.get(parts[0], 0.0) + _positive(parts[1], f"line {n}")
    return out


def _positive(value, where: str) -> float:
    try:
        x = float(value)
    except (TypeError, ValueError):
        x = math.nan
    if not 0 <= x < 1e15:
        raise InputError("rates", f"The rate in {where} is not a number of zero or more: {str(value)[:40]}")
    return x


def _selected(selector: dict, labels: dict) -> bool:
    for k, v in (selector.get("matchLabels") or {}).items():
        if labels.get(k) != v:
            return False
    for e in selector.get("matchExpressions") or []:
        op, has = e["operator"], e["key"] in labels
        value = labels.get(e["key"])
        if (op == "In" and value not in e["values"]) or (op == "NotIn" and has and value in e["values"]) or \
                (op == "Exists" and not has) or (op == "DoesNotExist" and has):
            return False
    return True


def _role(pod: dict) -> str | None:
    """broker, controller or None, by the operator's labels or by the StatefulSet's container."""
    meta = pod.get("metadata") or {}
    labels = meta.get("labels") or {}
    if "strimzi.io/broker-role" in labels:
        return "broker" if labels["strimzi.io/broker-role"] == "true" else "controller"
    owner = {o.get("kind") for o in meta.get("ownerReferences") or []}
    containers = {c.get("name") for c in (pod.get("spec") or {}).get("containers") or []}
    if "StatefulSet" in owner and containers & {"kafka", "broker", "cp-kafka", "cp-kafka-broker"}:
        return "controller" if "controller" in meta["name"] else "broker"
    return None


def _controls(pod: dict, role: str | None) -> bool:
    """Controllers vote in the KRaft quorum. One pod can be broker and controller at once."""
    return role == "controller" or (pod["metadata"].get("labels") or {}).get("strimzi.io/controller-role") == "true"


def _ready(pod: dict) -> bool:
    return any(c.get("type") == "Ready" and c.get("status") == "True"
               for c in (pod.get("status") or {}).get("conditions") or [])


def _join(plan: dict, cluster: list[dict], topics: dict, rates: dict[str, float]) -> Cluster:
    kinds: dict[str, list[dict]] = {}
    for o in cluster:
        kinds.setdefault(str(o.get("kind")), []).append(o)
    nodes = {o["metadata"]["name"]: o["metadata"].get("labels") or {} for o in kinds.get("Node", [])}
    pods = kinds.get("Pod", [])
    roles = [(p, _role(p)) for p in pods]
    brokers_pods = [p for p, r in roles if r == "broker"]
    notes = list(topics["notes"])
    if not brokers_pods:
        raise InputError("cluster", "There is no Kafka broker pod in this output. A broker is a pod with the label "
                                    "strimzi.io/broker-role=true, or a StatefulSet pod with a container named kafka.")
    if len(brokers_pods) > MAX_BROKERS:
        raise InputError("cluster", f"{len(brokers_pods)} brokers. This check takes up to {MAX_BROKERS}.")

    budgets, blockers = kinds.get("PodDisruptionBudget", []), []
    if not budgets:
        notes.append("The kubectl output holds no PodDisruptionBudget, so the brokers count as unprotected.")
    volumes = {o["metadata"]["name"]: o["spec"] for o in kinds.get("PersistentVolume", [])}
    claims = {(o["metadata"].get("namespace"), o["metadata"]["name"]): volumes.get(o["spec"].get("volumeName"))
              for o in kinds.get("PersistentVolumeClaim", [])}
    if not volumes or not claims:
        notes.append("The kubectl output holds no volumes and claims, so ties between a volume and a node are not checked.")

    def chosen(pod: dict) -> tuple[str, ...]:
        meta = pod["metadata"]
        return tuple(b["metadata"]["name"] for b in budgets if b["metadata"].get("namespace") == meta.get("namespace")
                     and _selected(b["spec"].get("selector") or {}, meta.get("labels") or {}))

    moving = {g["name"] for g in plan["groups"]}
    brokers = []
    for p in brokers_pods:
        name, spec = p["metadata"]["name"], p["spec"]
        m = re.search(r"-(\d{1,4})$", name)
        if not m:
            raise InputError("cluster", f"Pod {name} does not end in a broker number.")
        node = spec.get("nodeName")
        if not isinstance(node, str):
            raise InputError("cluster", f"Pod {name} is not placed on a node.")
        if node not in nodes:
            raise InputError("cluster", f"Pod {name} runs on {node}, and that node is not in the output. Include nodes.")
        i, labels = int(m[1]), nodes[node]
        pvs = [claims.get((p["metadata"].get("namespace"), v["persistentVolumeClaim"]["claimName"]))
               for v in spec.get("volumes") or [] if v.get("persistentVolumeClaim")]
        group = labels.get("eks.amazonaws.com/nodegroup")
        if not _ready(p):
            blockers.append(f"Broker {i} is not Ready. Repair it before you drain anything.")
        elif group in moving and not pvs:
            blockers.append(f"Broker {i} has no persistent volume claim. On a new node it starts empty and copies "
                            "everything again, which this check cannot time.")
        grace = spec.get("terminationGracePeriodSeconds")
        brokers.append(Broker(i, name, node, group, str(labels.get("topology.kubernetes.io/zone", "zone unknown")),
                              chosen(p), any(_tied(v) for v in pvs), int(grace) if grace is not None else None))
    brokers.sort(key=lambda b: b.id)
    if len({b.id for b in brokers}) < len(brokers):
        raise InputError("cluster", "Two broker pods end in the same number. Paste one Kafka cluster at a time.")

    ids = {b.id for b in brokers}
    partitions = []
    for line, topic, index, replicas, isr in topics["lines"]:
        missing = sorted(set(replicas) - ids)
        if missing or not replicas:
            raise InputError("topics", f"Broker {missing[0] if missing else '?'} in line {line} has no pod in the kubectl output. "
                                       f"Pods found: {', '.join(map(str, sorted(ids)))}.")
        partitions.append(Partition(topic, index, replicas, isr, topics["minimum"].get(topic, topics["default"])))
    known = {p.topic for p in partitions}
    if rates and not known & set(rates):
        raise InputError("rates", "None of these names is in the list of topics.")
    quiet = len(known - set(rates))
    if quiet:
        notes.append(f"{quiet} topics have no write rate and count as idle.")

    pdbs = []
    for b in budgets:
        field = "maxUnavailable" if "maxUnavailable" in b["spec"] else "minAvailable"
        value = b["spec"].get(field, 1)
        if not isinstance(value, int) and not re.fullmatch(r"\d{1,3}%", str(value)):
            raise InputError("cluster", f"Disruption budget {b['metadata']['name']} has the value {str(value)[:20]}.")
        name = b["metadata"]["name"]
        others = sum(1 for p, r in roles if r != "broker" and _ready(p) and name in chosen(p))
        pdbs.append(Pdb(name, field, value, others))

    groups = []
    for g in plan["groups"]:
        size = sum(1 for labels in nodes.values() if labels.get("eks.amazonaws.com/nodegroup") == g["name"])
        at_once = g["count"] or math.ceil(g["share"] * size / 100) or 1
        groups.append(Group(g["name"], g["address"], g["action"], at_once, g["force"], g["strategy"],
                            tuple(sorted(plan["after"].get(g["name"], ()))), g["change"], size))
        if not size:
            notes.append(f"No node in the kubectl output belongs to {g['name']}.")
    if any(_controls(p, r) and nodes.get(p["spec"].get("nodeName"), {}).get("eks.amazonaws.com/nodegroup") in moving
           for p, r in roles):
        notes.append("KRaft controllers also run on these nodes. Their quorum is not part of this check.")
    shared = set.intersection(*(set((p["metadata"].get("labels") or {}).items()) for p in brokers_pods))
    selector = {k: v for k, v in sorted(shared) if k not in ("controller-revision-hash", "pod-template-hash")}
    return Cluster(brokers, partitions, groups, pdbs, rates, notes, plan["creates"],
                   brokers_pods[0]["metadata"].get("namespace", "default"), selector, blockers)


def _tied(pv: dict | None) -> bool:
    if not pv:
        return False
    terms = ((pv.get("nodeAffinity") or {}).get("required") or {}).get("nodeSelectorTerms") or []
    keys = {e.get("key") for t in terms for e in t.get("matchExpressions") or []}
    return bool(pv.get("local") or pv.get("hostPath") or "kubernetes.io/hostname" in keys)
