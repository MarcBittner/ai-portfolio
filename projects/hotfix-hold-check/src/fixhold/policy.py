"""Checks a fix against the rules of the authorization boundary. Only what the fix makes worse counts."""

import re

from .bundle import load_yaml
from .errors import InputError

_SECRET_NAME = re.compile(r"(PASSWORD|PASSWD|SECRET|TOKEN|PRIVATE_?KEY|API_?KEY|CREDENTIAL)", re.IGNORECASE)
_KNOWN = {"authorizedRegistries", "requireDigest"}


def read_policy(text):
    docs = [d for d in load_yaml(text, "Boundary policy") if d is not None]
    if not docs:
        return {"authorizedRegistries": [], "requireDigest": False}
    policy = docs[0]
    if len(docs) > 1 or not isinstance(policy, dict) or set(policy) - _KNOWN:
        raise InputError("Boundary policy: use authorizedRegistries (a list) and requireDigest (true or false)")
    registries = policy.get("authorizedRegistries") or []
    if not isinstance(registries, list) or not all(isinstance(r, str) and r for r in registries):
        raise InputError("Boundary policy: authorizedRegistries is a list of prefixes")
    return {"authorizedRegistries": registries, "requireDigest": policy.get("requireDigest") is True}


def _pod(obj):
    spec = (obj or {}).get("spec") or {}
    return (((spec.get("jobTemplate") or {}).get("spec") or spec).get("template") or {}).get("spec") or {}


def _weak_spots(pod, c):
    sc, ps = c.get("securityContext") or {}, pod.get("securityContext") or {}
    out = set()
    if sc.get("privileged"):
        out.add("runs privileged")
    if sc.get("allowPrivilegeEscalation") is not False:
        out.add("allows privilege escalation")
    if sc.get("runAsNonRoot", ps.get("runAsNonRoot")) is not True:
        out.add("may run as root")
    if sc.get("readOnlyRootFilesystem") is not True:
        out.add("can write to its root file system")
    out |= {f"adds the capability {x}" for x in (sc.get("capabilities") or {}).get("add") or []}
    return out | {f"uses {h}" for h in ("hostNetwork", "hostPID", "hostIPC") if pod.get(h)}


def _plain_secrets(c):
    return {e.get("name") for e in c.get("env") or [] if e.get("value") and _SECRET_NAME.search(str(e.get("name")))}


def check(before, after, policy):
    """Violations the fix introduces, as sentences."""
    found = []
    for key, obj in after.items():
        old = before.get(key)
        if obj == old:
            continue
        pod, old_pod = _pod(obj), _pod(old)
        for part in ("containers", "initContainers"):
            olds = {c.get("name"): c for c in old_pod.get(part) or []}
            for c in pod.get(part) or []:
                was, where = olds.get(c.get("name"), {}), f"{key[2]}/{c.get('name')}"
                image = str(c.get("image", ""))
                if image != was.get("image"):
                    allowed = policy["authorizedRegistries"]
                    if allowed and not any(image.startswith(r) for r in allowed):
                        found.append(f"{where}: image {image.split('@')[0]} is not from an authorized registry")
                    if policy["requireDigest"] and not re.search(r"@sha256:[0-9a-f]{64}$", image):
                        found.append(f"{where}: image {image} is not pinned by digest")
                new_spots = _weak_spots(pod, c) - (_weak_spots(old_pod, was) if was else set())
                found += [f"{where}: {s}" for s in sorted(new_spots)]
                found += [f"{where}: {n} is written in plain text" for n in sorted(_plain_secrets(c) - _plain_secrets(was))]
        if key[1] == "ConfigMap":
            data, was = obj.get("data") or {}, (old or {}).get("data") or {}
            found += [f"ConfigMap {key[2]}: {k} looks like a secret" for k in data
                      if data[k] != was.get(k) and _SECRET_NAME.search(str(k))]
    return found
