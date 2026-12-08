"""Three synthetic customer engagements: call notes, the values file they pasted, release logs and the recorded cluster state."""

from __future__ import annotations

import copy

import yaml

from . import chart

HARBORLINE_VALUES = """replicas: 2
image:
  repository: registry.harborline.example/platform/access-proxy
  tag: "3.2.1"
  pullSecret: regcred
service:
  port: 443
  targetPort: 3080
probes:
  readinessPort: 3080
resources:
  requests: {cpu: 250m, memory: 384Mi}
  limits: {cpu: "1", memory: 768Mi}
persistence:
  enabled: true
  size: 20Gi
  storageClass: gp3
ingress:
  enabled: true
  className: nginx
  host: access.harborline.example
  tlsSecret: access-tls
networkPolicy:
  enabled: true
  egress:
    - {cidr: 10.40.2.0/24, port: 3025}
rbac:
  create: true
auth:
  address: auth.internal:3025
"""

FENWICK_VALUES = """replicas: 2
image:
  repository: registry.fenwick.example/platform/access-proxy
  tag: "3.2.1"
  pullSecret: ""
service:
  port: 443
  targetPort: 3080
probes:
  readinessPort: 3025
resources:
  requests: {cpu: 250m, memory: 384Mi}
  limits: {cpu: "1", memory: 768Mi}
persistence:
  enabled: true
  size: 20Gi
  storageClass: fast-ssd
ingress:
  enabled: true
  className: nginx
  host: access.fenwick.example
  tlsSecret: access-tls
networkPolicy:
  enabled: true
  egress:
    - {cidr: 10.60.1.0/24, port: 3025}
rbac:
  create: true
auth:
  address: auth.internal:3025
"""

ORRIN_VALUES = """replicas: 3
image:
  repository: registry.orrin.example/platform/access-proxy
  tag: "3.2.1"
  pullSecret: regcred
service:
  port: 443
  targetPort: 3080
probes:
  readinessPort: 3080
resources:
  requests: {cpu: 250m, memory: 192Mi}
  limits: {cpu: "1", memory: 256Mi}
persistence:
  enabled: true
  size: 10Gi
  storageClass: standard
ingress:
  enabled: true
  className: nginx
  host: access.orrin.example
  tlsSecret: orrin-access-tls
networkPolicy:
  enabled: true
  egress:
    - {cidr: 172.20.8.0/24, port: 3025}
rbac:
  create: true
autoscaling:
  enabled: true
  maxReplicas: 8
auth:
  address: auth.internal:3025
"""

CUSTOMERS = {
    "harborline": {
        "id": "harborline", "name": "Harborline Logistics", "situation": "New install into a healthy cluster. Checking the chart before go-live.",
        "release": {"name": "proxy", "namespace": "access", "revision": 1, "status": "deployed"},
        "notes": """Call 2026-11-03, platform lead and one SRE.
They want two replicas for availability and sign-in through their identity provider.
Images come from their private registry; the pull secret is already in the namespace.
Audit events must be kept for a year, they asked how that is configured.
Go-live is the week of the 17th and there is a change freeze on Fridays.""",
        "values": HARBORLINE_VALUES,
        "logs": [
            "2026-11-03T16:02:11Z helm: Release \"proxy\" has been installed. STATUS: deployed REVISION: 1",
            "2026-11-03T16:02:40Z Normal  Scheduled  pod/proxy-7c9d-x2k4p  Successfully assigned access/proxy-7c9d-x2k4p to node-b",
            "2026-11-03T16:02:48Z Normal  Pulled     pod/proxy-7c9d-x2k4p  Successfully pulled image \"registry.harborline.example/platform/access-proxy:3.2.1\" in 6.1s",
            "2026-11-03T16:03:05Z Normal  Started    pod/proxy-7c9d-x2k4p  Started container proxy",
            "2026-11-03T16:03:20Z Normal  Ready      pod/proxy-7c9d-x2k4p  Readiness probe passed on :3080",
            "2026-11-03T16:03:31Z auth: connected to auth.internal:3025",
        ],
        "cluster": {"kube_minor": 28, "nodes": [{"name": "node-a", "cpu_m": 3200, "mem_mi": 11000}, {"name": "node-b", "cpu_m": 3500, "mem_mi": 12000}],
                    "storage_classes": ["gp3", "standard"], "default_storage_class": "standard", "ingress_classes": ["nginx"],
                    "private_registries": ["registry.harborline.example"], "registry_secrets": {"registry.harborline.example": "regcred"},
                    "secrets": {"regcred": {"type": "registry"}, "access-tls": {"type": "tls", "hosts": ["access.harborline.example"]}},
                    "default_deny_egress": True, "services": {"auth.internal": {"ip": "10.40.2.15", "port": 3025}},
                    "preexisting_role": False, "observed_peak_mem_mi": 410},
        "suggestion": "",
    },
    "fenwick": {
        "id": "fenwick", "name": "Fenwick Health", "situation": "Upgrade timed out. Pods never start and the volume claim is Pending.",
        "release": {"name": "proxy", "namespace": "access", "revision": 4, "status": "failed"},
        "notes": """Call 2026-11-18, one platform engineer, no one else on the project.
Their upgrade to 3.2.1 failed and they rolled the staging copy back by hand.
They run a private registry and rotated its credentials last week.
The cluster is on-prem and the storage team renamed the fast storage class.
Compliance review is next Thursday, so they need it working before the deadline.
Nobody is on call overnight.""",
        "values": FENWICK_VALUES,
        "logs": [
            "2026-11-18T09:12:03Z helm: UPGRADE FAILED: timed out waiting for the condition (Deployment/proxy, revision 4)",
            "2026-11-18T09:12:05Z Warning ProvisioningFailed persistentvolumeclaim/data-proxy  storageclass.storage.k8s.io \"fast-ssd\" not found",
            "2026-11-18T09:12:09Z Normal  Pulling    pod/proxy-6f8d-m4q7z  Pulling image \"registry.fenwick.example/platform/access-proxy:3.2.1\"",
            "2026-11-18T09:12:11Z Warning Failed     pod/proxy-6f8d-m4q7z  Failed to pull image: rpc error: code = Unknown desc = unauthorized: authentication required",
            "2026-11-18T09:12:11Z Warning Failed     pod/proxy-6f8d-m4q7z  Error: ErrImagePull",
            "2026-11-18T09:12:40Z Normal  BackOff    pod/proxy-6f8d-m4q7z  Back-off pulling image: ImagePullBackOff",
        ],
        "cluster": {"kube_minor": 27, "nodes": [{"name": "dc-1", "cpu_m": 2800, "mem_mi": 9000}, {"name": "dc-2", "cpu_m": 3000, "mem_mi": 9500}],
                    "storage_classes": ["gp3", "standard"], "default_storage_class": "gp3", "ingress_classes": ["nginx"],
                    "private_registries": ["registry.fenwick.example"], "registry_secrets": {"registry.fenwick.example": "regcred-2026-11"},
                    "secrets": {"regcred-2026-11": {"type": "registry"}, "access-tls": {"type": "tls", "hosts": ["access.fenwick.example"]}},
                    "default_deny_egress": True, "services": {"auth.internal": {"ip": "10.60.1.20", "port": 3025}},
                    "preexisting_role": False, "observed_peak_mem_mi": 350},
        "suggestion": "image:\n  pullPolicy: Always\n",
    },
    "orrin": {
        "id": "orrin", "name": "Orrin Systems", "situation": "Old cluster. Install fails on an API version and a certificate is missing.",
        "release": {"name": "proxy", "namespace": "access", "revision": 2, "status": "failed"},
        "notes": """Call 2026-11-24, infrastructure manager and a contractor.
Their cluster is on Kubernetes 1.22 and the upgrade is not scheduled until next quarter.
They want autoscaling because load triples at month end.
The previous revision restarted every few hours before the move to 3.2.
Air-gapped network: no internet from the nodes, certificates come from their own CA team.
Go-live is the 1st, one week away.""",
        "values": ORRIN_VALUES,
        "logs": [
            "2026-11-24T14:20:02Z helm: Error: INSTALLATION FAILED: unable to build kubernetes objects from release manifest: resource mapping not found for name: \"proxy\" namespace: \"access\" from \"\": no matches for kind \"HorizontalPodAutoscaler\" in version \"autoscaling/v2\"",
            "2026-11-24T14:20:02Z helm: ensure CRDs are installed first",
            "2026-11-23T22:41:09Z (revision 1, chart 3.1.4) Warning BackOff pod/proxy-5b6c-r8tgn  Back-off restarting failed container proxy",
            "2026-11-23T22:41:09Z (revision 1, chart 3.1.4) Last State: Terminated  Reason: OOMKilled  Exit Code: 137",
            "2026-11-24T14:25:30Z nginx-ingress: Error getting SSL certificate \"access/orrin-access-tls\": local SSL certificate access/orrin-access-tls was not found",
        ],
        "cluster": {"kube_minor": 22, "nodes": [{"name": "r-1", "cpu_m": 1800, "mem_mi": 5000}, {"name": "r-2", "cpu_m": 2000, "mem_mi": 5200}],
                    "storage_classes": ["standard"], "default_storage_class": "standard", "ingress_classes": ["nginx"],
                    "private_registries": ["registry.orrin.example"], "registry_secrets": {"registry.orrin.example": "regcred"},
                    "secrets": {"regcred": {"type": "registry"}}, "default_deny_egress": True,
                    "services": {"auth.internal": {"ip": "172.20.8.14", "port": 3025}}, "preexisting_role": False, "observed_peak_mem_mi": 390},
        "suggestion": "autoscaling:\n  enabled: true\n  maxReplicas: 4\n",
    },
}

# Canonical log line per cause, used when a scenario injects a fault.
FAULT_LOGS = {
    "image_pull_unauthorized": "Warning Failed pod/proxy-x  Failed to pull image: unauthorized: authentication required (ImagePullBackOff)",
    "storage_class_missing": "Warning ProvisioningFailed persistentvolumeclaim/data-proxy  storageclass.storage.k8s.io \"fast-ssd\" not found",
    "probe_port_mismatch": "Warning Unhealthy pod/proxy-x  Readiness probe failed: dial tcp 10.1.2.3:3025: connect: connection refused",
    "memory_limit_too_low": "Last State: Terminated  Reason: OOMKilled  Exit Code: 137",
    "ingress_tls_missing": "nginx-ingress: Error getting SSL certificate \"access/access-tls\": local SSL certificate access/access-tls was not found",
    "ingress_class_missing": "Ingress access/proxy: ingress class \"traefik\" does not exist",
    "unschedulable_requests": "Warning FailedScheduling pod/proxy-x  0/2 nodes are available: 2 Insufficient cpu.",
    "egress_blocked": "auth: dial tcp 10.40.2.15:3025: i/o timeout",
    "rbac_missing": "proxy: secrets is forbidden: User \"system:serviceaccount:access:default\" cannot get resource \"secrets\" in API group \"\" in the namespace \"access\"",
    "cluster_incompatible": "helm: Error: no matches for kind \"HorizontalPodAutoscaler\" in version \"autoscaling/v2\"",
    "values_key_typo": "auth: session recordings are stored on the ephemeral disk, persistent storage not configured",
}


def customers() -> dict[str, dict]:
    return CUSTOMERS


def get(cid: str) -> dict:
    c = copy.deepcopy(CUSTOMERS[cid])
    c["values"] = yaml.safe_load(c["values"])
    return c


def inject(c: dict, cause: str, log: bool = True) -> dict:
    """Return a copy of the customer with one fault added to the values or cluster state, plus its log line."""
    c = copy.deepcopy(c)
    v, cl = c["values"], c["cluster"]
    if cause == "image_pull_unauthorized":
        v["image"]["pullSecret"] = ""
    elif cause == "storage_class_missing":
        v["persistence"]["storageClass"] = "fast-ssd"
    elif cause == "probe_port_mismatch":
        v["probes"]["readinessPort"] = 3025
    elif cause == "memory_limit_too_low":
        v["resources"]["limits"]["memory"] = "256Mi"
        v["resources"]["requests"]["memory"] = "192Mi"
    elif cause == "ingress_tls_missing":
        v["ingress"]["tlsSecret"] = "missing-tls"
        cl["secrets"] = {n: s for n, s in cl["secrets"].items() if s["type"] != "tls"}
    elif cause == "ingress_class_missing":
        v["ingress"]["className"] = "traefik"
    elif cause == "unschedulable_requests":
        v["resources"]["requests"]["cpu"] = "6"
        v["resources"]["limits"]["cpu"] = "8"
    elif cause == "egress_blocked":
        v["networkPolicy"] = {"enabled": False, "egress": []}
    elif cause == "rbac_missing":
        v["rbac"]["create"] = False
    elif cause == "cluster_incompatible":
        v["autoscaling"] = {"enabled": True, "maxReplicas": 6}
        cl["kube_minor"] = 22
    elif cause == "values_key_typo":
        v["persistance"] = v.pop("persistence")
    else:
        raise ValueError(cause)
    if log:
        c["logs"] = [*c["logs"], FAULT_LOGS[cause]]
    return c


def with_log(c: dict, cause: str) -> dict:
    c = copy.deepcopy(c)
    c["logs"] = [*c["logs"], FAULT_LOGS[cause]]
    return c


def values_text(c: dict) -> str:
    return chart.dump(c["values"])


def suggestion_text(c: dict) -> str:
    extra = yaml.safe_load(c["suggestion"]) if c["suggestion"] else {}
    return chart.dump(chart.merged_over(c["values"], extra))
