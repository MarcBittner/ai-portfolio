"""The ship criteria. Every verdict comes from here; no model is involved."""

from __future__ import annotations

from dataclasses import asdict, dataclass

from . import bundle as bd

DISTROS = ("eks", "openshift", "rke2", "k3s")
IDPS = ("keycloak", "okta", "entra-id", "adfs-saml")
SHIPPED_INGRESS = {"eks": "alb", "openshift": "openshift-default", "rke2": "nginx", "k3s": "traefik"}


@dataclass
class Finding:
    code: str
    title: str
    evidence: str
    fix: str
    owner: str  # "release engineering" blocks the release; "site" blocks only this site


def _release_findings(signed: dict) -> list[Finding]:
    m = signed["manifest"]
    out = []
    if not bd.verify(m, signed["signature"]):
        out.append(Finding("SIGNATURE", "Bundle signature does not verify", "The manifest was changed after it was signed.", "Discard the bundle and transfer the signed original again.", "release engineering"))
    missing = sorted(set(m["chart_images"]) - set(m["bundled_images"]))
    if missing:
        out.append(Finding("IMAGE_MISSING", "The chart needs an image the bundle does not carry",
                           f"{len(missing)} of {len(m['chart_images'])} images missing: {', '.join(missing)}. With no egress the pod stays in ImagePullBackOff.", "Add the image to the offline bundle and re-sign.", "release engineering"))
    nosbom = sorted(set(m["chart_images"]) - set(m["sbom"]))
    if nosbom:
        out.append(Finding("SBOM", "An image has no software bill of materials", f"No SBOM for: {', '.join(nosbom)}.", "Generate the SBOM in the release pipeline and include it in the bundle.", "release engineering"))
    if m["external_urls"]:
        out.append(Finding("EGRESS", "The chart reaches for the internet", f"{len(m['external_urls'])} external URL in the chart: {', '.join(m['external_urls'])}.", "Vendor the dependency into the bundle.", "release engineering"))
    return out


def run(signed: dict, site: dict) -> list[Finding]:
    m = signed["manifest"]
    out = _release_findings(signed)
    lo, hi = m["k8s"]
    if not lo <= site["k8s_minor"] <= hi:
        out.append(Finding("K8S_VERSION", "Cluster version is outside the supported window", f"Site runs 1.{site['k8s_minor']}; release {m['release']} supports 1.{lo} to 1.{hi}.", "Upgrade the cluster first, or ship a release that supports it.", "site"))
    current = site.get("current_release")
    if current and current not in m["upgrade_from"]:
        hop = next((v for v in m["upgrade_from"] if current in bd.RELEASES.get(v, {}).get("upgrade_from", [])), None)
        path = f"{current} to {hop} to {m['release']}" if hop else "no tested path"
        out.append(Finding("UPGRADE_PATH", "No tested direct upgrade from the installed release",
                           f"Site runs {current}; direct upgrades are tested from {', '.join(m['upgrade_from'])}. Tested route: {path}.", f"Carry the intermediate bundle and upgrade in order: {path}." if hop else "Do not ship until an upgrade path is tested.", "site"))
    if site["idp"] not in m["idps"]:
        out.append(Finding("IDP", "Identity provider is not tested with this release", f"Site uses {site['idp']}; tested: {', '.join(m['idps'])}.", "Add the provider to the test fleet before shipping to this site.", "release engineering"))
    if site["distro"] == "openshift" and m["run_as_user"] is not None:
        out.append(Finding("SCC", "OpenShift will refuse the pods", f"The chart pins runAsUser {m['run_as_user']}; the restricted-v2 SCC assigns its own UID range.", "Remove the fixed runAsUser from the chart.", "release engineering"))
    if m["ingress_class"] != "from-values" and m["ingress_class"] != SHIPPED_INGRESS[site["distro"]]:
        out.append(Finding("INGRESS", "Hard-coded ingress class does not exist here", f"The chart sets ingressClassName {m['ingress_class']}; {site['distro']} ships {SHIPPED_INGRESS[site['distro']]}.", "Take the ingress class from values.", "release engineering"))
    return out


def review(signed: dict, site: dict) -> dict:
    found = run(signed, site)
    failed = {f.code for f in found}
    codes = ["SIGNATURE", "IMAGE_MISSING", "SBOM", "EGRESS", "K8S_VERSION", "UPGRADE_PATH", "IDP", "SCC", "INGRESS"]
    return {"release": signed["manifest"]["release"], "ship": not found, "checks": [{"code": c, "passed": c not in failed} for c in codes],
            "findings": [asdict(f) for f in found]}


def matrix(release: str) -> dict:
    """The published compatibility matrix is computed from the same checks, so nobody edits it by hand."""
    signed = bd.build(release)
    lo, hi = signed["manifest"]["k8s"]
    rows = []
    for distro in DISTROS:
        cells = []
        for idp in IDPS:
            site = {"distro": distro, "idp": idp, "k8s_minor": max(lo, min(hi, 29)), "current_release": None}
            codes = [f.code for f in run(signed, site)]
            cells.append({"idp": idp, "supported": not codes, "blockers": codes})
        rows.append({"distro": distro, "cells": cells})
    return {"release": release, "k8s": f"1.{lo} to 1.{hi}", "idps": list(IDPS), "rows": rows,
            "supported": sum(c["supported"] for r in rows for c in r["cells"]), "total": len(DISTROS) * len(IDPS)}
