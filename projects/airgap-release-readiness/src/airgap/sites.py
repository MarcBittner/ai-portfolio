"""Invented customer sites. Names are fictional."""

SITES: dict[str, dict] = {
    "agency-openshift": {"title": "Agency enclave, OpenShift, air-gapped", "release": "2.5",
                         "site": {"distro": "openshift", "k8s_minor": 29, "idp": "adfs-saml", "current_release": "2.3"}},
    "same-site-fixed": {"title": "Same enclave, patched release", "release": "2.5.1",
                        "site": {"distro": "openshift", "k8s_minor": 29, "idp": "adfs-saml", "current_release": "2.4"}},
    "edge-k3s": {"title": "Field edge box, k3s, old cluster", "release": "2.5.1",
                 "site": {"distro": "k3s", "k8s_minor": 26, "idp": "keycloak", "current_release": "2.4"}},
    "tampered": {"title": "Bundle altered in transfer", "release": "2.5.1", "tamper": True,
                 "site": {"distro": "rke2", "k8s_minor": 29, "idp": "keycloak", "current_release": "2.5"}},
}
