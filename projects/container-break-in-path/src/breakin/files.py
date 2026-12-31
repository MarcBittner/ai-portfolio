"""Reads the shop's files and keeps the line number of every setting.

Anything the engine does not understand is refused: a setting that is silently
skipped would make "no way through" a false answer.
"""

from dataclasses import dataclass
from importlib import resources

import yaml

FILES = ["workloads.yaml", "accounts.yaml", "roles.yaml", "secrets.yaml", "network.yaml",
         "aws-role.json", "needs.yaml"]


class ShopError(ValueError):
    pass


class Map(dict):
    """A mapping that remembers where it and each of its keys stand (lines count from 1)."""

    line = 0
    end = 0

    def __init__(self):
        super().__init__()
        self.lines = {}


class Seq(list):
    def __init__(self):
        super().__init__()
        self.lines = []


_constructor = yaml.constructor.SafeConstructor()


def _build(node):
    if isinstance(node, yaml.MappingNode):
        out = Map()
        out.line = node.start_mark.line + 1
        for key, value in node.value:
            if key.value in out:
                raise ShopError(f"{key.value} is written twice, line {key.start_mark.line + 1}")
            out[key.value] = _build(value)
            out.lines[key.value] = key.start_mark.line + 1
            out.end = max(out.end, value.end_mark.line + (1 if value.end_mark.column else 0))
        return out
    if isinstance(node, yaml.SequenceNode):
        out = Seq()
        for item in node.value:
            out.append(_build(item))
            out.lines.append(item.start_mark.line + 1)
        return out
    return _constructor.construct_object(node)


def _only(obj, allowed, where):
    extra = set(obj) - set(allowed)
    if extra:
        raise ShopError(f"{where}: {', '.join(sorted(extra))} is not read by this program")


def original() -> dict[str, str]:
    root = resources.files("breakin") / "shop"
    return {name: (root / name).read_text() for name in FILES}


@dataclass
class Workload:
    name: str
    account: str
    labels: dict
    token_mounted: bool
    secrets: dict  # secret name -> line that hands it to the container
    line: int
    account_line: int


@dataclass
class Shop:
    texts: dict
    workloads: dict
    accounts: dict
    roles: dict
    bindings: list
    secrets: dict
    policies: list
    aws: Map
    needs: list

    def quote(self, file: str, line: int) -> str:
        return self.texts[file].splitlines()[line - 1]


def _docs(texts, name):
    return [_build(n) for n in yaml.compose_all(texts[name], Loader=yaml.SafeLoader) if n is not None]


def _selector(sel, where):
    _only(sel, ["matchLabels"], where)
    return dict(sel.get("matchLabels") or {})


def _policy(doc):
    name = doc["metadata"]["name"]
    spec = doc["spec"]
    _only(spec, ["podSelector", "policyTypes", "ingress", "egress"], name)
    out = {"name": name, "selects": _selector(spec["podSelector"], name), "types": list(spec["policyTypes"]),
           "line": spec.lines["podSelector"]}
    for direction, peer_key in (("ingress", "from"), ("egress", "to")):
        rules = []
        items = spec.get(direction) or Seq()
        for index, rule in enumerate(items):
            _only(rule, [peer_key, "ports"], name)
            peers = []
            for i, peer in enumerate(rule.get(peer_key) or []):
                _only(peer, ["podSelector"], name)
                peers.append((_selector(peer["podSelector"], name), rule[peer_key].lines[i]))
            ports = []
            for port in rule.get("ports") or []:
                _only(port, ["protocol", "port"], name)
                if port.get("protocol", "TCP") != "TCP" or not isinstance(port["port"], int):
                    raise ShopError(f"{name}: only numbered TCP ports are read")
                ports.append(port["port"])
            rules.append({"peers": peers, "ports": ports, "line": items.lines[index]})
        out[direction] = rules
    return out


def _workload(doc, accounts):
    name = doc["metadata"]["name"]
    if doc["kind"] == "CronJob":
        template = doc["spec"]["jobTemplate"]["spec"]["template"]
    else:
        template = doc["spec"]["template"]
    pod = template["spec"]
    _only(pod, ["serviceAccountName", "automountServiceAccountToken", "containers", "restartPolicy"], name)
    if len(pod["containers"]) != 1:
        raise ShopError(f"{name}: one container per program is read")
    container = pod["containers"][0]
    _only(container, ["name", "image", "env"], name)
    secrets = {}
    env = container.get("env") or Seq()
    for i, item in enumerate(env):
        _only(item, ["name", "valueFrom"], name)
        _only(item["valueFrom"], ["secretKeyRef"], name)
        secrets[item["valueFrom"]["secretKeyRef"]["name"]] = env.lines[i]
    account = accounts[pod["serviceAccountName"]]
    mounted = pod.get("automountServiceAccountToken", account.get("automountServiceAccountToken", True))
    return Workload(name, pod["serviceAccountName"], dict(template["metadata"]["labels"]), bool(mounted),
                    secrets, container.lines["name"], pod.lines["serviceAccountName"])


def load(texts: dict[str, str]) -> Shop:
    accounts = {}
    for doc in _docs(texts, "accounts.yaml"):
        _only(doc, ["apiVersion", "kind", "metadata", "automountServiceAccountToken"], "accounts.yaml")
        accounts[doc["metadata"]["name"]] = doc
    roles, bindings = {}, []
    for doc in _docs(texts, "roles.yaml"):
        if doc["kind"] == "Role":
            for rule in doc["rules"]:
                _only(rule, ["apiGroups", "resources", "verbs", "resourceNames"], "roles.yaml")
            roles[doc["metadata"]["name"]] = doc
        elif doc["kind"] == "RoleBinding" and doc["roleRef"]["kind"] == "Role":
            subjects = doc.get("subjects") or Seq()
            for i, subject in enumerate(subjects):
                if subject["kind"] != "ServiceAccount":
                    raise ShopError("only service accounts are read as subjects")
                bindings.append((subject["name"], doc["roleRef"]["name"], subjects.lines[i]))
        else:
            raise ShopError(f"roles.yaml: {doc['kind']} is not read by this program")
    workloads = {}
    for doc in _docs(texts, "workloads.yaml"):
        workload = _workload(doc, accounts)
        workloads[workload.name] = workload
    aws = _build(yaml.compose(texts["aws-role.json"], Loader=yaml.SafeLoader))
    needs = _docs(texts, "needs.yaml")[0]
    return Shop(texts, workloads, accounts, roles, bindings,
                {d["metadata"]["name"]: d for d in _docs(texts, "secrets.yaml")},
                [_policy(d) for d in _docs(texts, "network.yaml")], aws, list(needs))
