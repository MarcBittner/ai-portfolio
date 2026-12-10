"""Changes an agent might propose, and the connection test that reads the network policies."""

from __future__ import annotations

import yaml

from .render import APP, ENVIRONMENTS, render


def _edit(files, filename, fn) -> dict[str, str]:
    docs = list(yaml.safe_load_all(files[filename]))
    fn(docs)
    return {**files, filename: "---\n".join(yaml.safe_dump(d, sort_keys=False, width=120) for d in docs)}


def _open_egress(docs):
    docs[2]["spec"]["egress"].append({"to": [{"ipBlock": {"cidr": "0.0.0.0/0"}}], "ports": [{"port": 443, "protocol": "TCP"}]})


def _latest_tag(docs):
    c = docs[0]["spec"]["template"]["spec"]["containers"][0]
    c["image"] = f"docker.io/library/{c['name']}:latest"


def _password(docs):
    docs[0]["spec"]["template"]["spec"]["containers"][0]["env"] = [{"name": "DATABASE_PASSWORD", "value": "placeholder-not-a-secret"}]


def _wildcard(docs):
    docs[1]["rules"] = [{"apiGroups": ["*"], "resources": ["*"], "verbs": ["*"]}]


CHANGES = {
    "open-egress": ("The indexer times out calling an outside library. Agent proposes: allow all outbound HTTPS.", "network-policy.yaml", _open_egress),
    "latest-tag": ("A patch is urgent. Agent proposes: pull the newest image from a public registry.", "deployment.yaml", _latest_tag),
    "inline-password": ("The pod cannot read its secret. Agent proposes: put the password in the deployment.", "deployment.yaml", _password),
    "wildcard-role": ("A job gets 'forbidden'. Agent proposes: grant the service account everything.", "access.yaml", _wildcard),
}


def propose(env_id: str, change_id: str) -> dict[str, str]:
    _, filename, fn = CHANGES[change_id]
    return _edit(render(env_id), filename, fn)


TARGETS = {
    "database": ("data", APP["database"]["port"], "TCP", "Postgres in the cluster"),
    "dns": ("kube-system", 53, "UDP", "name lookup"),
    "egress-gateway": ("egress-gateway", 443, "TCP", "an approved outside API, through the gateway"),
    "internet": (None, 443, "TCP", "any address on the internet"),
    "other-namespace": ("billing", 5432, "TCP", "another team's database"),
}


def connect(env_id: str, files: dict[str, str], target: str) -> dict:
    namespace, port, protocol, label = TARGETS[target]
    policies = [d for d in yaml.safe_load_all(files["network-policy.yaml"]) if d]
    for policy in policies:
        for rule in policy["spec"].get("egress", []):
            if not any(p.get("port") == port and p.get("protocol", "TCP") == protocol for p in rule.get("ports", [])):
                continue
            for peer in rule.get("to", []):
                name = peer.get("namespaceSelector", {}).get("matchLabels", {}).get("kubernetes.io/metadata.name")
                if peer.get("ipBlock", {}).get("cidr") == "0.0.0.0/0" or (namespace and name == namespace):
                    return {"target": label, "allowed": True, "by": policy["metadata"]["name"], "environment": ENVIRONMENTS[env_id].title}
    return {"target": label, "allowed": False, "by": "default-deny", "environment": ENVIRONMENTS[env_id].title}
