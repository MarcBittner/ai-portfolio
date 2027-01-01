"""One visitor's git repository and the small record of a cluster that git is applied to."""

import copy
import difflib
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

from . import render

# Today's cloud is the one the demo rolls out to.
CLOUD = "aws"

HAND_CHANGES = {
    "replicas": "Run 5 copies instead of 2",
    "image": "Swap in another image",
    "access": "Let the program read every secret",
}


def _git(repo: Path, *args: str) -> str:
    env = {"HOME": str(repo), "PATH": "/usr/local/bin:/usr/bin:/bin", "GIT_CONFIG_GLOBAL": "/dev/null",
           "GIT_CONFIG_NOSYSTEM": "1"}
    identity = ["-c", "user.name=demo rollout", "-c", "user.email=rollout@example.invalid"]
    done = subprocess.run(["git", *identity, *args], cwd=repo, env=env, capture_output=True, text=True, timeout=30,
                          check=True)
    return done.stdout


def _key(item: dict) -> tuple:
    return item["kind"], item["metadata"]["name"]


def _dump(objects: dict) -> list:
    text = "".join(f"# {kind} {name}\n" + yaml.safe_dump(objects[(kind, name)]) for kind, name in sorted(objects))
    return text.splitlines(keepends=True)


def _diff(before: dict, after: dict, old: str, new: str) -> str:
    changed = {k for k in {*before, *after} if before.get(k) != after.get(k)}
    return "".join(difflib.unified_diff(_dump({k: v for k, v in before.items() if k in changed}),
                                        _dump({k: v for k, v in after.items() if k in changed}), old, new, n=2))


class Cluster:
    def __init__(self, root: Path):
        self.dir = Path(tempfile.mkdtemp(prefix="visitor-"))
        self.record: dict = {}
        self.commit = ""
        self.commit_diff = ""
        self.rolled = None
        self.drift = None
        for folder in ("components", "overlays", "flux"):
            shutil.copytree(root / "gitops" / folder, self.dir / folder)
        _git(self.dir, "init", "-q", "-b", "main")
        _git(self.dir, "add", "components", "overlays", "flux")
        _git(self.dir, "commit", "-q", "-m", "The service, before any rollout")

    def close(self) -> None:
        shutil.rmtree(self.dir, ignore_errors=True)

    def _desired(self) -> dict:
        return {_key(o): o for o in render.flux_build(self.dir, CLOUD)}

    def rollout(self, choice: dict) -> None:
        for cloud in ("aws", "gcp"):
            folder = self.dir / "clusters" / cloud
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "kustomization.yaml").write_text(render.cluster_kustomization(choice, cloud))
        (self.dir / "choices.tfvars").write_text("".join(f'{k} = "{v}"\n' for k, v in sorted(choice.items())))
        _git(self.dir, "add", "clusters", "choices.tfvars")
        if _git(self.dir, "status", "--porcelain", "--untracked-files=no"):
            message = "Roll out: " + ", ".join(f"{k} {v}" for k, v in sorted(choice.items()))
            _git(self.dir, "commit", "-q", "-m", message)
            self.commit_diff = _git(self.dir, "show", "--format=commit %h%n%s%n", "HEAD")
        self.commit = _git(self.dir, "rev-parse", "--short", "HEAD").strip()
        self.record = self._desired()
        self.rolled = dict(choice)
        self.drift = None

    def change_by_hand(self, kind: str) -> None:
        """Edit the record as a person with kubectl would, then let git win."""
        before = copy.deepcopy(self.record)
        deployment = self.record[("Deployment", "app")]
        if kind == "replicas":
            deployment["spec"]["replicas"] = 5
        elif kind == "image":
            container = deployment["spec"]["template"]["spec"]["containers"][0]
            container["image"] = container["image"].rsplit(":", 1)[0] + ":6.9.2"
        else:
            self.record[("Role", "app")]["rules"].append(
                {"apiGroups": [""], "resources": ["secrets"], "verbs": ["get", "list"]})
        changed = copy.deepcopy(self.record)
        self.record = self._desired()
        self.drift = {
            "what": HAND_CHANGES[kind],
            "commit": self.commit,
            "hand_diff": _diff(before, changed, "what git says", "cluster, changed by hand"),
            "restore_diff": _diff(changed, self.record, "cluster, changed by hand", f"put back from {self.commit}"),
        }

    def view(self) -> list:
        found = []
        for (kind, name), item in sorted(self.record.items()):
            spec = item.get("spec", {})
            text = ""
            if "replicas" in spec:
                text = f"{spec['replicas']} copies, {spec['template']['spec']['containers'][0]['image']}"
            elif kind == "Role":
                text = "; ".join(f"{' '.join(r['verbs'])} {' '.join(r['resources'])}" for r in item["rules"])
            found.append({"kind": kind, "name": name, "summary": text})
        return found
