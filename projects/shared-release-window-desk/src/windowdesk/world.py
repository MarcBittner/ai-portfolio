"""Production as it would be after any set of changes, and the rules that say whether a step into it is safe.

A set of applied changes is a bit mask over the queue. The state after a set does not depend on the order,
because two changes that write the same thing are reported as a collision and never both planned.
"""

import heapq
from dataclasses import asdict, dataclass, field, replace
from functools import cache

from . import artefacts as art
from . import kube

REPLAN_MINUTES = 10
GIB = 2**30


@dataclass
class Finding:
    rule: str
    title: str
    detail: str
    fix: str = ""
    level: str = "break"
    evidence: list = field(default_factory=list)
    about: tuple = ()  # what it is about, so that the same problem is recognised in two states
    others: list = field(default_factory=list)  # changes on the other side of the conflict
    size: float = 1.0

    def public(self) -> dict:
        out = asdict(self)
        del out["about"], out["size"]
        return out


class World:
    def __init__(self, space: dict):
        self.space = space
        self.changes = space["changes"]
        self.index = {c["id"]: i for i, c in enumerate(self.changes)}
        self.keep = space["window"]["keep_way_back"]
        self.clouds = {c["name"]: c["cloud"] for c in space["clusters"]}
        self.live, self.live_versions, self.live_pools = {}, {}, {}
        for cluster in space["clusters"]:
            self.read_live(cluster)
        self.effects = [art.read_change(c, set(self.clouds)) for c in self.changes]
        self.creators, self.deleters = {}, {}
        for i, effect in enumerate(self.effects):
            for names, table in ((effect.creates, self.creators), (effect.deletes, self.deleters)):
                for name in names:
                    table.setdefault(name, []).append(i)
        names = {n for n in {*self.creators, *self.deleters} if not n.startswith("db:")}
        self.watched = {n: art.mentions(n) for n in names}
        self.uses = cache(self.uses_of)
        self.objects = cache(self.objects_after)
        self.check = cache(self.check_step)
        self.problems = cache(self.problems_in)
        self.way_back = cache(self.find_way_back)
        self.undo_findings = cache(self.check_undo)

    def read_live(self, cluster: dict):
        name = cluster["name"]
        text = art.Text(f"live:{name}", f"{name} live state", cluster["live"])
        try:
            self.live_versions[name] = kube.minor(cluster["version"])
            objects = art.read_objects(text, name)
        except (ValueError, TypeError, AttributeError, KeyError) as error:
            raise art.Unreadable(f"Live state of {name}: {error}") from error
        except RecursionError as error:
            raise art.Unreadable(f"Live state of {name}: nested too deeply to read.") from error
        for obj in objects:
            if obj.kind != "Node":
                self.live[obj.key] = obj
                continue
            labels = art.section(obj.doc, "metadata", "labels")
            pool_name = next((str(labels[k]) for k in kube.POOL_LABELS if labels.get(k)), "nodes")
            size = art.section(obj.doc, "status", "allocatable")
            pool = self.live_pools.setdefault((name, pool_name), art.Pool())
            pool.count += 1
            pool.cpu, pool.memory = kube.quantity(size["cpu"]), kube.quantity(size["memory"])
            pool.version = str(art.section(obj.doc, "status", "nodeInfo").get("kubeletVersion") or "")

    # --- the state after a set of changes ---

    def mask(self, ids) -> int:
        return sum(1 << self.index[i] for i in set(ids))

    def members(self, applied: int) -> list[int]:
        return [i for i in range(len(self.changes)) if applied >> i & 1]

    def objects_after(self, applied: int) -> dict:
        out = dict(self.live)
        for i in self.members(applied):
            out.update(self.effects[i].objects)
        return out

    def version(self, applied: int, cluster: str) -> int:
        out = self.live_versions[cluster]
        for i in self.members(applied):
            if cluster in self.effects[i].versions:
                out = self.effects[i].versions[cluster][1]
        return out

    def pools(self, applied: int) -> dict:
        """Live pools with each change on top. A size read from real nodes is kept until the machine type changes."""
        out = dict(self.live_pools)
        for i in self.members(applied):
            for key, (old, new, _, _) in self.effects[i].pools.items():
                if new is None:
                    out.pop(key, None)
                    continue
                now = out.get(key)
                same = now is not None and old is not None and old.size == new.size
                out[key] = art.Pool(new.count or (now.count if now else 0), now.cpu if same else new.cpu,
                                    now.memory if same else new.memory, new.version or (now.version if now else ""),
                                    new.size, True if same else new.sized)
        return out

    def exists(self, name: str, applied: int) -> bool:
        def among(table, wanted):
            return any(wanted >> i & 1 for i in table.get(name, []) + table.get(whole, []))

        whole = name.rpartition(".")[0] + ".*" if name.startswith("db:") else ""
        if among(self.creators, applied):
            return True
        if among(self.deleters, applied):
            return False
        return among(self.deleters, ~applied) or not among(self.creators, ~applied)

    def uses_of(self, key: tuple, who: int) -> dict:
        """identifier -> evidence, for the version of an object that change `who` writes (-1 is the live one)."""
        obj = self.live[key] if who < 0 else self.effects[who].objects[key]
        out = {f"db:{column}": where for column, where in obj.columns}
        if self.watched:
            for value, line in art.strings(obj.doc):
                for name, pattern in self.watched.items():
                    if name not in out and name in value and pattern.search(value):
                        out[name] = obj.text.line(line)
        return out

    def owner(self, key: tuple, applied: int) -> int:
        return next((i for i in reversed(self.members(applied)) if key in self.effects[i].objects), -1)

    def workloads(self, applied: int, cluster: str) -> list:
        return [o for o in self.objects(applied).values() if o.key[0] == cluster and o.kind in art.WORKLOADS]

    def replicas(self, obj, applied: int) -> int:
        """The fewest pods this workload is meant to run: an autoscaler's floor wins over the manifest."""
        for other in self.objects(applied).values():
            if other.kind == "HorizontalPodAutoscaler" and other.key[0] == obj.key[0] and other.key[3] == obj.key[3]:
                target = art.section(other.doc, "spec", "scaleTargetRef")
                if target.get("kind") == obj.kind and target.get("name") == obj.name:
                    return int(art.section(other.doc, "spec").get("minReplicas") or 1)
        stated = art.replicas(obj)
        if stated is None and obj.key in self.live:
            stated = art.replicas(self.live[obj.key])
        return 1 if stated is None else stated

    # --- problems a state has ---

    def problems_in(self, applied: int) -> dict:
        out = {}
        for key in self.objects(applied):
            told = set()
            for name, where in sorted(self.uses(key, self.owner(key, applied)).items(), key=lambda u: len(u[0])):
                if not self.exists(name, applied):
                    found = self.missing(key, name, where, applied)
                    # A queue's name and its URL are one queue: tell the reader once per line.
                    if name.startswith("db:") or (where.line, *found.others) not in told:
                        told.add((where.line, *found.others))
                        out[found.about] = found
        for cluster in self.live_versions:
            found = self.capacity(applied, cluster)
            if found:
                out[found.about] = found
        return out

    def missing(self, key, name, where, applied) -> Finding:
        thing, who = name.removeprefix("db:"), key[4]
        short = thing if len(thing) < 60 else "…" + thing[-50:]
        whole = name.rpartition(".")[0] + ".*" if name.startswith("db:") else ""
        gone = [i for i in self.members(applied) for n in (name, whole) if n in self.effects[i].deletes]
        if gone:
            i, cid = gone[0], self.changes[gone[0]]["id"]
            effect = self.effects[i].deletes
            movers = [self.changes[j]["id"] for j, e in enumerate(self.effects)
                      if not applied >> j & 1 and key in e.objects and name not in self.uses(key, j)]
            return Finding(
                "missing", f"{who} still uses {short}",
                f"{cid} removes {short}. {key[2]} {who} in {key[0]} reads it and breaks at its next call or restart.",
                f"{' or '.join(movers)} moves {who} off it. Run it first." if movers else f"Move {who} off it first.",
                evidence=[effect.get(name) or effect[whole], where], about=("missing", key, name), others=[cid])
        makers = [i for i in self.creators.get(name, []) + self.creators.get(whole, [])]
        ids = [self.changes[i]["id"] for i in makers]
        effect = self.effects[makers[0]].creates
        return Finding(
            "missing", f"{who} needs {short}, which is not there yet", f"{' or '.join(ids)} creates it.",
            f"Run {' or '.join(ids)} first.", evidence=[where, effect.get(name) or effect[whole]],
            about=("missing", key, name), others=ids)

    def capacity(self, applied: int, cluster: str):
        pools = {k[1]: p for k, p in self.pools(applied).items() if k[0] == cluster}
        if not pools or not all(p.sized for p in pools.values()):
            return None
        have_cpu, have_mem = (sum(p.count * getattr(p, f) for p in pools.values()) for f in ("cpu", "memory"))
        nodes = sum(p.count for p in pools.values())
        rows, need_cpu, need_mem = [], 0.0, 0.0
        for obj in self.workloads(applied, cluster):
            cpu, memory = art.requests(obj)
            pods = nodes if obj.kind == "DaemonSet" else self.replicas(obj, applied)
            need_cpu, need_mem = need_cpu + pods * cpu, need_mem + pods * memory
            rows.append((pods * cpu, pods, cpu, obj))
        over_cpu, over_mem = need_cpu - have_cpu, need_mem - have_mem
        if max(over_cpu, over_mem / GIB) <= 1e-6:
            return None
        rows.sort(key=lambda r: -r[0])
        tight = (f"cpu: requests of {need_cpu:.4g} cores against {have_cpu:.4g}" if over_cpu > 1e-6 else
                 f"memory: requests of {need_mem / GIB:.4g} GiB against {have_mem / GIB:.4g}")
        writers = [i for i in self.members(applied) if any(k[0] == cluster for k in self.effects[i].pools)
                   or any(k[0] == cluster and k[2] in art.WORKLOADS for k in self.effects[i].objects)]
        evidence = [w for i in writers for k, (_, _, w, _) in self.effects[i].pools.items() if k[0] == cluster]
        spec = art.section(rows[0][3].doc, "spec")
        if hasattr(spec, "lines") and "replicas" in spec.lines:
            evidence.append(rows[0][3].text.line(spec.lines["replicas"]))
        return Finding(
            "capacity", f"Pods will not fit on {cluster}",
            f"Not enough {tight} on {nodes} nodes. The largest is {rows[0][3].name}: {rows[0][1]} pods of {rows[0][2]:g}.",
            "Add a node, lower the requests, or hold one side.", evidence=evidence, about=("capacity", cluster),
            others=[self.changes[i]["id"] for i in writers], size=max(over_cpu / have_cpu if have_cpu else 1,
                                                                      over_mem / have_mem if have_mem else 1))

    def new_problems(self, before: int, after: int) -> list[Finding]:
        old = self.problems(before)
        return [f for k, f in self.problems(after).items() if k not in old or f.size > old[k].size + 1e-9]

    # --- one step forward ---

    def check_step(self, applied: int, i: int) -> list[Finding]:
        """What goes wrong, or needs care, if change i runs when `applied` has already run."""
        effect, me, after = self.effects[i], self.changes[i]["id"], applied | 1 << i
        out = [Finding("unreadable", "This desk cannot read all of it", reason,
                       "Nothing unread is waved through. Fix or remove the part named here.", evidence=[where],
                       about=("unreadable", reason)) for reason, where in effect.unread]
        out += self.collisions(applied, i)
        out += self.versions(applied, i)
        for key, obj in effect.objects.items():
            found = self.served(obj, self.version(after, key[0]), after)
            if found:
                out.append(found)
        for (cluster, pool), (old, new, where, replaced) in effect.pools.items():
            if old and self.drains(old, new, replaced):
                out += self.drain(applied, cluster, pool, old, new, where, me)
        out += [f for f in self.new_problems(applied, after)]
        out += self.lost_ways_back(applied, i)
        for title, detail, where in effect.notes:
            out.append(Finding("note", title, detail, level="warn", evidence=[where], about=("note", title)))
        for f in out:
            f.others = [o for o in f.others if o != me]
        return out

    def collisions(self, applied: int, i: int) -> list[Finding]:
        effect, state, out = self.effects[i], self.changes[i]["state"], []
        for j in self.members(applied & ~(1 << i)):
            other, cid = self.effects[j], self.changes[j]["id"]
            same = state and state == self.changes[j]["state"] and effect.addresses and other.addresses
            shared = [(f"{k[2]} {k[4]}", other.objects[k].at, o.at) for k, o in effect.objects.items()
                      if k in other.objects and other.objects[k].doc != o.doc]
            shared += [(a, other.addresses[a], w) for a, w in effect.addresses.items() if same and a in other.addresses]
            shared += [(f"node pool {k[1]}", other.pools[k][2], p[2]) for k, p in effect.pools.items()
                       if k in other.pools and not (same and shared)]
            if shared:
                name, theirs, mine = shared[0]
                out.append(Finding(
                    "collision", f"{cid} writes the same {name}",
                    f"Two pipelines set {name} to different things. The one that runs last silently undoes the other.",
                    "Merge the two changes, or hold one.", evidence=[theirs, mine], about=("collision", j), others=[cid]))
            elif same:
                out.append(Finding(
                    "stale", f"Plan again after {cid}",
                    f"Both saved plans were made against state {state}. Once {cid} is applied, Terraform refuses this one "
                    f"as stale. Allow {REPLAN_MINUTES} minutes for a new plan and read it before you apply.",
                    level="warn", evidence=[next(iter(effect.addresses.values()))], about=("stale", j), others=[cid]))
        return out

    def versions(self, applied: int, i: int) -> list[Finding]:
        out, effect = [], self.effects[i]
        for cluster, (_, target, where) in effect.versions.items():
            now = self.version(applied, cluster)
            if target > now + 1:
                text = f"{cluster} runs 1.{now}. The control plane moves one minor version at a time, so 1.{target} is refused."
            elif target < now:
                text = f"{cluster} runs 1.{now}. A control plane is not taken back to 1.{target}."
            else:
                continue
            out.append(Finding("version", f"{cluster} cannot go from 1.{now} to 1.{target}", text,
                               f"Upgrade to 1.{now + 1} first." if target > now else "", evidence=[where],
                               about=("version", cluster)))
        for (cluster, pool), (_, new, where, _) in effect.pools.items():
            if not new or not new.version or cluster not in self.live_versions:
                continue
            nodes, plane = kube.minor(new.version), self.version(applied | 1 << i, cluster)
            if nodes > plane:
                out.append(Finding("version", f"Pool {pool} would be ahead of its control plane",
                                   f"Nodes on 1.{nodes}, control plane on 1.{plane}. Nodes may lag, never lead.",
                                   "Upgrade the control plane first.", evidence=[where], about=("version", cluster, pool)))
        return out

    def served(self, obj, minor: int, applied: int):
        first, removed = kube.SERVED.get((obj.api, obj.kind), (0, None))
        cluster, version = obj.key[0], obj.api.rpartition("/")[2]
        if removed is not None and minor >= removed:
            movers = [i for i in self.members(applied) if cluster in self.effects[i].versions]
            newer = [api for (api, kind), (since, end) in kube.SERVED.items()
                     if kind == obj.kind and since <= minor and (end is None or end > minor)]
            before = f"Run it before {self.changes[movers[-1]]['id']}, or change" if movers else "Change"
            return Finding(
                "api", f"{obj.kind} {version} is gone in 1.{removed}",
                f"{cluster} would be on 1.{minor}, so applying {obj.kind} {obj.name} fails. The dry run passed because "
                f"the cluster was still older then.",
                f"{before} the manifest to {newer[-1]}." if newer else "Remove it from the chart.",
                evidence=[obj.at] + [self.effects[i].versions[cluster][2] for i in movers[-1:]],
                about=("api", obj.key), others=[self.changes[i]["id"] for i in movers[-1:]])
        if minor < first:
            return Finding("api", f"{obj.kind} {version} is not served before 1.{first}",
                           f"{cluster} is on 1.{minor}, so applying {obj.kind} {obj.name} fails.",
                           "Run it after the upgrade.", evidence=[obj.at], about=("api", obj.key))
        return None

    @staticmethod
    def drains(old, new, replaced) -> bool:
        return replaced or new is None or new.count < old.count or new.size != old.size or new.version != old.version

    def drain(self, applied, cluster, pool, old, new, where, me) -> list[Finding]:
        out, objects = [], self.objects(applied)
        for budget in objects.values():
            if budget.kind != "PodDisruptionBudget" or budget.key[0] != cluster:
                continue
            covered = [o for o in self.workloads(applied, cluster) if o.kind != "DaemonSet" and self.selects(budget, o)]
            here = [o for o in covered if self.may_run_on(o, pool)]
            total = sum(self.replicas(o, applied) for o in covered)
            spec = art.section(budget.doc, "spec")
            if not here or not total:
                continue
            if spec.get("maxUnavailable") is not None:
                allowed, field_name = kube.share(spec["maxUnavailable"], total), "maxUnavailable"
            elif spec.get("minAvailable") is not None:
                allowed, field_name = total - kube.share(spec["minAvailable"], total), "minAvailable"
            else:
                continue
            if allowed > 0:
                continue
            name = here[0].name
            shrink = new is not None and old.version == new.version and old.size == new.size and new.count < old.count
            if shrink and self.clouds[cluster] == "AWS":
                title = f"Shrinking pool {pool} cuts {name} below its budget"
                end = "EKS does not honour the budget when a node group shrinks, so the pods are ended anyway."
            else:
                title = f"Node drain hangs on {name}"
                end = f"Pool {pool} has to evict them, every eviction is refused, and the step times out half done."
            helpers = [c["id"] for j, c in enumerate(self.changes) if not applied >> j & 1 and c["id"] != me
                       and self.would_clear(applied | 1 << j, budget.key)]
            evidence = [budget.text.line(spec.lines[field_name])]
            workload = art.section(here[0].doc, "spec")
            if "replicas" in getattr(workload, "lines", {}):
                evidence.append(here[0].text.line(workload.lines["replicas"]))
            out.append(Finding(
                "drain", title,
                f"{name} runs {total} pod{'s' if total > 1 else ''} and its budget ({field_name} "
                f"{spec[field_name]}) lets 0 of them go. {end}",
                f"{' or '.join(helpers)} clears this. Run it first." if helpers else
                f"Raise the replicas of {name} or loosen the budget first.",
                evidence=evidence + [where], about=("drain", budget.key), others=helpers))
        return out

    def would_clear(self, applied: int, key: tuple) -> bool:
        budget = self.objects(applied)[key]
        total = sum(self.replicas(o, applied) for o in self.workloads(applied, key[0])
                    if o.kind != "DaemonSet" and self.selects(budget, o))
        spec = art.section(budget.doc, "spec")
        if spec.get("maxUnavailable") is not None:
            return kube.share(spec["maxUnavailable"], total) > 0
        return total - kube.share(spec.get("minAvailable") or 0, total) > 0

    @staticmethod
    def selects(budget, workload) -> bool:
        if budget.key[3] != workload.key[3]:
            return False
        labels = art.section(workload.doc, "spec", "template", "metadata", "labels")
        selector = art.section(budget.doc, "spec", "selector")
        for rule in selector.get("matchExpressions") or []:
            has, wanted = labels.get(rule.get("key")), rule.get("values") or []
            if {"In": has not in wanted, "NotIn": has in wanted, "Exists": has is None,
                    "DoesNotExist": has is not None}.get(rule.get("operator"), False):
                return False
        return all(str(labels.get(k)) == str(v) for k, v in art.section(selector, "matchLabels").items())

    @staticmethod
    def may_run_on(workload, pool: str) -> bool:
        wanted = art.section(workload.doc, "spec", "template", "spec", "nodeSelector")
        return all(str(wanted[k]) == pool for k in kube.POOL_LABELS if k in wanted)

    # --- the way back ---

    def lost_ways_back(self, applied: int, i: int) -> list[Finding]:
        out, after, me = [], applied | 1 << i, self.changes[i]
        if not self.effects[i].one_way:
            if self.way_back(after, i) is None:
                why = self.why_stuck(after, i)
                out.append(Finding("noreturn", "This one has no way back", why.detail, "Be ready to fix it forward.", "warn",
                                   why.evidence, ("noreturn",), why.others))
            return out
        for j in self.members(applied & ~(1 << i)):
            if self.way_back(applied, j) is None or self.way_back(after, j) is not None:
                continue
            other, why = self.changes[j], self.why_stuck(after, j)
            out.append(Finding(
                "lock", f"It takes away the way back from {other['id']}",
                f"{self.effects[i].one_way[0][0]} After that, {other['title']} cannot be rolled back. {why.detail}",
                f"Hold {me['id']} for the next window, once {other['id']} has proved itself.",
                "break" if self.keep else "warn", [self.effects[i].one_way[0][1], *why.evidence[-1:]], ("lock", j),
                [other["id"]]))
        return out

    def check_undo(self, applied: int, i: int) -> list[Finding]:
        """What goes wrong if change i, and only it, is taken back out of `applied`."""
        effect, before = self.effects[i], applied & ~(1 << i)
        if effect.one_way:
            reason, where = effect.one_way[0]
            return [Finding("one-way", "It cannot be undone", reason, evidence=[where])]
        out, restored = [], self.objects(before)
        for found in self.new_problems(applied, before):
            if found.rule == "missing" and found.about[1] in effect.objects and found.others:
                thing = found.about[2].removeprefix("db:")
                found = replace(found, detail=f"The version it returns to reads {thing}, which {found.others[0]} removes.")
            out.append(found)
        for key in effect.objects:
            if key in restored:
                found = self.served(restored[key], self.version(before, key[0]), before)
                if found:
                    found.detail = f"The old {restored[key].kind} uses {restored[key].api}, which the cluster no longer serves."
                    out.append(found)
        for (cluster, pool), (old, new, where, replaced) in effect.pools.items():
            if new and self.drains(new, old, replaced):
                out += self.drain(before, cluster, pool, new, old, where, "")
        return out

    def find_way_back(self, applied: int, target: int):
        """The fewest undo steps, then the fewest minutes, that take change `target` out safely. None if there is no way."""
        heap, seen = [(0, 0, (), applied)], set()
        while heap:
            steps, minutes, path, state = heapq.heappop(heap)
            if not state >> target & 1:
                return path
            if state in seen:
                continue
            seen.add(state)
            for i in self.members(state):
                after = state & ~(1 << i)
                if after not in seen and not self.undo_findings(state, i):
                    heapq.heappush(heap, (steps + 1, minutes + self.changes[i]["undo_minutes"], (*path, i), after))
        return None

    def why_stuck(self, applied: int, i: int) -> Finding:
        found = self.undo_findings(applied, i)
        # An empty list cannot happen while there is no way back, because undoing i alone would then be one.
        return next((f for f in found if f.rule != "missing" or f.others), found[0])

    def minutes(self, applied: int, i: int) -> int:
        again = any(f.rule == "stale" for f in self.check(applied, i))
        return self.changes[i]["minutes"] + (REPLAN_MINUTES if again else 0)


