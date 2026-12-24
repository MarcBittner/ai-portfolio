"""The invented site: one distribution utility's on-premises cluster, as Kubernetes objects."""

GI = "Gi"

# name, role, rack, memory
NODES = [
    ("cp-1", "control-plane", "rack-a", 16), ("cp-2", "control-plane", "rack-b", 16), ("cp-3", "control-plane", "rack-c", 16),
    ("wrk-1", "worker", "rack-a", 62), ("wrk-2", "worker", "rack-b", 62), ("wrk-3", "worker", "rack-c", 62),
    ("cmp-1", "compute", "rack-a", 62), ("cmp-2", "compute", "rack-b", 62),
]

# ns, name, kind, memory Gi, cpu, seconds to Ready, nodes, options
WORKLOADS = [
    ("scada", "scada-frontend", "Deployment", 4, 2, 40, ["wrk-1", "wrk-3"], {"min": 1, "apart": True}),
    ("scada", "iccp-link", "Deployment", 2, 1, 70, ["wrk-2"], {"min": 1}),
    ("scada", "historian-db", "StatefulSet", 16, 3, 240, ["wrk-1", "wrk-2", "wrk-3"],
     {"maxu": 1, "local": 500, "grace": 60, "broken": ["wrk-3"]}),
    ("scada", "event-bus", "StatefulSet", 8, 2, 90, ["wrk-1", "wrk-2", "wrk-3"], {"maxu": 1, "local": 200}),
    ("oms", "outage-api", "Deployment", 3, 1, 35, ["wrk-1", "wrk-2", "wrk-3"], {"min": 2}),
    ("oms", "switching-orders", "Deployment", 2, 1, 45, ["wrk-1", "wrk-2"], {"min": 1}),
    ("oms", "map-tiles", "Deployment", 2, 1, 60, ["wrk-3", "wrk-3"], {}),
    ("adms", "power-flow", "Deployment", 40, 8, 300, ["cmp-1"], {"compute": True}),
    ("adms", "training-simulator", "Deployment", 36, 6, 200, ["cmp-2"], {"compute": True}),
    ("adms", "load-forecast", "Deployment", 6, 2, 50, ["wrk-2"], {}),
    ("monitoring", "prometheus", "StatefulSet", 8, 1, 75, ["wrk-2"], {"network": 100}),
    ("kube-system", "coredns", "Deployment", 0.25, 0.1, 10, ["cp-1", "cp-2"], {"cp": True}),
    ("kube-system", "kube-proxy", "DaemonSet", 0.25, 0.1, 5, [], {}),
    ("monitoring", "node-exporter", "DaemonSet", 0.25, 0.1, 5, [], {}),
]

CP_TAINT = {"key": "node-role.kubernetes.io/control-plane", "effect": "NoSchedule"}
CMP_TAINT = {"key": "dedicated", "value": "compute", "effect": "NoSchedule"}


def mem(gi):
    return f"{int(gi * 1024)}Mi"


def node(name, role, rack, memory):
    taints = {"control-plane": [CP_TAINT], "compute": [CMP_TAINT]}.get(role, [])
    size = {"cpu": "16", "memory": f"{memory}Gi", "pods": "110", "ephemeral-storage": "200Gi"}
    return {
        "apiVersion": "v1", "kind": "Node",
        "metadata": {"name": name, "labels": {
            "kubernetes.io/hostname": name, "kubernetes.io/os": "linux", "kubernetes.io/arch": "amd64",
            f"node-role.kubernetes.io/{role}": "", "topology.kubernetes.io/zone": rack}},
        "spec": {"taints": taints} if taints else {},
        "status": {"capacity": size, "allocatable": size},
    }


def workload(ns, name, kind, memory, cpu, _start, nodes, o):
    labels = {"app": name}
    spec = {"containers": [{
        "name": name, "image": f"registry.site.example/{name}:4.2.1",
        "resources": {"requests": {"cpu": f"{int(cpu * 1000)}m", "memory": mem(memory)}}}],
        "terminationGracePeriodSeconds": o.get("grace", 30)}
    out = {"apiVersion": "apps/v1", "kind": kind, "metadata": {"name": name, "namespace": ns, "labels": labels},
           "spec": {"selector": {"matchLabels": labels}, "template": {"metadata": {"labels": labels}, "spec": spec}}}
    if kind == "DaemonSet":
        spec["tolerations"] = [{"operator": "Exists"}]
        return [out]
    out["spec"]["replicas"] = len(nodes)
    if o.get("apart"):
        spec["affinity"] = {"podAntiAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": [
            {"labelSelector": {"matchLabels": labels}, "topologyKey": "kubernetes.io/hostname"}]}}
    if o.get("compute"):
        spec["nodeSelector"] = {"node-role.kubernetes.io/compute": ""}
        spec["tolerations"] = [{"key": "dedicated", "operator": "Equal", "value": "compute", "effect": "NoSchedule"}]
    if o.get("cp"):
        spec["nodeSelector"] = {"node-role.kubernetes.io/control-plane": ""}
        spec["tolerations"] = [{"key": CP_TAINT["key"], "operator": "Exists", "effect": "NoSchedule"}]
    extra = []
    if kind == "StatefulSet":
        out["spec"] |= {"serviceName": name, "podManagementPolicy": "Parallel"}
        size = o.get("local") or o.get("network")
        klass = "local-ssd" if o.get("local") else "san"
        spec["containers"][0]["volumeMounts"] = [{"name": "data", "mountPath": "/data"}]
        out["spec"]["volumeClaimTemplates"] = [{"metadata": {"name": "data"}, "spec": {
            "accessModes": ["ReadWriteOnce"], "storageClassName": klass,
            "resources": {"requests": {"storage": f"{size}{GI}"}}}}]
        for i, n in enumerate(nodes):
            pv = {"apiVersion": "v1", "kind": "PersistentVolume", "metadata": {"name": f"{name}-{i}"}, "spec": {
                "capacity": {"storage": f"{size}{GI}"}, "accessModes": ["ReadWriteOnce"], "storageClassName": klass,
                "claimRef": {"namespace": ns, "name": f"data-{name}-{i}"}}}
            if o.get("local"):
                pv["spec"]["local"] = {"path": f"/mnt/{name}"}
                pv["spec"]["nodeAffinity"] = {"required": {"nodeSelectorTerms": [{"matchExpressions": [
                    {"key": "kubernetes.io/hostname", "operator": "In", "values": [n]}]}]}}
            else:
                pv["spec"]["nfs"] = {"server": "10.0.0.9", "path": f"/export/{name}"}
            extra.append(pv)
    if "min" in o or "maxu" in o:
        rule = {"minAvailable": o["min"]} if "min" in o else {"maxUnavailable": o["maxu"]}
        extra.append({"apiVersion": "policy/v1", "kind": "PodDisruptionBudget",
                      "metadata": {"name": name, "namespace": ns},
                      "spec": {"selector": {"matchLabels": labels}, **rule}})
    return [*extra, out]


def etcd(node_name):
    return {"apiVersion": "v1", "kind": "Pod",
            "metadata": {"name": f"etcd-{node_name}", "namespace": "kube-system",
                         "labels": {"component": "etcd", "tier": "control-plane"},
                         "annotations": {"kubernetes.io/config.mirror": "static", "kubernetes.io/config.source": "file"}},
            "spec": {"nodeName": node_name, "hostNetwork": True, "tolerations": [{"operator": "Exists"}],
                     "containers": [{"name": "etcd", "image": "registry.site.example/etcd:3.7.5",
                                     "resources": {"requests": {"cpu": "100m", "memory": "512Mi"}}}]}}


def manifests():
    out = [{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": ns}} for ns in ("scada", "oms", "adms", "monitoring")]
    out += [node(*n) for n in NODES]
    out += [etcd(n[0]) for n in NODES if n[1] == "control-plane"]
    for w in WORKLOADS:
        out += workload(*w)
    return out
