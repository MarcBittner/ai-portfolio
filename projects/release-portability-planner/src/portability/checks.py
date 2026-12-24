"""What in a release would not work at one site. Pure functions over the manifests."""
import re
from dataclasses import dataclass

from .load import POD_AT, Site, pod_spec

# (apiVersion, kind): first and last Kubernetes minor version that serves it.
SERVED = {
    ("policy/v1beta1", "PodDisruptionBudget"): (5, 24), ("policy/v1", "PodDisruptionBudget"): (21, None),
    ("batch/v1beta1", "CronJob"): (8, 24), ("batch/v1", "CronJob"): (21, None),
    ("autoscaling/v2beta2", "HorizontalPodAutoscaler"): (12, 25), ("autoscaling/v2", "HorizontalPodAutoscaler"): (23, None),
    ("networking.k8s.io/v1beta1", "Ingress"): (14, 21), ("networking.k8s.io/v1", "Ingress"): (19, None),
    **{(f"flowcontrol.apiserver.k8s.io/{v}", k): span for k in ("FlowSchema", "PriorityLevelConfiguration")
       for v, span in (("v1beta2", (23, 28)), ("v1beta3", (26, 31)), ("v1", (29, None)))},
}
IDENTITY = {"eks": "eks.amazonaws.com/role-arn", "azure": "azure.workload.identity/client-id",
            "gke": "iam.gke.io/gcp-service-account"}
AZURE_LABEL = "azure.workload.identity/use"
NATIVE_SIDECAR = 29


@dataclass(frozen=True)
class Finding:
    kind: str
    resource: str
    subject: str
    path: str
    says: str

    @property
    def key(self) -> str:
        return f"{self.kind}|{self.resource}|{self.subject}"


def ref(doc: dict) -> str:
    return f"{doc['kind']}/{doc['metadata']['name']}"


def pointer(*parts) -> str:
    return "".join("/" + str(p).replace("~", "~0").replace("/", "~1") for p in parts)


def containers(doc: dict):
    """Each container with its JSON pointer."""
    pod = pod_spec(doc)
    for key in ("initContainers", "containers"):
        for i, c in enumerate((pod or {}).get(key, [])):
            yield c, pointer(*POD_AT[doc["kind"]], key, i)


def registry(image: str) -> str:
    first, _, rest = image.partition("/")
    return first if rest and ("." in first or ":" in first or first == "localhost") else "docker.io"


def host(value) -> str | None:
    m = re.match(r"[a-z][a-z0-9+.-]*://(?:[^/@]*@)?(\[[^\]]*\]|[^/:?#]+)", value if isinstance(value, str) else "", re.I)
    return m[1].lower() if m else None


def reachable(name: str, site: Site) -> bool:
    local = {host(site.object_store), *(v.lower().split(":")[0] for v in site.replace_hosts.values())}
    inside = "." not in name or name.endswith((".svc", ".svc.cluster.local"))
    return inside or "*" in site.egress or name in site.egress or name in local


def claims(doc: dict) -> list[tuple[dict, str]]:
    if doc["kind"] == "PersistentVolumeClaim":
        return [(doc, "/spec/storageClassName")]
    if doc["kind"] == "StatefulSet":
        return [(c, f"/spec/volumeClaimTemplates/{i}/spec/storageClassName")
                for i, c in enumerate(doc["spec"].get("volumeClaimTemplates", []))]
    return []


def claim_users(docs: list[dict], claim: str) -> list[dict]:
    return [d for d in docs if any(v.get("persistentVolumeClaim", {}).get("claimName") == claim
                                   for v in (pod_spec(d) or {}).get("volumes", []))]


def security_gaps(doc: dict, level: str) -> set[str]:
    """Pod Security Standards, for the fields that installs trip over most."""
    pod = pod_spec(doc)
    if pod is None or level == "privileged":
        return set()
    gaps = {f"pod sets {k}" for k in ("hostNetwork", "hostPID", "hostIPC") if pod.get(k)}
    gaps |= {f"volume {v['name']} is a hostPath" for v in pod.get("volumes", []) if "hostPath" in v}
    outer = pod.get("securityContext", {})
    for c, _ in containers(doc):
        own = c.get("securityContext", {})
        caps, at = own.get("capabilities", {}), c["name"]
        if own.get("privileged"):
            gaps.add(f"{at} is privileged")
        if level != "restricted":
            continue
        if own.get("allowPrivilegeEscalation") is not False:
            gaps.add(f"{at} lacks allowPrivilegeEscalation: false")
        if own.get("runAsNonRoot", outer.get("runAsNonRoot")) is not True:
            gaps.add(f"{at} lacks runAsNonRoot: true")
        if own.get("runAsUser", outer.get("runAsUser")) == 0:
            gaps.add(f"{at} runs as user 0")
        if "ALL" not in caps.get("drop", []):
            gaps.add(f"{at} does not drop ALL capabilities")
        if set(map(str, caps.get("add", []))) - {"NET_BIND_SERVICE"}:
            gaps.add(f"{at} adds capabilities")
        profile = own.get("seccompProfile") or outer.get("seccompProfile") or {}
        if not isinstance(profile, dict) or profile.get("type") not in ("RuntimeDefault", "Localhost"):
            gaps.add(f"{at} lacks a seccomp profile")
    return gaps


def _api(doc, site):
    span = SERVED.get((doc["apiVersion"], doc["kind"]))
    if span:
        first, last = span
        now = f"This cluster is {site.kubernetes}."
        name = f"{doc['apiVersion']} {doc['kind']}"
        if site.minor < first:
            yield Finding("api", ref(doc), doc["kind"], "/apiVersion", f"{name} is served from Kubernetes 1.{first}. {now}")
        elif last and site.minor > last:
            yield Finding("api", ref(doc), doc["kind"], "/apiVersion",
                          f"{name} is not served after Kubernetes 1.{last}. {now}")


def custom_kind(doc) -> bool:
    group = doc["apiVersion"].rpartition("/")[0]
    outside = "." in group and not group.endswith(".k8s.io")
    return outside or group in ("gateway.networking.k8s.io", "snapshot.storage.k8s.io")


def _workload(doc, site, docs):
    pod = pod_spec(doc)
    at = POD_AT[doc["kind"]]
    for c, path in containers(doc):
        source = registry(c["image"])
        if source not in site.registries:
            yield Finding("image", ref(doc), c["name"], f"{path}/image", f"{c['image']} comes from {source}. This site "
                          f"pulls only from {', '.join(site.registries) or 'nowhere'}.")
        for i, e in enumerate(c.get("env", [])):
            target = host(e.get("value"))
            if target and not reachable(target, site):
                yield Finding("egress", ref(doc), e["name"], f"{path}/env/{i}",
                              f"{e['name']} calls {target}. This site does not let that traffic out.")
            if e["name"].endswith("_REGION") and isinstance(e.get("value"), str) and e["value"] not in site.regions:
                yield Finding("region", ref(doc), e["name"], f"{path}/env/{i}/value",
                              f"{e['name']} is {e['value']}. Data of this site must stay in "
                              f"{', '.join(site.regions) or 'no listed region'}.")
        if path.split("/")[-2] == "initContainers" and c.get("restartPolicy") == "Always" and site.minor < NATIVE_SIDECAR:
            yield Finding("sidecar", ref(doc), c["name"], f"{path}/restartPolicy",
                          f"{c['name']} is a native sidecar, on by default from Kubernetes 1.{NATIVE_SIDECAR}. "
                          f"This cluster is {site.kubernetes}, so the pod would wait for it to end.")
    for label, want in pod.get("nodeSelector", {}).items():
        if (label, want) != ("kubernetes.io/os", "linux") and want not in site.node_labels.get(label, []):
            yield Finding("node", ref(doc), label, pointer(*at, "nodeSelector", label),
                          f"Asks for a node with {label}={want}. No node here has it, so the pod stays Pending.")
    gaps = security_gaps(doc, site.pod_security)
    if gaps:
        yield Finding("security", ref(doc), "pod", pointer(*at),
                      f"The namespace enforces the {site.pod_security} standard: {'; '.join(sorted(gaps))}.")
    for i, v in enumerate(pod.get("volumes", [])):
        name = v.get("persistentVolumeClaim", {}).get("claimName")
        claim = next((d for d in docs if ref(d) == f"PersistentVolumeClaim/{name}"), None)
        if claim and not _classes_for(claim, site):
            modes = ", ".join(map(str, claim["spec"].get("accessModes", [])))
            yield Finding("shared", ref(doc), name, pointer(*at, "volumes", i),
                          f"{ref(doc)} mounts {name} as {modes}. No storage class here offers that.")


def _classes_for(claim, site):
    want = set(claim["spec"].get("accessModes", []))
    return [name for name, modes in site.storage.items() if want <= set(modes)]


def _storage(doc, site, docs):
    for claim, path in claims(doc):
        name, fits = claim["metadata"]["name"], _classes_for(claim, site)
        is_pvc = doc["kind"] == "PersistentVolumeClaim"
        # A claim that no class can serve is reported where it is mounted, because only the workload can change that.
        if is_pvc and (not claim_users(docs, name) or not fits):
            continue
        wanted = claim["spec"].get("storageClassName")
        if wanted not in fits:
            yield Finding("storage", ref(doc), name, path,
                          f"{name} asks for storage class {wanted}. This site has {', '.join(site.storage) or 'none'}.")


def identity_kind(doc) -> str | None:
    notes = doc["metadata"].get("annotations", {})
    return next((k for k, a in IDENTITY.items() if a in notes), None)


def sa_users(docs, name):
    return [d for d in docs if (pod_spec(d) or {}).get("serviceAccountName") == name]


def _identity(doc, site, docs):
    kind = identity_kind(doc)
    if kind and kind != site.identity.kind:
        yield Finding("identity", ref(doc), kind, pointer("metadata", "annotations", IDENTITY[kind]),
                      f"The account is tied to {IDENTITY[kind]}. This site uses "
                      f"{IDENTITY.get(site.identity.kind, 'no cloud identity')}.")
    elif kind == "azure":
        for d in sa_users(docs, doc["metadata"]["name"]):
            if pod_labels(d).get(AZURE_LABEL) != "true":
                yield Finding("identity", ref(d), "label", pointer(*POD_AT[d["kind"]][:-1], "metadata"),
                              f"Azure gives a pod its identity only with the label {AZURE_LABEL}.")


def pod_labels(doc) -> dict:
    for key in POD_AT[doc["kind"]][:-1]:
        doc = doc[key]
    return (doc.get("metadata") or {}).get("labels") or {}


def check(docs: list[dict], site: Site) -> list[Finding]:
    out: list[Finding] = []
    for doc in docs:
        kind, spec = doc["kind"], doc.get("spec", {})
        out += _api(doc, site)
        if custom_kind(doc) and kind not in site.crds:
            out.append(Finding("crd", ref(doc), kind, "", f"The cluster does not know the kind {kind}. Its definition is not "
                                                          "installed here, so the whole release is refused."))
        if kind in POD_AT:
            out += _workload(doc, site, docs)
        out += _storage(doc, site, docs)
        if kind == "ServiceAccount":
            out += _identity(doc, site, docs)
        if kind == "Service" and spec.get("type") == "LoadBalancer" and not site.load_balancer:
            out.append(Finding("lb", ref(doc), "type", "/spec/type",
                               "Asks for a cloud load balancer. This site has none, so the address stays pending."))
        if kind == "Ingress" and spec.get("ingressClassName") not in site.ingress:
            out.append(Finding("ingress", ref(doc), "class", "/spec/ingressClassName",
                               f"Asks for ingress class {spec.get('ingressClassName')}. This site has "
                               f"{', '.join(site.ingress) or 'none'}."))
    return out
