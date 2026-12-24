"""Which nodes a pod may run on: the kube-scheduler's required filters, in its order and its words."""

import math


def matches(selector, labels):
    if selector is None:
        return False
    wanted = selector.get("matchLabels")
    if wanted:
        for k in wanted:  # a plain loop: this runs millions of times on a large cluster
            if labels.get(k) != wanted[k]:
                return False
    rules = selector.get("matchExpressions")
    return not rules or all(_expression(e, labels) for e in rules)


def _expression(e, labels):
    key, op, values = e["key"], e["operator"], e.get("values") or []
    if op == "In":
        return key in labels and labels[key] in values
    if op == "NotIn":
        return labels.get(key) not in values
    if op == "Exists":
        return key in labels
    if op == "DoesNotExist":
        return key not in labels
    try:
        have, want = int(labels[key]), int(values[0])
    except (KeyError, ValueError, IndexError):
        return False
    return have > want if op == "Gt" else have < want


def node_terms(rule, node):
    """Terms are alternatives; an empty term matches nothing."""
    for term in rule.get("nodeSelectorTerms") or []:
        by_label, by_field = term.get("matchExpressions") or [], term.get("matchFields") or []
        if (by_label or by_field) and all(_expression(e, node.labels) for e in by_label) \
                and all(_expression(e, {"metadata.name": node.name}) for e in by_field):
            return True
    return False


def tolerates(pod, taint):
    for t in pod.spec.get("tolerations") or []:
        if t.get("effect") in (None, "", taint["effect"]) and (
                (not t.get("key") and t.get("operator") == "Exists")
                or (t.get("key") == taint["key"]
                    and (t.get("operator") == "Exists" or (t.get("value") or "") == (taint.get("value") or "")))):
            return True
    return False


def node_affinity(pod, node):
    if any(node.labels.get(k) != v for k, v in (pod.spec.get("nodeSelector") or {}).items()):
        return False
    rule = ((pod.spec.get("affinity") or {}).get("nodeAffinity") or {}).get("requiredDuringSchedulingIgnoredDuringExecution")
    return not rule or node_terms(rule, node)


def pod_terms(pod, kind):
    return ((pod.spec.get("affinity") or {}).get(kind) or {}).get("requiredDuringSchedulingIgnoredDuringExecution") or []


def in_term(term, owner_ns, other):
    if term.get("namespaceSelector") is None and other.ns not in (term.get("namespaces") or [owner_ns]):
        return False
    return matches(term.get("labelSelector"), other.labels)


def _places(sim, group):
    return [sim.nodes[p.node].labels for p in sim.members(group) if p.node in sim.nodes]


class Demand:
    """What one pod asks of any node. Everything that depends on the other pods is worked out once, not per node."""

    def __init__(self, pod, sim):
        self.pod = pod
        self.spreads = [self._spread(pod, c, sim) for c in pod.spec.get("topologySpreadConstraints") or []
                        if c.get("whenUnsatisfiable", "DoNotSchedule") == "DoNotSchedule"]
        self.near, self.apart, self.theirs = [], [], set()
        if sim.has_affinity:
            for term in pod_terms(pod, "podAffinity"):
                domains = self._domains(sim, term, pod.ns)
                self.near.append((term["topologyKey"], domains, not domains and in_term(term, pod.ns, pod)))
            self.apart = [(t["topologyKey"], self._domains(sim, t, pod.ns)) for t in pod_terms(pod, "podAntiAffinity")]
            for other in sim.site.groups:
                for t in other.keeps_apart:
                    if pod.group in sim.site.matching(t, lambda p, t=t, ns=other.ns: in_term(t, ns, p)):
                        key = t["topologyKey"]
                        self.theirs |= {(key, labels[key]) for labels in _places(sim, other.group) if key in labels}
        self.ports = {p.node for p in sim.pods.values() if p.host_ports & pod.host_ports} if pod.host_ports else set()

    @staticmethod
    def _domains(sim, term, ns):
        key = term["topologyKey"]
        return {labels[key] for g in sim.site.matching(term, lambda p: in_term(term, ns, p))
                for labels in _places(sim, g) if key in labels}

    @staticmethod
    def _spread(pod, c, sim):
        key, selector = c["topologyKey"], c.get("labelSelector")
        # A cordoned node still counts as a domain: nodeTaintsPolicy is Ignore unless set.
        counts = {n.labels[key]: 0 for n in sim.nodes.values() if key in n.labels and node_affinity(pod, n)}
        same = {k: pod.labels.get(k) for k in c.get("matchLabelKeys") or []}
        for g in sim.site.matching(c, lambda p: p.ns == pod.ns and matches(selector, p.labels)):
            for p in sim.members(g):
                if p.node in sim.nodes and p.state != "stopping" and all(p.labels.get(k) == v for k, v in same.items()):
                    domain = sim.nodes[p.node].labels.get(key)
                    if domain in counts:
                        counts[domain] += 1
        fewest = 0 if len(counts) < (c.get("minDomains") or 1) else min(counts.values(), default=0)
        return key, counts, fewest + int(c.get("maxSkew", 1)) - (1 if matches(selector, pod.labels) else 0)

    def why_not(self, node):
        """Reasons of the first filter that rejects this node, or an empty list when the pod fits."""
        pod = self.pod
        if node.cordoned and not tolerates(pod, {"key": "node.kubernetes.io/unschedulable", "effect": "NoSchedule"}):
            return ["node(s) were unschedulable"]
        taints = [t for t in node.taints if t.get("effect") in ("NoSchedule", "NoExecute")]
        if not node.ready:
            taints.append({"key": "node.kubernetes.io/not-ready", "effect": "NoSchedule"})
        if any(not tolerates(pod, t) for t in taints):
            return ["node(s) had untolerated taint(s)"]
        if not node_affinity(pod, node):
            return ["node(s) didn't match Pod's node affinity/selector"]
        if node.name in self.ports:
            return ["node(s) didn't have free ports for the requested pod ports"]
        short = ["Too many pods"] if node.count + 1 > node.capacity.get("pods", 110) else []
        for k, need in pod.requests.items():
            if need and need > node.capacity.get(k, 0) - node.used.get(k, 0) + 1e-6:
                short.append(f"Insufficient {k}")
        if short:
            return short
        if any(not node_terms(rule, node) for rule in pod.volume_rules):
            return ["node(s) didn't match PersistentVolume's node affinity"]
        for key, counts, most in self.spreads:
            if key not in node.labels:
                return ["node(s) didn't match pod topology spread constraints (missing required label)"]
            if counts.get(node.labels[key], 0) > most:
                return ["node(s) didn't match pod topology spread constraints"]
        if any(key not in node.labels or not (first or node.labels[key] in domains) for key, domains, first in self.near):
            return ["node(s) didn't match pod affinity rules"]
        if any(node.labels.get(key) in domains for key, domains in self.apart):
            return ["node(s) didn't match pod anti-affinity rules"]
        if any(node.labels.get(key) == value for key, value in self.theirs):
            return ["node(s) didn't satisfy existing pods anti-affinity rules"]
        return []


def failure_message(total, reasons):
    counted = sorted(f"{n} {why}" for why, n in reasons.items())
    return f"0/{total} nodes are available: {', '.join(counted)}."


def choose(pod, sim):
    """(node, None) or (None, message). Copies of one workload spread out first; then the emptiest node,
    or in the other variants an arbitrary one, because a real scheduler breaks near-ties its own way."""
    reasons, fits, demand = {}, [], Demand(pod, sim)
    for node in sim.nodes.values():
        why = demand.why_not(node)
        if why:
            for w in why:
                reasons[w] = reasons.get(w, 0) + 1
        else:
            fits.append(node)
    if not fits:
        return None, failure_message(len(sim.nodes), reasons)
    siblings = {}
    for p in sim.owned(pod.owner):
        if p.node and p.state != "stopping":
            siblings[p.node] = siblings.get(p.node, 0) + 1

    def rank(node):
        load = [node.used.get(k, 0) / node.capacity[k] for k in ("cpu", "memory") if node.capacity.get(k)]
        return siblings.get(node.name, 0), sim.dice() if sim.variant else math.fsum(load), node.name

    return min(fits, key=rank), None
