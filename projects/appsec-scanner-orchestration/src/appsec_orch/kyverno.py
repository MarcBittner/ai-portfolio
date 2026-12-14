from __future__ import annotations

POLICIES = {
    "priv-esc": ("disallow-privilege-escalation", """apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: disallow-privilege-escalation
spec:
  validationFailureAction: Enforce
  rules:
    - name: no-privilege-escalation
      match:
        any:
          - resources: {kinds: [Pod]}
      validate:
        message: "allowPrivilegeEscalation must be false."
        pattern:
          spec:
            containers:
              - securityContext: {allowPrivilegeEscalation: false}
"""),
    "latest-tag": ("require-pinned-image-tag", """apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: require-pinned-image-tag
spec:
  validationFailureAction: Enforce
  rules:
    - name: no-latest
      match:
        any:
          - resources: {kinds: [Pod]}
      validate:
        message: "Images must not use the latest tag."
        pattern:
          spec:
            containers:
              - image: "!*:latest"
"""),
    "no-netpol": ("default-deny-networkpolicy", """apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: default-deny-networkpolicy
spec:
  rules:
    - name: generate-default-deny
      match:
        any:
          - resources: {kinds: [Namespace]}
      generate:
        apiVersion: networking.k8s.io/v1
        kind: NetworkPolicy
        name: default-deny
        namespace: "{{request.object.metadata.name}}"
        synchronize: true
        data:
          spec:
            podSelector: {}
            policyTypes: [Ingress, Egress]
"""),
}


def for_findings(findings: list[dict]) -> list[dict]:
    out = []
    for f in findings:
        if f["status"] == "open" and f["category"] in POLICIES:
            name, yaml = POLICIES[f["category"]]
            out.append({"finding": f["id"], "name": name, "yaml": yaml})
    return out
