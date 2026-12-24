"""Reads the files a platform team already has into one checked model. Every error names its file."""

import json
from dataclasses import dataclass
from datetime import date, datetime

import yaml
from pydantic import BaseModel, Field, ValidationError, field_validator

from fixreach.dockerfile import final_build


class WorkspaceError(ValueError):
    def __init__(self, path: str, message: str):
        super().__init__(f"{path}: {message}")
        self.path, self.message = path, message


class Platform(BaseModel):
    registry: str
    environments: list[str] = Field(min_length=1, max_length=8)
    shared_workflow: str = Field(min_length=1)
    today: date | None = None

    @field_validator("environments")
    @classmethod
    def distinct(cls, names):
        if len(set(names)) != len(names):
            raise ValueError("each environment may appear once")
        return names


class Image(BaseModel):
    repository: str
    tag: str
    digest: str
    built: str
    base: str = ""
    signed: bool = False
    cache_hit: bool = False
    installs: list[str] = []
    packages: dict[str, str]

    @field_validator("built")
    @classmethod
    def a_time(cls, value):
        moment = datetime.fromisoformat(value)
        if moment.tzinfo:
            moment = (moment - moment.utcoffset()).replace(tzinfo=None)
        return moment.isoformat(timespec="minutes")


class Registry(BaseModel):
    images: list[Image] = Field(max_length=600)


class ContainerStatus(BaseModel):
    image: str = ""
    imageID: str = ""


class PodStatus(BaseModel):
    phase: str = "Running"
    containerStatuses: list[ContainerStatus] | None = None


class Pod(BaseModel):
    status: PodStatus = PodStatus()


class PodList(BaseModel):
    items: list[Pod]


class Vulnerability(BaseModel):
    VulnerabilityID: str
    PkgName: str
    FixedVersion: str | None = ""
    Severity: str = "UNKNOWN"
    PublishedDate: str | None = None


class ScanResult(BaseModel):
    Vulnerabilities: list[Vulnerability] | None = None


class Scan(BaseModel):
    Results: list[ScanResult] = []


@dataclass(frozen=True)
class Advisory:
    id: str
    package: str
    fixed: str
    severity: str
    published: str


@dataclass
class State:
    files: dict[str, str]
    platform: Platform
    images: list[Image]
    apt: dict[str, str]
    advisories: list[Advisory]
    values: dict[str, dict]
    pods: dict[str, dict]
    running: dict[str, dict[str, list[str]]]

    @property
    def services(self) -> list[str]:
        names = {p.split("/")[1] for p in self.files if p.startswith("repos/") and p.endswith("/Dockerfile")}
        for doc in self.values.values():
            names |= set(doc["services"])
        for found in self.running.values():
            names |= set(found)
        return sorted(names)

    @property
    def bases(self) -> list[str]:
        return sorted(p.split("/")[1] for p in self.files if p.startswith("bases/") and p.endswith("/Dockerfile"))

    def repository(self, name: str) -> str:
        return f"{self.platform.registry}/{name}"


class _NoAliasLoader(yaml.SafeLoader):
    """Aliases let a few lines expand into gigabytes; values files here never need them."""

    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise yaml.YAMLError("YAML aliases are not accepted")
        return super().compose_node(parent, index)


def _read(files: dict[str, str], path: str, parse, model=None):
    if path not in files:
        raise WorkspaceError(path, "this file is missing")
    if not files[path].strip():
        raise WorkspaceError(path, "the file is empty")
    try:
        data = parse(files[path])
        return model.model_validate(data) if model else data
    except ValidationError as exc:
        first = exc.errors()[0]
        where = ".".join(str(p) for p in first["loc"]) or "top level"
        raise WorkspaceError(path, f"{where}: {first['msg']}") from None
    except RecursionError:
        raise WorkspaceError(path, "nested too deeply") from None
    except json.JSONDecodeError as exc:
        raise WorkspaceError(path, f"not valid JSON, line {exc.lineno}, column {exc.colno}") from None
    except (ValueError, yaml.YAMLError) as exc:
        raise WorkspaceError(path, " ".join(str(exc).split())[:200]) from None


def container_image(container: dict, registry: str) -> tuple[str, str] | None:
    """Service name and running digest of one container status, or None when it is not ours or never started."""
    image_id = (container.get("imageID") or "").removeprefix("docker-pullable://")
    if not image_id:
        return None
    repository, at, digest = image_id.partition("@")
    if not at:
        repository, digest = container.get("image", "").partition("@")[0], image_id
        head, colon, tag = repository.rpartition(":")
        repository = head if colon and "/" not in tag else repository
    name = repository.removeprefix(registry + "/")
    return (name, digest) if name != repository else None


def running_digests(pods: dict, registry: str) -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for pod in pods["items"]:
        status = pod.get("status") or {}
        if status.get("phase") in ("Succeeded", "Failed"):
            continue
        for container in status.get("containerStatuses") or []:
            match = container_image(container, registry)
            if match and match[1] not in found.setdefault(match[0], []):
                found[match[0]].append(match[1])
    return found


def _yaml(text: str):
    return yaml.load(text, Loader=_NoAliasLoader)


def load(files: dict[str, str]) -> State:
    platform = _read(files, "platform.yaml", _yaml, Platform)
    images = _read(files, "registry.json", json.loads, Registry).images
    apt = _read(files, "apt-index.json", json.loads)
    if not isinstance(apt, dict) or not all(isinstance(v, str) for v in apt.values()):
        raise WorkspaceError("apt-index.json", "expected an object of package name to version")
    advisories = {}
    for result in _read(files, "scan.json", json.loads, Scan).Results:
        for v in result.Vulnerabilities or []:
            fixed = (v.FixedVersion or "").split(",")[0].strip()
            advisories[(v.VulnerabilityID, v.PkgName)] = Advisory(
                v.VulnerabilityID, v.PkgName, fixed, v.Severity.upper(), (v.PublishedDate or "")[:10]
            )
    values, pods, running = {}, {}, {}
    for env in platform.environments:
        path = f"envs/{env}/values.yaml"
        doc = _read(files, path, _yaml)
        services = doc.get("services") if isinstance(doc, dict) else None
        if not isinstance(services, dict):
            raise WorkspaceError(path, "expected a 'services' mapping")
        for name, entry in services.items():
            image = entry.get("image") if isinstance(entry, dict) else None
            if not isinstance(name, str) or not isinstance(image, dict):
                raise WorkspaceError(path, f"services.{name} needs an 'image' mapping")
            if not all(isinstance(image.get(k, ""), str) for k in ("repository", "tag", "digest")):
                raise WorkspaceError(path, f"services.{name}.image: repository, tag and digest must be text")
        values[env] = doc
        path = f"envs/{env}/pods.json"
        _read(files, path, json.loads, PodList)
        pods[env] = json.loads(files[path])
        running[env] = running_digests(pods[env], platform.registry)
    for path, text in files.items():
        if path.endswith("/Dockerfile"):
            _read({path: text}, path, final_build)
    state = State(dict(files), platform, images, apt, list(advisories.values()), values, pods, running)
    if len(state.services) > 100 or len(advisories) > 500:
        raise WorkspaceError("platform.yaml", "at most 100 services and 500 advisories")
    return state
