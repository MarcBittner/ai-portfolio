"""The verdict for each part, worked out from the two plans, the manifests and the table."""

import json
import os
import shutil
import tempfile
from pathlib import Path

import yaml

from . import checks, render
from .table import CHOICES, CLOUD_ONLY, DEFAULTS, DIFFERENCES, OBJECTS, PARTS, WILDCARD

CLOUDS = ("aws", "gcp")
CLOUD_NAMES = {"aws": "AWS", "gcp": "Google Cloud"}


def root_dir() -> Path:
    return Path(os.environ.get("APP_ROOT") or Path(__file__).resolve().parents[2])


def code_lines(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip() and not line.strip().startswith("#"))


def part_of(resource: dict) -> str:
    return resource["name"].split("_")[0]


class Catalog:
    def __init__(self, root: Path, plans: dict, versions: dict):
        self.root, self.plans, self.versions = root, plans, versions
        self._rendered = {}

    @classmethod
    def load(cls):
        root = root_dir()
        data = json.loads(Path(os.environ.get("PLANS") or root / "build" / "plans.json").read_text())
        return cls(root, data["plans"], data["versions"])

    def plan(self, cloud: str, choice: dict) -> dict:
        return self.plans[cloud]["-".join(choice[k] for k in ("queue", "database", "signin", "grant"))]

    def rendered(self, cloud: str, choice: dict) -> list:
        key = (cloud, choice["queue"], choice["database"], choice["signin"])
        if key not in self._rendered:
            with tempfile.TemporaryDirectory() as tmp:
                repo = Path(tmp)
                for folder in ("components", "overlays", "flux"):
                    shutil.copytree(self.root / "gitops" / folder, repo / folder)
                (repo / "clusters" / cloud).mkdir(parents=True)
                (repo / "clusters" / cloud / "kustomization.yaml").write_text(
                    render.cluster_kustomization(choice, cloud))
                objects = render.flux_build(repo, cloud)
                flux = [yaml.safe_load(p.read_text()) for p in sorted((repo / "flux").glob("*.yaml"))]
                self._rendered[key] = objects + flux
        return self._rendered[key]

    def _manifests(self, cloud: str, choice: dict, part: str) -> list:
        found = [o for o in self.rendered(cloud, choice) if OBJECTS[(o["kind"], o["metadata"]["name"])] == part]
        # Each cluster reads its own folder; that one line is not a change to the rollout.
        return [{**o, "spec": {k: v for k, v in o["spec"].items() if k != "path"}} if part == "rollout" else o
                for o in found]

    def files(self, cloud: str, choice: dict, part: str) -> list:
        """The files that make up one part on one cloud, as (path, text)."""
        option = choice.get(CHOICES[part][0]) if part in CHOICES else None
        paths = []
        infra = self.root / "infra" / cloud
        for name in (f"{part}.tf", f"{part}_{option}.tf"):
            if (infra / name).exists():
                paths.append(infra / name)
        components = self.root / "gitops" / "components"
        overlay = self.root / "gitops" / "overlays" / cloud
        folder = {
            "app": components / "app",
            "queue": components / "queue-nats" if option == "nats" else None,
            "database": components / "database-cnpg" if option == "cnpg" else None,
            "signin": components / "signin-keycloak" if option == "keycloak" else None,
            "rollout": self.root / "gitops" / "flux",
        }.get(part)
        if folder:
            paths += sorted(p for p in folder.glob("*.yaml") if p.name != "kustomization.yaml")
        if part == "app":
            paths = [p for p in paths if p.name != "serviceaccount.yaml"]
        if part == "files":
            paths.append(overlay / "config.yaml")
        if part == "access":
            paths.append(components / "app" / "serviceaccount.yaml")
            if (overlay / "identity.yaml").exists():
                paths.append(overlay / "identity.yaml")
        return [(str(p.relative_to(self.root)), p.read_text()) for p in paths]

    def compare(self, choice: dict) -> dict:
        picks = [(part, choice[var]) for part, (var, _) in CHOICES.items()]
        refused_choices = [pick for pick in picks if pick in CLOUD_ONLY]
        aws, gcp = self.plan("aws", choice), self.plan("gcp", choice)
        # A stopped plan shows nothing, so the other rows come from the last choice Google can plan.
        allowed = dict(choice)
        for part, _ in refused_choices:
            allowed[CHOICES[part][0]] = DEFAULTS[CHOICES[part][0]]
        shown = {"aws": (aws, choice), "gcp": (self.plan("gcp", allowed), allowed)}

        parts = []
        for part, name, meaning in PARTS:
            sides = {}
            manifests = {}
            for cloud in CLOUDS:
                plan, picked = shown[cloud]
                blocked = cloud == "gcp" and part in [p for p, _ in refused_choices]
                resources = [] if blocked else [r for r in plan["resources"] if part_of(r) == part]
                manifests[cloud] = [] if blocked else self._manifests(cloud, picked, part)
                files = [] if blocked else self.files(cloud, picked, part)
                sides[cloud] = {
                    "resources": [r["address"] for r in resources],
                    "objects": [f"{o['kind']} {o['metadata']['name']}" for o in manifests[cloud]],
                    "lines": sum(code_lines(text) for _, text in files),
                }
            has = {c: bool(sides[c]["resources"] or sides[c]["objects"]) for c in CLOUDS}
            note = ""
            if not (has["aws"] and has["gcp"]):
                verdict = "only"
                note = f"Only {CLOUD_NAMES['aws' if has['aws'] else 'gcp']} knows this part."
            elif not (sides["aws"]["resources"] or sides["gcp"]["resources"]) and manifests["aws"] == manifests["gcp"]:
                verdict = "as-is"
                note = "The same files are applied on both clouds."
            else:
                verdict = "module"
                note = "It moves, but the Google side is written again."
            differs = None
            for row in DIFFERENCES:
                if row["part"] == part and row["aws"](aws["resources"]) and row["gcp"](shown["gcp"][0]["resources"]) \
                        and verdict != "only":
                    differs = {"text": row["text"], "sources": row["sources"]}
            parts.append({"id": part, "name": name, "meaning": meaning, "verdict": verdict, "note": note,
                          "differs": differs, "sides": sides})

        rights = {c: checks.rights(c, shown[c][0]["resources"]) for c in CLOUDS}
        rights["refused"] = [w for c in CLOUDS for w in checks.wildcards(c, shown[c][0]["resources"])]
        refusals = [{"part": part, **CLOUD_ONLY[(part, option)]} for part, option in refused_choices]
        if rights["refused"]:
            refusals.append({"part": "access", **WILDCARD})
        counts = {v: sum(p["verdict"] == v for p in parts) for v in ("as-is", "module", "only")}
        return {
            "parts": parts,
            "counts": counts,
            "refusals": refusals,
            "rights": rights,
            "plans": {c: {"ok": p["ok"], "error": p["error"], "resources": len(p["resources"])}
                      for c, p in (("aws", aws), ("gcp", gcp))},
        }

    def detail(self, choice: dict, part: str) -> dict:
        view = self.compare(choice)
        row = next(p for p in view["parts"] if p["id"] == part)
        allowed = dict(choice)
        for refusal in view["refusals"]:
            var = CHOICES[refusal["part"]][0]
            allowed[var] = DEFAULTS[var]
        detail = {}
        for cloud in CLOUDS:
            picked = choice if cloud == "aws" else allowed
            shown = set(row["sides"][cloud]["resources"])
            detail[cloud] = {
                "plan": [r["text"] for r in self.plan(cloud, picked)["resources"] if r["address"] in shown],
                "files": [{"path": path, "text": text} for path, text in self.files(cloud, picked, part)]
                if row["sides"][cloud]["resources"] or row["sides"][cloud]["objects"] else [],
            }
        return detail
