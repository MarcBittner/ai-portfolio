"""Facts about Kubernetes that the rules rest on."""

import math
import re

# API group/version -> (minor that first serves it, minor that stops serving it), per kind where they differ.
SERVED = {
    ("policy/v1beta1", "PodDisruptionBudget"): (5, 25),
    ("policy/v1", "PodDisruptionBudget"): (21, None),
    ("policy/v1beta1", "PodSecurityPolicy"): (10, 25),
    ("batch/v1beta1", "CronJob"): (8, 25),
    ("batch/v1", "CronJob"): (21, None),
    ("autoscaling/v2beta1", "HorizontalPodAutoscaler"): (8, 25),
    ("autoscaling/v2beta2", "HorizontalPodAutoscaler"): (12, 26),
    ("autoscaling/v2", "HorizontalPodAutoscaler"): (23, None),
    ("extensions/v1beta1", "Ingress"): (1, 22),
    ("networking.k8s.io/v1beta1", "Ingress"): (14, 22),
    ("networking.k8s.io/v1", "Ingress"): (19, None),
    ("discovery.k8s.io/v1beta1", "EndpointSlice"): (17, 25),
    ("extensions/v1beta1", "Deployment"): (1, 16),
    ("apps/v1beta1", "Deployment"): (6, 16),
    ("apps/v1beta2", "Deployment"): (8, 16),
    ("rbac.authorization.k8s.io/v1beta1", "ClusterRole"): (6, 22),
    ("rbac.authorization.k8s.io/v1beta1", "ClusterRoleBinding"): (6, 22),
    ("rbac.authorization.k8s.io/v1beta1", "Role"): (6, 22),
    ("rbac.authorization.k8s.io/v1beta1", "RoleBinding"): (6, 22),
    ("apiextensions.k8s.io/v1beta1", "CustomResourceDefinition"): (7, 22),
    ("admissionregistration.k8s.io/v1beta1", "ValidatingWebhookConfiguration"): (9, 22),
    ("admissionregistration.k8s.io/v1beta1", "MutatingWebhookConfiguration"): (9, 22),
}
for _kind in ("FlowSchema", "PriorityLevelConfiguration"):
    SERVED[("flowcontrol.apiserver.k8s.io/v1beta1", _kind)] = (20, 26)
    SERVED[("flowcontrol.apiserver.k8s.io/v1beta2", _kind)] = (23, 29)
    SERVED[("flowcontrol.apiserver.k8s.io/v1beta3", _kind)] = (26, 32)
    SERVED[("flowcontrol.apiserver.k8s.io/v1", _kind)] = (29, None)

POOL_LABELS = ("kubernetes.azure.com/agentpool", "agentpool", "eks.amazonaws.com/nodegroup")

UNITS = {"": 1, "m": 0.001, "k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12, "Ki": 2**10, "Mi": 2**20, "Gi": 2**30, "Ti": 2**40}


def minor(version) -> int:
    found = re.match(r"v?1\.(\d+)", str(version).strip())
    if not found:
        raise ValueError(f"'{version}' is not a Kubernetes version such as 1.31")
    return int(found[1])


def quantity(value) -> float:
    found = re.fullmatch(r"(\d+(?:\.\d+)?)(m|k|M|G|T|Ki|Mi|Gi|Ti)?", str(value).strip())
    if not found:
        raise ValueError(f"'{value}' is not a resource quantity")
    return float(found[1]) * UNITS[found[2] or ""]


def share(value, total: int) -> int:
    """A budget number or percentage as pods. Kubernetes rounds percentages up for both budget fields."""
    text = str(value).strip()
    if text.endswith("%"):
        return math.ceil(round(float(text[:-1]) * total / 100, 6))
    return int(text)


def node_size(kind: str):
    """Rough allocatable cpu and memory for common Azure and AWS sizes: the size less a tenth for the node itself."""
    azure = re.fullmatch(r"Standard_([DEF])(\d+)[a-z]*_v\d+", kind or "")
    aws = re.fullmatch(r"([mcr])\d[a-z-]*\.(?:(\d*)xlarge|large)", kind or "")
    if azure:
        cpu, per = int(azure[2]), {"D": 4, "E": 8, "F": 2}[azure[1]]
    elif aws:
        cpu = 2 if aws[2] is None else 4 * int(aws[2] or 1)
        per = {"m": 4, "c": 2, "r": 8}[aws[1]]
    else:
        return None
    return cpu * 0.9, cpu * per * 0.9 * 2**30
