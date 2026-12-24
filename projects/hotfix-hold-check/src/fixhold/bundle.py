"""Reads what the on-call engineer pastes: Argo CD objects, Git manifests, live objects."""

from dataclasses import dataclass, field

import yaml

from .errors import InputError
from .merge import clean, last_applied, ref

MAX_TEXT = 80_000


class _Loader(yaml.SafeLoader):
    """No aliases (a small file can expand to gigabytes) and no dates (Kubernetes keeps them as text)."""

    depth = 0

    def compose_node(self, parent, index):
        if self.check_event(yaml.events.AliasEvent):
            raise InputError("YAML anchors and aliases are not read here: paste the rendered manifests")
        self.depth += 1
        if self.depth > 60:
            raise InputError("the YAML is nested too deeply")
        try:
            return super().compose_node(parent, index)
        finally:
            self.depth -= 1


_Loader.yaml_implicit_resolvers = {
    k: [(t, r) for t, r in v if t != "tag:yaml.org,2002:timestamp"]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def load_yaml(text, what):
    if len(text) > MAX_TEXT:
        raise InputError(f"{what}: more than {MAX_TEXT // 1000} kB")
    try:
        return list(yaml.load_all(text, Loader=_Loader))
    except InputError as e:
        raise InputError(f"{what}: {e}") from None
    except (yaml.YAMLError, ValueError, TypeError, RecursionError) as e:
        mark = getattr(e, "problem_mark", None)
        where = f" at line {mark.line + 1}" if mark else ""
        raise InputError(f"{what}: not valid YAML{where} ({getattr(e, 'problem', None) or type(e).__name__})") from None


def load_objects(text, what):
    out = []
    for doc in load_yaml(text, what):
        if doc is None:
            continue
        items = doc.get("items") if isinstance(doc, dict) and str(doc.get("kind", "")).endswith("List") else [doc]
        for o in items or []:
            meta = o.get("metadata") if isinstance(o, dict) else None
            if not isinstance(meta, dict) or not (o.get("apiVersion") and o.get("kind") and meta.get("name")):
                raise InputError(f"{what}: every document needs apiVersion, kind and metadata.name")
            for key in ("annotations", "labels"):
                if not isinstance(meta.get(key) or {}, dict):
                    raise InputError(f"{what}: metadata.{key} of {o['kind']} {meta['name']} is not a map")
            if not all(isinstance(v, str) for v in (o["apiVersion"], o["kind"], meta["name"])):
                raise InputError(f"{what}: apiVersion, kind and metadata.name must be text")
            if o["kind"] == "Secret":
                raise InputError(f"{what}: leave Secret '{meta['name']}' out. This tool never needs one")
            if o["kind"] not in ("Application", "AppProject") and not isinstance(o.get("spec") or {}, dict):
                raise InputError(f"{what}: spec of {o['kind']} {meta['name']} is not a map")
            out.append(o)
    seen = set()
    for o in out:
        if ref(o) in seen:
            raise InputError(f"{what}: {o['kind']} {o['metadata']['name']} appears twice")
        seen.add(ref(o))
    return out


@dataclass
class Bundle:
    app: dict
    parent: dict | None
    parent_assumed: bool
    children: int
    projects: dict
    git: dict
    previous: dict
    git_text: str
    git_raw: dict
    live: dict
    original: dict
    hpa_desired: dict = field(default_factory=dict)
    head_moved: bool = False


def tracked_by(app):
    """Name of the app-of-apps parent, from the tracking metadata Argo CD writes on what it manages."""
    meta = app["metadata"]
    notes, labels = meta.get("annotations") or {}, meta.get("labels") or {}
    tracking = notes.get("argocd.argoproj.io/tracking-id")
    owner = str(tracking).split(":")[0] if tracking else labels.get("argocd.argoproj.io/instance")
    return owner if owner and owner != meta["name"] else None


def _pick_apps(apps):
    if not apps:
        raise InputError("Argo CD objects: paste the Application that owns the workload")
    by_name = {a["metadata"]["name"]: a for a in apps}
    for a in apps:
        spec = a.get("spec")
        if not isinstance(spec, dict) or not isinstance(spec.get("syncPolicy") or {}, dict):
            raise InputError(f"Application {a['metadata']['name']}: spec or spec.syncPolicy is not a map")
        if not isinstance((spec.get("syncPolicy") or {}).get("automated") or {}, dict):
            raise InputError(f"Application {a['metadata']['name']}: spec.syncPolicy.automated is not a map")
        rules = spec.get("ignoreDifferences") or []
        if not isinstance(rules, list) or not all(isinstance(r, dict) for r in rules):
            raise InputError(f"Application {a['metadata']['name']}: spec.ignoreDifferences is not a list of rules")
    children = [a for a in apps if tracked_by(a) in by_name]
    if len(children) == 1:
        app = children[0]
    elif len(apps) == 1:
        app = apps[0]
    else:
        raise InputError("Argo CD objects: paste one Application and, if another app manages it, that parent. "
                         "The child must keep its argocd.argoproj.io/tracking-id annotation")
    return app, by_name.get(tracked_by(app))


def _head_moved(app):
    """Git is already past the commit of the last sync: the next drift is then synced even without self-heal."""
    status = app.get("status")
    status = status if isinstance(status, dict) else {}
    now = (status.get("sync") or {}).get("revision")
    done = ((status.get("operationState") or {}).get("syncResult") or {}).get("revision")
    return bool(now and done and now != done)


def read_bundle(argo, git, live="", previous=""):
    objs = load_objects(argo, "Argo CD objects")
    if any(o["kind"] == "ApplicationSet" for o in objs):
        raise InputError("Argo CD objects: ApplicationSet is not covered, only an Application as parent")
    app, parent = _pick_apps([o for o in objs if o["kind"] == "Application"])
    owner, assumed = tracked_by(app), False
    if owner and not parent:
        # Without the parent's YAML the safe guess is the one that breaks a naive plan.
        parent, assumed = {
            "apiVersion": app["apiVersion"], "kind": "Application", "metadata": {"name": owner},
            "spec": {"syncPolicy": {"automated": {"selfHeal": True}}},
        }, True
    children = [r for r in ((parent or {}).get("status") or {}).get("resources") or []
                if isinstance(r, dict) and r.get("kind") == "Application"]
    git_objs = {ref(o): o for o in load_objects(git, "Git manifests")}
    if not git_objs:
        raise InputError("Git manifests: paste what Argo CD renders for this app")
    live_raw = {ref(o): o for o in load_objects(live, "Live objects")}
    live_objs = {k: clean(o) for k, o in git_objs.items()}
    original = {k: clean(o) for k, o in git_objs.items()}
    desired = {}
    for k, o in live_raw.items():
        live_objs[k] = clean(o)
        if k in original:
            original[k] = last_applied(o) or original[k]
        count = (o.get("status") or {}).get("desiredReplicas") if o["kind"] == "HorizontalPodAutoscaler" else None
        if isinstance(count, int):
            desired[k] = count
    return Bundle(
        app=clean(app), parent=clean(parent) if parent else None, parent_assumed=assumed, children=len(children),
        projects={o["metadata"]["name"]: o for o in objs if o["kind"] == "AppProject"},
        git={k: clean(o) for k, o in git_objs.items()}, git_text=git,
        git_raw=git_objs,
        previous={ref(o): clean(o) for o in load_objects(previous, "Previous Git manifests")},
        live=live_objs, original=original, hpa_desired=desired,
        head_moved=_head_moved(app))
