"""One Kustomize overlay and one Argo CD application per site that opens."""
import hashlib
import io
import json
import re
import zipfile

import yaml

from .load import load_release

REPO = "https://git.example/catalog-deploy.git"


class _Lines(yaml.SafeDumper):
    """Writes a text of several lines as lines, so that a person can review the patch."""


_Lines.add_representer(str, lambda d, text: d.represent_scalar(
    "tag:yaml.org,2002:str", text, style="|" if "\n" in text else None))


def slug(name: str) -> str:
    # The hash keeps two names apart that differ only in signs.
    plain = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40].strip("-")
    if re.fullmatch(r"[a-z0-9]+( [a-z0-9]+)*", name.lower()) and len(name) <= 40:
        return plain
    return f"{plain or 'site'}-{hashlib.sha256(name.encode()).hexdigest()[:6]}"


def _entry(patch: dict, versions: dict) -> dict:
    target = patch["target"]
    if patch.get("delete"):
        gone = {"$patch": "delete", "apiVersion": versions[target["kind"], target["name"]], "kind": target["kind"],
                "metadata": {"name": target["name"]}}
        return {"target": target, "patch": yaml.safe_dump(gone, sort_keys=False)}
    return {"target": target, "patch": yaml.safe_dump(patch["ops"], sort_keys=False)}


def _confirm(site: dict) -> list[str]:
    lines = [f"{f['resource']}: {f['confirm']}" for f in site["findings"] if f["confirm"]]
    return list(dict.fromkeys(lines))


def files(release: str, plan: dict, stamp: str) -> dict[str, str]:
    versions = {(d["kind"], d["metadata"]["name"]): d["apiVersion"] for d in load_release(release)}
    out = {"base/release.yaml": release,
           "base/kustomization.yaml": yaml.safe_dump({"resources": ["release.yaml"]})}
    opened = [s for s in plan["sites"] if s["state"] in ("today", "opens")]
    for s in opened:
        where = f"sites/{slug(s['name'])}"
        kustomization = {"apiVersion": "kustomize.config.k8s.io/v1beta1", "kind": "Kustomization",
                         "resources": ["../../base"], "patches": [_entry(p, versions) for p in s["_patches"]]}
        out[f"{where}/kustomization.yaml"] = yaml.dump(
            {k: v for k, v in kustomization.items() if v}, Dumper=_Lines, sort_keys=False)
        out[f"{where}/application.yaml"] = yaml.safe_dump({
            "apiVersion": "argoproj.io/v1alpha1", "kind": "Application",
            "metadata": {"name": f"catalog-{slug(s['name'])}", "namespace": "argocd"},
            # No automated sync: the site's own operator starts the install.
            "spec": {"project": "default",
                     "source": {"repoURL": REPO, "targetRevision": "main", "path": where},
                     "destination": {"server": "https://kubernetes.default.svc", "namespace": "catalog"},
                     "syncPolicy": {"syncOptions": ["CreateNamespace=true"]}}}, sort_keys=False)
    record = {"written_at": stamp, "release_sha256": hashlib.sha256(release.encode()).hexdigest(),
              "sites": [{"site": s["name"], "blockers_before": len(s["findings"]), "blockers_after": s["left_after"],
                         "patches": s["patches"],
                         "confirm_at_the_site": _confirm(s)} for s in opened],
              "approved_by_a_person": [{"site": a["site"], "problem": a["finding"], "patch_written_by": a["by"],
                                        "patch": a["patches"]} for s in opened for a in s["_approved"]],
              "approvals_not_counted": plan["dropped"]}
    out["change-record.json"] = json.dumps(record, indent=2)
    return out


def bundle(parts: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in parts.items():
            z.writestr(name, text)
    return buf.getvalue()
