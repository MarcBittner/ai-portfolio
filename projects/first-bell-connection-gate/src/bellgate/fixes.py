"""Four ways out, each written as a change to the files the reader gave."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import yaml

from .budget import ledger, share
from .files import Repo, Service

POOLER = """# Holds a few connections to the database and lends them out for one transaction at a time.
apiVersion: v1
kind: ConfigMap
metadata:
  name: pgbouncer
data:
  pgbouncer.ini: |
    [databases]
    * = host={db} port=5432
    [pgbouncer]
    listen_addr = 0.0.0.0
    listen_port = 5432
    auth_type = scram-sha-256
    auth_file = /etc/pgbouncer-auth/userlist.txt
    pool_mode = transaction
    default_pool_size = {size}
    max_client_conn = {clients}
    max_prepared_statements = 200
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: pgbouncer
spec:
  replicas: {replicas}
  strategy:
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels: {{ app: pgbouncer }}
  template:
    metadata:
      labels: {{ app: pgbouncer }}
    spec:
      containers:
        - name: pgbouncer
          image: registry.example/pgbouncer:1.23
          ports:
            - containerPort: 5432
          readinessProbe:
            tcpSocket: {{ port: 5432 }}
          resources:
            requests: {{ cpu: 250m, memory: 64Mi }}
          volumeMounts:
            - {{ name: config, mountPath: /etc/pgbouncer }}
            - {{ name: auth, mountPath: /etc/pgbouncer-auth }}
      volumes:
        - name: config
          configMap: {{ name: pgbouncer }}
        - name: auth
          secret: {{ secretName: pgbouncer-users }}
---
apiVersion: v1
kind: Service
metadata:
  name: pgbouncer
spec:
  selector: {{ app: pgbouncer }}
  ports:
    - port: 5432
"""
POOLER_REPLICAS = 3
POOLER_PATH = "apps/pgbouncer/pgbouncer.yaml"


@dataclass
class Fix:
    id: str
    title: str
    change: str
    value: int | None = None
    files: dict[str, str] | None = None
    why_not: str | None = None
    notes: list[str] = field(default_factory=list)


def child(node, key: str):
    if isinstance(node, yaml.MappingNode):
        return next((v for k, v in node.value if k.value == key), None)
    return None


def walk(node, *keys: str):
    for k in keys:
        node = child(node, k)
    return node


def text_of(node) -> str | None:
    return node.value if isinstance(node, yaml.ScalarNode) else None


def documents(text: str, kind: str, name: str | None = None):
    for doc in yaml.compose_all(text, Loader=yaml.SafeLoader):
        if text_of(child(doc, "kind")) == kind and name in (None, text_of(walk(doc, "metadata", "name"))):
            yield doc


def put(text: str, node, value: object) -> str:
    """Replaces one value in place, so comments, order and quotes of the file stay."""
    quote = node.style if node.style in ("'", '"') else ""
    return text[:node.start_mark.index] + f"{quote}{value}{quote}" + text[node.end_mark.index:]


def set_env(files: dict[str, str], s: Service, name: str, value: object) -> dict[str, str] | None:
    text = files[s.file]
    for doc in documents(text, "Deployment", s.name):
        boxes = walk(doc, "spec", "template", "spec", "containers")
        for box in boxes.value if boxes else []:
            env = child(box, "env")
            for item in env.value if env else []:
                if text_of(child(item, "name")) == name and child(item, "value") is not None:
                    return files | {s.file: put(text, child(item, "value"), value)}
    return None


def set_max(files: dict[str, str], s: Service, value: int) -> dict[str, str] | None:
    text = files[s.hpa_file]
    for doc in documents(text, "HorizontalPodAutoscaler"):
        if text_of(walk(doc, "spec", "scaleTargetRef", "name")) == s.name:
            node = walk(doc, "spec", "maxReplicas")
            return files | {s.hpa_file: put(text, node, value)} if node is not None else None
    return None


def set_limit(files: dict[str, str], path: str, value: int) -> dict[str, str] | None:
    pattern = re.compile(r'(name\s*=\s*"max_connections"\s*\n\s*value\s*=\s*)("?)\d+("?)')
    text, n = pattern.subn(rf"\g<1>\g<2>{value}\g<3>", files[path])
    return files | {path: text} if n == 1 else None


def pick_target(repo: Repo) -> Service | None:
    """The autoscaled service that can open the most connections."""
    wide = [s for s in repo.services if s.hpa and s.direct]
    return max(wide, key=lambda s: s.max_pods * s.per_pod, default=None)


def cap(files: dict[str, str], repo: Repo, s: Service) -> Fix:
    f = Fix("cap", "Cap the autoscaler", "")
    b = ledger(repo)
    others = b.ceiling - b.row(s.name).connections
    rest = max((r.rollout for r in b.rows if r.name != s.name), default=0)
    fits = [n for n in range(s.hpa.min, s.hpa.max + 1)
            if others + n * s.per_pod + max(share(s.surge, n, True) * s.per_pod, rest) <= b.usable]
    if not fits:
        f.why_not = f"Even minReplicas {s.hpa.min} leaves no room for a deploy on top."
    elif fits[-1] == s.hpa.max:
        f.why_not = "Not needed: the maximum fits, with room for a deploy on top."
    else:
        f.value = fits[-1]
        f.change = f"{s.name}: maxReplicas {s.hpa.max} → {f.value}"
        f.files = set_max(files, s, f.value)
        f.notes = [f"{f.value} pods is the most that fits with one deploy on top."]
    return f


def shrink(files: dict[str, str], repo: Repo, s: Service) -> Fix:
    f = Fix("pool", "Shrink the pool in each pod", "")
    b = ledger(repo)
    room = b.usable - (b.ceiling - b.row(s.name).connections)
    size = room // (s.max_pods * s.workers) - s.overflow
    if not s.pool_in_file:
        f.why_not = f"DB_POOL_SIZE of {s.name} is not written in its Deployment."
    elif size >= s.pool:
        f.why_not = "Not needed: the pools fit as they are."
    elif size < 1:
        f.why_not = f"Even one connection per worker does not fit {s.max_pods} pods."
    else:
        f.value = size
        f.change = f"{s.name}: DB_POOL_SIZE {s.pool} → {size}"
        f.files = set_env(files, s, "DB_POOL_SIZE", size)
    return f


def lift(files: dict[str, str], repo: Repo, s: Service) -> Fix:
    f = Fix("raise", "Raise max_connections", "")
    db = repo.db
    if not db.explicit:
        f.why_not = "The limit is already the default for this memory size. More needs a larger tier."
    elif not db.tier_default:
        f.why_not = f"The default for tier {db.tier[:40]!r} is not known here."
    elif db.tier_default <= db.max_connections:
        f.why_not = f"The limit is already at or above {db.tier_default}, the default for this memory size."
    else:
        f.value = db.tier_default
        f.change = f"{db.name}: max_connections {db.max_connections} → {f.value}"
        f.files = set_limit(files, db.file, f.value)
        if f.files is None:
            f.why_not = "max_connections is not a plain value next to its name, so it cannot be changed here."
        f.notes = [f"{f.value} is the Cloud SQL default for {db.tier}."]
    return f


def pooler(files: dict[str, str], repo: Repo, s: Service, traffic: float) -> Fix:
    f = Fix("pooler", "Put a pooler in front", "")
    if repo.poolers:
        f.why_not = "There is a pooler in these files already."
        return f
    if s.session_features:
        f.why_not = f"{s.name} uses {', '.join(s.session_features)}, which breaks when transactions share connections."
        return f
    if not s.host_in_file:
        f.why_not = f"DB_HOST of {s.name} is not written in its Deployment."
        return f
    if POOLER_PATH in files:
        f.why_not = f"{POOLER_PATH} exists already."
        return f
    b = ledger(repo)
    peak = max(v for _, v in repo.traffic[s.name]) * traffic / 100
    busy = peak * s.db_ms / 1000
    size = max(5, math.ceil(busy * 1.5 / POOLER_REPLICAS / 5) * 5)
    others = b.ceiling - b.row(s.name).connections
    rest = max((r.rollout for r in b.rows if r.name != s.name), default=0)
    if others + POOLER_REPLICAS * size + max(size, rest) > b.usable:
        f.why_not = (f"{busy:.0f} connections are busy at the peak. Half as many again, and room for a deploy, "
                     "do not fit beside the others.")
        return f
    clients = (s.max_pods + share(s.surge, s.max_pods, True)) * s.per_pod
    changed = set_env(files, s, "DB_HOST", "pgbouncer")
    f.value = size
    f.change = f"{s.name}: DB_HOST {s.host} → pgbouncer, {POOLER_REPLICAS} poolers with {size} connections each"
    f.files = changed and changed | {POOLER_PATH: POOLER.format(
        db=repo.db.name, size=size, replicas=POOLER_REPLICAS, clients=max(200, math.ceil(clients / 100) * 100))}
    f.notes = [f"{busy:.0f} connections are busy at the peak; {POOLER_REPLICAS * size} are held.",
               ("Before you merge: create the secret pgbouncer-users, and check that the service keeps no session "
                "state (SET, LISTEN, session advisory locks).")]
    return f


def all_fixes(files: dict[str, str], repo: Repo, traffic: float) -> list[Fix]:
    s = pick_target(repo)
    if s is None:
        return []
    return [cap(files, repo, s), shrink(files, repo, s), lift(files, repo, s), pooler(files, repo, s, traffic)]
