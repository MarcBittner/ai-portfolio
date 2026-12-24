"""Writes random {original, target, live} cases for the oracle: make_cases.py <count> <seed>."""

import copy
import json
import random
import sys


def container(r, name):
    c = {"name": name, "image": f"reg/x/{name}:{r.randint(1, 3)}"}
    if r.random() < 0.8:
        c["env"] = [{"name": n, "value": str(r.randint(1, 3))} for n in r.sample("ABCDE", r.randint(1, 4))]
    if r.random() < 0.7:
        c["resources"] = {"limits": {"memory": r.choice(["512Mi", "1Gi", "2Gi"])}, "requests": {"cpu": "250m"}}
    if r.random() < 0.5:
        c["args"] = [f"--n={r.randint(1, 3)}"] + (["--v"] if r.random() < 0.5 else [])
    if r.random() < 0.5:
        c["volumeMounts"] = [{"name": f"v{i}", "mountPath": f"/m{i}"} for i in r.sample(range(3), r.randint(1, 2))]
    return c


def deployment(r):
    names = r.sample(["app", "proxy", "agent"], r.randint(1, 3))
    volumes = [{"name": f"v{i}", **r.choice([{"emptyDir": {}}, {"configMap": {"name": f"cm{i}"}}])} for i in range(3)]
    spec = {"selector": {"matchLabels": {"a": "b"}}, "template": {
        "metadata": {"labels": {"a": "b"}},
        "spec": {"containers": [container(r, n) for n in names], "volumes": volumes}}}
    if r.random() < 0.6:
        spec["replicas"] = r.randint(2, 4)
    if r.random() < 0.5:
        spec["strategy"] = r.choice([{"type": "Recreate"}, {"type": "RollingUpdate", "rollingUpdate": {"maxSurge": 2}}])
    if r.random() < 0.4:
        spec["template"]["spec"]["tolerations"] = [{"key": "k", "operator": "Exists"}]
    return {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": "d", "namespace": "n"}, "spec": spec}


def configmap(r):
    data = {k: str(r.randint(1, 3)) for k in r.sample("ABCDE", r.randint(1, 4))}
    return {"apiVersion": "v1", "kind": "ConfigMap", "metadata": {"name": "c", "namespace": "n"}, "data": data}


def application(r):
    auto = {k: r.random() < 0.5 for k in r.sample(["prune", "selfHeal", "allowEmpty"], r.randint(1, 3))}
    app = {"apiVersion": "argoproj.io/v1alpha1", "kind": "Application", "metadata": {"name": "a", "namespace": "argocd"},
           "spec": {"project": "p", "syncPolicy": {"syncOptions": r.sample(["A=true", "B=true", "C=true"], 2)}}}
    if r.random() < 0.7:
        app["spec"]["syncPolicy"]["automated"] = auto
    return app


def service(r):
    ports = [{"name": f"p{p}", "port": p, "targetPort": r.randint(1, 3) + 8000} for p in r.sample([80, 81, 82], 2)]
    return {"apiVersion": "v1", "kind": "Service", "metadata": {"name": "s", "namespace": "n"},
            "spec": {"selector": {"a": "b"}, "ports": ports}}


def fill(node):
    """An empty map in Git is written as null by the merge library and dropped by the API server."""
    return {k: fill(v) or ({} if k == "emptyDir" else {"Z": "0"}) if isinstance(v, dict) else v for k, v in node.items()}


def mix(r, a, b):
    """Take each part from a or b, so that the three objects are related but differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = {}
        for k in list(a) + [k for k in b if k not in a]:
            if k in a and k in b:
                out[k] = mix(r, a[k], b[k])
            elif r.random() < 0.5:
                out[k] = copy.deepcopy(a.get(k, b.get(k)))
        return out
    return copy.deepcopy(a if r.random() < 0.7 else b)


def main():
    count, r = int(sys.argv[1]), random.Random(int(sys.argv[2]))
    cases = []
    for i in range(count):
        make = r.choice([deployment, deployment, deployment, configmap, application, service])
        original = make(r)
        target = copy.deepcopy(original) if r.random() < 0.4 else fill(mix(r, original, make(r)))
        live = copy.deepcopy(original) if r.random() < 0.2 else fill(mix(r, original, make(r)))
        cases.append({"name": f"{i}-{original['kind']}", "original": original, "target": target, "live": live})
    json.dump(cases, sys.stdout)


main()
