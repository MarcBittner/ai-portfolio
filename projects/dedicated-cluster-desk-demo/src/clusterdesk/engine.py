"""A made-up bare-metal fleet and the controller that carves dedicated clusters out of it."""

import re

RACKS = ("r1", "r2", "r3")
PER_RACK = 6
VERSIONS = ("1.31.6", "1.32.2", "1.33.0")
BAD_VERSION = "1.33.0"
BACKENDS = ("redfish", "netboot")
TENANTS = ("aster", "birch", "cedar", "dune")
LEASE_TICKS = 2
MAX_CLUSTERS = 8
NEXT_PHASE = {"reserved": "imaging", "imaging": "joining", "joining": "ready", "draining": "wiping", "wiping": "free"}
NAME = re.compile(r"[a-z]([a-z0-9-]{0,18}[a-z0-9])?\Z")


class Refused(Exception):
    def __init__(self, errors):
        super().__init__("; ".join(f"{e['field']}: {e['message']}" for e in errors))
        self.errors = errors


class World:
    def __init__(self):
        self.tick = 0
        self.rv = 0
        self.nodes = {f"{r}-n{i}": {"rack": r, "phase": "free", "owners": [], "rv": 0, "healthy": True, "wiped": True, "version": None} for r in RACKS for i in range(1, PER_RACK + 1)}
        self.clusters = {}
        self.lease = {"holder": "ctrl-a", "token": 1, "expires": LEASE_TICKS}
        self.replicas = {"ctrl-a": "up", "ctrl-b": "up"}
        self.stale = None
        self.checks = True
        self.backend = BACKENDS[0]
        self.rollout = None
        self.log = []

    def say(self, who, text):
        self.log.append({"tick": self.tick, "who": who, "text": text})
        del self.log[:-80]

    def touch(self, obj):
        self.rv += 1
        obj["rv"] = self.rv

    # admission: the only way a Cluster object gets into the store
    def admit(self, name, tenant, gpu_nodes, version):
        errors = []

        def bad(field, message):
            errors.append({"field": field, "message": message})

        if not isinstance(name, str) or not NAME.match(name):
            bad("metadata.name", "lower-case letters, digits and '-', starts with a letter, at most 20 characters")
        elif name in self.clusters:
            bad("metadata.name", f"a cluster called {name} already exists")
        if tenant not in TENANTS:
            bad("spec.tenant", "must be one of " + ", ".join(TENANTS))
        if not isinstance(gpu_nodes, int) or isinstance(gpu_nodes, bool) or not 1 <= gpu_nodes <= 8:
            bad("spec.gpuNodes", "a whole number from 1 to 8")
        if version not in VERSIONS:
            bad("spec.version", "must be one of " + ", ".join(VERSIONS))
        elif version == BAD_VERSION:
            bad("spec.version", f"{BAD_VERSION} has not passed its rollout: new clusters cannot start on it")
        if len(self.clusters) >= MAX_CLUSTERS:
            bad("metadata", f"this demo holds {MAX_CLUSTERS} clusters: delete one first")
        if errors:
            self.say("admission", f"refused {str(name)[:30]!r}: {errors[0]['field']}")
            raise Refused(errors)
        c = {"tenant": tenant, "gpuNodes": gpu_nodes, "version": version, "deleting": False, "phase": "Pending", "note": "waiting for the controller", "generation": 1}
        self.touch(c)
        self.clusters[name] = c
        self.say("admission", f"accepted Cluster/{name} for {tenant}: {gpu_nodes} GPU node(s), {version}")

    def delete(self, name):
        c = self._cluster(name)
        c["deleting"] = True
        self.touch(c)
        self.say("api", f"delete asked for Cluster/{name}: finalizer holds it until every node is drained and wiped")

    def _cluster(self, name):
        if name not in self.clusters:
            raise Refused([{"field": "metadata.name", "message": "no such cluster"}])
        return self.clusters[name]

    def held(self, name):
        return [n for n, v in self.nodes.items() if name in v["owners"]]

    def free_nodes(self, mine=()):
        """Free healthy nodes, the one in the rack this cluster uses least first."""
        use = {r: sum(1 for n in mine if self.nodes[n]["rack"] == r) for r in RACKS}
        free = [n for n, v in self.nodes.items() if v["phase"] == "free" and v["healthy"] and not v["owners"]]
        return sorted(free, key=lambda n: (use[self.nodes[n]["rack"]], n))

    # every controller write goes through here
    def claim(self, who, token, node, seen_rv, cluster):
        v = self.nodes[node]
        if self.checks:
            if token != self.lease["token"]:
                self.say("provisioner", f"refused {who}: fencing token {token} is older than {self.lease['token']}; {node} untouched")
                return False
            if seen_rv != v["rv"]:
                self.say("store", f"refused {who}: {node} changed since it was read (resourceVersion {seen_rv} != {v['rv']})")
                return False
        v["owners"].append(cluster)
        v.update(phase="reserved", wiped=False)
        self.touch(v)
        self.say(who, f"claimed {node} for Cluster/{cluster}")
        return True

    def step(self):
        self.tick += 1
        leader = self._elect()
        for n, v in self.nodes.items():
            if v["phase"] in NEXT_PHASE and v["healthy"]:
                v["phase"] = NEXT_PHASE[v["phase"]]
                if v["phase"] == "ready":
                    v["version"] = self.clusters[v["owners"][0]]["version"] if v["owners"] and v["owners"][0] in self.clusters else None
                if v["phase"] == "free":
                    self.say("provisioner", f"{n} wiped and back in the free pool")
                    v.update(owners=[], wiped=True, version=None)
                self.touch(v)
        if self.stale and self.replicas[self.stale["who"]] == "stalled" and self.tick >= self.stale["wakes"]:
            s, self.stale = self.stale, None
            self.replicas[s["who"]] = "up"
            self.say(s["who"], f"woke up and sends the write it prepared before it stalled: {s['node']} -> Cluster/{s['cluster']}")
            if s["cluster"] in self.clusters:
                self.claim(s["who"], s["token"], s["node"], s["rv"], s["cluster"])
        if leader:
            self._reconcile(leader)

    def _elect(self):
        holder = self.lease["holder"]
        if self.replicas[holder] == "up":
            self.lease["expires"] = self.tick + LEASE_TICKS
            return holder
        if self.tick < self.lease["expires"]:
            self.say("lease", f"{holder} is silent; its lease runs until tick {self.lease['expires']}")
            return None
        for other, state in self.replicas.items():
            if state == "up":
                self.lease = {"holder": other, "token": self.lease["token"] + 1, "expires": self.tick + LEASE_TICKS}
                self.say("lease", f"{other} is now leader with fencing token {self.lease['token']}")
                return other
        return None

    def _reconcile(self, who):
        """Level-triggered: each pass reads what is there and does the next thing, whatever happened before."""
        for name, c in list(self.clusters.items()):
            mine = self.held(name)
            if c["deleting"]:
                for n in mine:
                    if self.nodes[n]["phase"] not in ("draining", "wiping"):
                        self._drain(who, n)
                if not mine:
                    del self.clusters[name]
                    if self.rollout and name in self.rollout["waiting"]:
                        self.rollout["waiting"].remove(name)
                    self.say(who, f"finalizer removed: Cluster/{name} is gone")
                    continue
                self._status(c, "Deleting", f"{len(mine)} node(s) still draining or wiping")
                continue
            for n in mine:
                if not self.nodes[n]["healthy"] and self.nodes[n]["phase"] != "quarantined":
                    self.nodes[n].update(phase="quarantined", owners=[])
                    self.touch(self.nodes[n])
                    self.say(who, f"{n} is unhealthy: cordoned and quarantined, a replacement is needed")
            mine = self.held(name)
            live = [n for n in mine if self.nodes[n]["phase"] not in ("draining", "wiping")]
            want = c["gpuNodes"] - len(live)
            while want > 0:
                free = self.free_nodes(live)
                if not free:
                    break
                n = free[0]
                self.claim(who, self.lease["token"], n, self.nodes[n]["rv"], name)
                live.append(n)
                want -= 1
            ready = sum(1 for n in live if self.nodes[n]["phase"] == "ready")
            if want > 0:
                self._status(c, "Pending", f"{ready} of {c['gpuNodes']} ready; waiting for {want} free node(s)")
            elif ready < c["gpuNodes"]:
                self._status(c, "Provisioning", f"{ready} of {c['gpuNodes']} ready ({self.backend} backend)")
            else:
                self._status(c, "Ready", f"{ready} of {c['gpuNodes']} ready on {c['version']}")
        if self.rollout and self.rollout["state"] == "running":
            self._roll(who)

    def _drain(self, who, n):
        self.nodes[n]["phase"] = "draining"
        self.touch(self.nodes[n])
        self.say(who, f"draining {n}")

    def _status(self, c, phase, note):
        if (c["phase"], c["note"]) != (phase, note):
            c.update(phase=phase, note=note)
            self.touch(c)

    def start_rollout(self, version):
        if version not in VERSIONS:
            raise Refused([{"field": "rollout.version", "message": "must be one of " + ", ".join(VERSIONS)}])
        if self.rollout and self.rollout["state"] == "running":
            raise Refused([{"field": "rollout", "message": "a rollout is already running"}])
        targets = [n for n, c in self.clusters.items() if not c["deleting"] and c["version"] != version]
        if not targets:
            raise Refused([{"field": "rollout.version", "message": "no cluster needs it: create a cluster or choose another version"}])
        if any(self.clusters[n]["phase"] != "Ready" for n in targets):
            raise Refused([{"field": "rollout", "message": "every cluster must be Ready first: press Run until settled"}])
        targets.sort(key=lambda n: (self.clusters[n]["gpuNodes"], n))
        self.rollout = {"to": version, "state": "running", "waiting": targets[1:], "now": targets[0], "from": None, "done": []}
        self.say("rollout", f"{version}: canary is Cluster/{targets[0]} (the smallest), {len(targets) - 1} wait")

    def _roll(self, who):
        r = self.rollout
        c = self.clusters.get(r["now"])
        if c and not c["deleting"]:
            if r["from"] is None:
                r["from"] = c["version"]
                self._set_version(r["now"], r["to"])
                return
            if c["phase"] != "Ready":
                return
            if r["to"] == BAD_VERSION and c["version"] == BAD_VERSION:
                r["state"] = "rolled back"
                self.say("health gate", f"GPU device plugin does not register on {BAD_VERSION}: Cluster/{r['now']} goes back to {r['from']}, {len(r['waiting'])} cluster(s) never touched")
                self._set_version(r["now"], r["from"])
                return
            r["done"].append(r["now"])
            self.say("health gate", f"Cluster/{r['now']} passed on {r['to']}")
        if r["waiting"]:
            r["now"], r["from"] = r["waiting"].pop(0), None
        else:
            r["state"] = "complete"
            self.say("rollout", f"{r['to']} complete on {len(r['done'])} cluster(s)")

    def _set_version(self, name, version):
        c = self.clusters[name]
        c["version"] = version
        c["generation"] += 1
        self.touch(c)
        for n in self.held(name):
            self.nodes[n].update(phase="imaging")
            self.touch(self.nodes[n])
        self._status(c, "Provisioning", f"re-imaging to {version}")

    # faults
    def kill_leader(self):
        holder = self.lease["holder"]
        if "down" in self.replicas.values():
            self.replicas = {k: "up" for k in self.replicas}
            self.stale = None
            self.say("you", "restarted the stopped controller; it rejoins as standby")
            return
        self.replicas[holder] = "down"
        self.stale = None
        other = next(k for k in self.replicas if k != holder)
        self.replicas[other] = "up"
        self.say("you", f"killed the leader {holder}")

    def stall_leader(self):
        if self.stale:
            raise Refused([{"field": "controller", "message": "a controller is already stalled: run a few steps"}])
        holder = self.lease["holder"]
        if self.replicas[holder] != "up":
            raise Refused([{"field": "controller", "message": "the leader is down: run steps until the standby takes over"}])
        waiting = [n for n, c in self.clusters.items() if not c["deleting"] and c["gpuNodes"] > len(self.held(n))]
        spare = [t for t in ("train", "serve", "eval", "batch") if t not in self.clusters]
        while len(waiting) < 2 and spare and len(self.clusters) < MAX_CLUSTERS:
            name = spare.pop(0)
            self.admit(name, TENANTS[len(self.clusters) % len(TENANTS)], 2, VERSIONS[0])
            waiting.append(name)
        free = self.free_nodes()
        if len(waiting) < 2 or not free:
            raise Refused([{"field": "controller", "message": "needs two waiting clusters and a free node: press Start over"}])
        node, target = free[0], waiting[-1]
        self.stale = {"who": holder, "token": self.lease["token"], "node": node, "rv": self.nodes[node]["rv"], "cluster": target, "wakes": self.tick + LEASE_TICKS + 2}
        self.replicas[holder] = "stalled"
        self.replicas = {k: ("up" if v == "down" else v) for k, v in self.replicas.items()}
        self.say("you", f"stalled {holder} just before it wrote {node} -> Cluster/{target}")

    def fail_node(self):
        busy = sorted(n for n, v in self.nodes.items() if v["phase"] == "ready" and v["healthy"])
        if not busy:
            raise Refused([{"field": "node", "message": "no node is serving a cluster yet: create one and run until settled"}])
        self.nodes[busy[0]]["healthy"] = False
        self.touch(self.nodes[busy[0]])
        self.say("you", f"hardware fault on {busy[0]}")

    def settled(self):
        return (not self.stale and all(v["phase"] not in NEXT_PHASE for v in self.nodes.values() if v["healthy"])
                and not (self.rollout and self.rollout["state"] == "running")
                and all(c["phase"] in ("Ready", "Pending") and not c["deleting"] for c in self.clusters.values()))

    def run(self):
        for i in range(60):
            self.step()
            if i >= 1 and self.settled():
                return

    def invariants(self):
        twice = [n for n, v in self.nodes.items() if len(v["owners"]) > 1]
        dirty = [n for n, v in self.nodes.items() if v["phase"] == "free" and not v["wiped"]]
        one_rack = [name for name, c in self.clusters.items() if c["phase"] == "Ready" and c["gpuNodes"] > 1 and len({self.nodes[n]["rack"] for n in self.held(name)}) < 2]
        return [
            {"text": "No node belongs to two clusters", "ok": not twice, "bad": twice},
            {"text": "No node returns to the free pool without a wipe", "ok": not dirty, "bad": dirty},
            {"text": "A ready cluster of two or more nodes spans two or more racks", "ok": not one_rack, "bad": one_rack},
        ]

    def manifest(self, name):
        c = self._cluster(name)
        nodes = "".join(f"\n    - name: {n}\n      phase: {self.nodes[n]['phase']}\n      rack: {self.nodes[n]['rack']}" for n in self.held(name)) or " []"
        return (f"apiVersion: compute.example.com/v1\nkind: Cluster\nmetadata:\n  name: {name}\n  generation: {c['generation']}\n  resourceVersion: \"{c['rv']}\"\n"
                f"  finalizers: [compute.example.com/wipe-before-release]\n" + ("  deletionTimestamp: set\n" if c["deleting"] else "")
                + f"spec:\n  tenant: {c['tenant']}\n  gpuNodes: {c['gpuNodes']}\n  version: {c['version']}\nstatus:\n  phase: {c['phase']}\n  message: {c['note']}\n  nodes:{nodes}\n")

    def view(self):
        return {
            "tick": self.tick,
            "nodes": [{"name": n, "rack": v["rack"], "phase": v["phase"], "owners": v["owners"], "healthy": v["healthy"], "version": v["version"]} for n, v in self.nodes.items()],
            "clusters": [{"name": n, **{k: c[k] for k in ("tenant", "gpuNodes", "version", "phase", "note")}, "yaml": self.manifest(n)} for n, c in self.clusters.items()],
            "lease": self.lease,
            "replicas": self.replicas,
            "checks": self.checks,
            "backend": self.backend,
            "rollout": self.rollout,
            "invariants": self.invariants(),
            "log": self.log[::-1],
            "settled": self.settled(),
        }
