"""Writes the files that go on the transfer drive."""

import hashlib
import io
import zipfile

import yaml

from .plan import HPA_REMOVED, kit, plan, services, target_ref


def manifests(kit_id: str, fixes: set) -> dict:
    k = kit(kit_id)
    out = {}
    for s in services(k, fixes):
        name = s["service"]
        docs = [
            {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": name},
             "spec": {"replicas": 1, "selector": {"matchLabels": {"app": name}},
                      "template": {"metadata": {"labels": {"app": name}}, "spec": {"containers": [
                          {"name": name, "image": target_ref(k, s["image"], fixes),
                           "imagePullPolicy": "IfNotPresent", "ports": [{"containerPort": s["port"]}],
                           "readinessProbe": {"tcpSocket": {"port": s["port"]}}}]}}}},
            {"apiVersion": "v1", "kind": "Service", "metadata": {"name": name},
             "spec": {"selector": {"app": name}, "ports": [{"port": s["port"]}]}},
        ]
        if name == "ingest":
            docs.append({"apiVersion": HPA_REMOVED[1] if "hpa" in fixes else HPA_REMOVED[0],
                         "kind": "HorizontalPodAutoscaler", "metadata": {"name": name},
                         "spec": {"scaleTargetRef": {"apiVersion": "apps/v1", "kind": "Deployment", "name": name},
                                  "minReplicas": 1, "maxReplicas": 3}})
        out[f"manifests/{name}.yaml"] = yaml.safe_dump_all(docs, sort_keys=False)
    return out


def archive_name(image: dict) -> str:
    return f"images/{image['name']}-{image['tag']}.tar"


def pack_script(p: dict) -> str:
    k = kit(p["kit"])
    sources = {s["image"]["name"]: s["image"]["ref"] for s in services(k, set(p["fixes"]))}
    lines = ["#!/usr/bin/env bash",
             "# Run on the connected side, before the drive crosses to the closed network.",
             "set -euo pipefail", 'cd "$(dirname "$0")"', "mkdir -p images"]
    for i in p["images"]:
        lines.append(f"skopeo copy --override-arch {k['arch']} docker://{sources[i['name']]} "
                     f"docker-archive:{archive_name(i)}:{i['ref']}")
    lines.append("sha256sum images/*.tar > images/SHA256SUMS")
    return "\n".join(lines) + "\n"


def deploy_script(p: dict) -> str:
    k = kit(p["kit"])
    names = [s["service"] for s in services(k, set(p["fixes"]))]
    lines = ["#!/usr/bin/env bash",
             f"# {k['name']}: {p['from']} to {p['to']}. Run on the kit, from the transfer drive.",
             "set -euo pipefail", 'cd "$(dirname "$0")"', 'NS="${NS:-platform}"', "",
             "echo '== verify files'", "sha256sum -c SHA256SUMS", "sha256sum -c images/SHA256SUMS", "",
             "echo '== load images'"]
    for i in p["images"]:
        lines.append(f"{k['runtime']} images import {archive_name(i)}")
    push = "push --plain-http" if k["registry"].endswith(":5000") else "push"
    lines += [f"{k['runtime']} images {push} {i['ref']}" for i in p["images"]]
    lines += ["", "echo '== check manifests against this cluster'",
              'kubectl -n "$NS" apply --dry-run=server -f manifests/']
    if "migrate" in p["fixes"]:
        lines += ["", "echo '== database migration 4.1'",
                  'kubectl -n "$NS" exec -i deploy/track-store -- psql -v ON_ERROR_STOP=1 -U app < migrate-4.1.sql']
    lines += ["", "echo '== apply'", 'kubectl -n "$NS" apply -f manifests/', ""]
    lines += [f"APPS=({' '.join(names)})", 'for app in "${APPS[@]}"; do',
              '  if ! kubectl -n "$NS" rollout status "deploy/$app" --timeout=180s; then',
              '    kubectl -n "$NS" get pods',
              '    for a in "${APPS[@]}"; do kubectl -n "$NS" rollout undo "deploy/$a" || true; done',
              "    echo 'update failed: rolled back' >&2", "    exit 1", "  fi", "done",
              "echo 'update complete'"]
    return "\n".join(lines) + "\n"


def files(kit_id: str, fixes) -> dict:
    p = plan(kit_id, fixes)
    out = manifests(kit_id, set(p["fixes"]))
    out["pack.sh"] = pack_script(p)
    out["deploy.sh"] = deploy_script(p)
    out["images.txt"] = "".join(f"{i['ref']} {i['digest']}\n" for i in p["images"])
    if "migrate" in p["fixes"]:
        out["migrate-4.1.sql"] = "ALTER TABLE tracks ADD COLUMN IF NOT EXISTS confidence real;\n"
    out["SHA256SUMS"] = "".join(f"{hashlib.sha256(out[n].encode()).hexdigest()}  {n}\n" for n in sorted(out))
    return out


def zipped(kit_id: str, fixes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in files(kit_id, fixes).items():
            z.writestr(name, body)
    return buf.getvalue()
