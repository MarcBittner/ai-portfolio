from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from channelhub import templates


@dataclass
class ServiceSpec:
    name: str
    language: str = "go"
    needs_db: bool = True
    exposes_http: bool = False

    def normalized(self) -> ServiceSpec:
        name = re.sub(r"-+", "-", re.sub(r"[^a-z0-9-]+", "-", self.name.strip().lower())).strip("-")
        return ServiceSpec(
            name=name[:40] or "new-service",
            language=self.language if self.language in ("python", "node", "go") else "python",
            needs_db=bool(self.needs_db),
            exposes_http=bool(self.exposes_http),
        )


def generate(spec: ServiceSpec) -> dict:
    spec = spec.normalized()
    files = {
        "Dockerfile": templates.dockerfile(spec),
        f"deploy/k8s/{spec.name}.yaml": templates.k8s_manifest(spec),
        f"deploy/argocd/{spec.name}.yaml": templates.argocd_application(spec),
        f"deploy/terraform/{spec.name}.tf": templates.terraform_service(spec),
        ".github/workflows/ci.yml": templates.ci_workflow(spec),
        "slo.yaml": templates.slo_stub(spec),
    }
    return {"spec": asdict(spec), "files": files}


def channel_worker_bundle() -> dict:
    return generate(ServiceSpec(name="channel-worker", language="go", needs_db=True, exposes_http=False))
