"""Render the files a new service receives from the golden path."""

from pathlib import Path

HERE = Path(__file__).parent
REQUIRED_JOBS = ["terraform_validate", "terraform_plan", "unit_test", "sast", "secret_detection", "image_scan"]

PIPELINE = """\
stages: [validate, test, scan, plan, staging, gate, production]

include:
  - template: Jobs/SAST.gitlab-ci.yml
  - template: Jobs/Secret-Detection.gitlab-ci.yml

variables:
  SERVICE: {name}
  SLO_TARGET: "{target}"
  IMAGE: $CI_REGISTRY_IMAGE:$CI_COMMIT_SHORT_SHA

terraform_validate:
  stage: validate
  image: {{ name: "hashicorp/terraform:1.9", entrypoint: [""] }}
  script:
    - terraform fmt -check -recursive
    - terraform init -backend=false
    - terraform validate

unit_test:
  stage: test
  image: python:3.11-slim
  script:
    - pip install -r requirements.txt pytest
    - pytest -q

image_build:
  stage: test
  image: docker:27
  services: ["docker:27-dind"]
  script:
    - echo "$CI_REGISTRY_PASSWORD" | docker login -u "$CI_REGISTRY_USER" --password-stdin "$CI_REGISTRY"
    - docker build -t "$IMAGE" .
    - docker push "$IMAGE"

image_scan:
  stage: scan
  image: {{ name: "aquasec/trivy:0.56.2", entrypoint: [""] }}
  script:
    - TRIVY_USERNAME="$CI_REGISTRY_USER" TRIVY_PASSWORD="$CI_REGISTRY_PASSWORD" trivy image --exit-code 1 --severity HIGH,CRITICAL "$IMAGE"

.terraform:
  image: {{ name: "hashicorp/terraform:1.9", entrypoint: [""] }}
  variables:
    TF_ENV: staging
    TF_HTTP_USERNAME: gitlab-ci-token
    TF_HTTP_PASSWORD: $CI_JOB_TOKEN
    TF_HTTP_LOCK_METHOD: POST
    TF_HTTP_UNLOCK_METHOD: DELETE
  before_script:
    - export TF_VAR_environment="$TF_ENV"
    - export TF_HTTP_ADDRESS="$CI_API_V4_URL/projects/$CI_PROJECT_ID/terraform/state/$SERVICE-$TF_ENV"
    - export TF_HTTP_LOCK_ADDRESS="$TF_HTTP_ADDRESS/lock" TF_HTTP_UNLOCK_ADDRESS="$TF_HTTP_ADDRESS/lock"
    - terraform init

terraform_plan:
  extends: .terraform
  stage: plan
  script:
    - terraform plan -out=plan.tfplan
  artifacts:
    paths: [plan.tfplan]

deploy_staging:
  extends: .terraform
  stage: staging
  environment: staging
  rules: [{{ if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH" }}]
  script:
    - terraform apply -auto-approve plan.tfplan

production_slo_id:
  extends: .terraform
  stage: gate
  variables:
    TF_ENV: production
  rules: [{{ if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH" }}]
  script:
    - echo "SLO_ID=$(terraform output -raw slo_id 2>/dev/null | grep -E '^[a-z0-9]+$' || true)" > slo.env
  artifacts:
    reports:
      dotenv: slo.env

slo_gate:
  stage: gate
  image: python:3.11-slim
  needs: [production_slo_id]
  rules: [{{ if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH" }}]
  script:
    - python ci/slo_gate.py

deploy_production:
  extends: .terraform
  stage: production
  variables:
    TF_ENV: production
  environment: production
  needs: [deploy_staging, slo_gate]
  rules: [{{ if: "$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH", when: manual }}]
  script:
    - terraform apply -auto-approve
"""

MAIN_TF = """\
terraform {{
  backend "http" {{}}
}}

module "service" {{
  source      = "./modules/service"
  name        = "{name}"
  environment = var.environment
  team        = "{team}"
}}

module "observability" {{
  source              = "./modules/observability"
  name                = "{name}"
  environment         = var.environment
  team                = "{team}"
  availability_target = {target}
  latency_ms          = {latency_ms}
}}

variable "environment" {{
  type    = string
  default = "staging"
}}

output "slo_id" {{
  value = module.observability.slo_id
}}
"""


def render(name: str, team: str, target: float, latency_ms: int) -> dict[str, str]:
    values = {"name": name, "team": team, "target": target, "latency_ms": latency_ms}
    files = {"main.tf": MAIN_TF.format(**values), ".gitlab-ci.yml": PIPELINE.format(**values)}
    for module in ("service", "observability"):
        files[f"modules/{module}/main.tf"] = (HERE / "modules" / module / "main.tf").read_text()
    files["ci/slo_gate.py"] = (HERE / "slo_gate.py").read_text()
    return files
