"""Small clusters for cases worked out by hand."""


def node(name, memory="10Gi", labels=None, taints=None, ready=True, cordoned=False):
    return {"kind": "Node", "metadata": {"name": name, "labels": {"kubernetes.io/hostname": name, **(labels or {})}},
            "spec": {"taints": taints or [], "unschedulable": cordoned},
            "status": {"allocatable": {"cpu": "8", "memory": memory, "pods": "110"},
                       "conditions": [{"type": "Ready", "status": "True" if ready else "False"}]}}


def pod(app, i, on, kind="ReplicaSet", start=60, grace=30, memory="1Gi", ready=True, claim=None, ns="ops", **spec):
    owner = f"{app}-7c9d8f6b5" if kind == "ReplicaSet" else app
    name = f"{app}-{i}" if kind == "StatefulSet" else f"{owner}-abcd{i}"
    labels = {"app": app}
    if kind == "ReplicaSet":
        labels["pod-template-hash"] = "7c9d8f6b5"
    meta = {"name": name, "namespace": ns, "labels": labels}
    if kind:
        meta["ownerReferences"] = [{"kind": kind, "name": owner, "controller": True, "apiVersion": "apps/v1"}]
    if claim:
        spec["volumes"] = [{"name": "data", "persistentVolumeClaim": {"claimName": claim}}]
    return {"kind": "Pod", "metadata": meta,
            "spec": {"nodeName": on, "terminationGracePeriodSeconds": grace,
                     "containers": [{"name": "c", "resources": {"requests": {"cpu": "100m", "memory": memory}}}], **spec},
            "status": {"phase": "Running", "conditions": [
                {"type": "PodScheduled", "status": "True", "lastTransitionTime": "2026-01-01T00:00:00Z"},
                {"type": "Ready", "status": "True" if ready else "False",
                 "lastTransitionTime": f"2026-01-01T00:{start // 60:02d}:{start % 60:02d}Z"}],
                "containerStatuses": [{"name": "c", "restartCount": 0 if ready else 9}]}}


def app(name, on, **kw):
    return [pod(name, i, n, **kw) for i, n in enumerate(on)]


def budget(name, ns="ops", **rule):
    return {"kind": "PodDisruptionBudget", "metadata": {"name": name, "namespace": ns},
            "spec": {"selector": {"matchLabels": {"app": name}}, **rule}}


def local_volume(claim, on, ns="ops"):
    return [
        {"kind": "PersistentVolumeClaim", "metadata": {"name": claim, "namespace": ns}, "spec": {"volumeName": f"pv-{claim}"}},
        {"kind": "PersistentVolume", "metadata": {"name": f"pv-{claim}"}, "spec": {"nodeAffinity": {"required": {
            "nodeSelectorTerms": [{"matchExpressions": [
                {"key": "kubernetes.io/hostname", "operator": "In", "values": [on]}]}]}}}}]


def etcd(on, ready=True):
    p = pod("etcd", 0, on, kind=None, ns="kube-system", ready=ready)
    p["metadata"] |= {"name": f"etcd-{on}", "labels": {"component": "etcd"}, "annotations": {"kubernetes.io/config.mirror": "x"}}
    return p
