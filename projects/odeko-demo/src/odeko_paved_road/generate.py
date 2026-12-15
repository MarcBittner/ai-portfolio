"""ServiceSpec to the repo files. Pure and deterministic: same spec in, same bytes out."""

from __future__ import annotations

import difflib
import hashlib

from odeko_paved_road.presets import ENVS

_BASE = {"go": "golang:1.22-alpine", "node": "node:20-slim", "python": "python:3.11-slim"}
_RUN = {"go": "RUN go build -o /app/server ./...", "node": "RUN npm ci --omit=dev",
        "python": "RUN pip install --no-cache-dir -r requirements.txt"}
_CMD = {"go": '["/app/server"]', "node": '["node", "server.js"]',
        "python": '["python", "-m", "worker"]'}


def _tf(name: str) -> str:
    return name.replace("-", "_")


def dockerfile(s: dict) -> str:
    cmd = _CMD[s["language"]]
    if s["language"] == "python" and s["http"]:
        cmd = '["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT}"]'
    return f"""FROM {_BASE[s['language']]}
RUN adduser -D -u 1001 app 2>/dev/null || useradd --create-home --uid 1001 app
WORKDIR /app
COPY . /app/
{_RUN[s['language']]}
ENV PORT={s['port']}
USER app
EXPOSE {s['port']}
CMD {cmd}
"""


def k8s_deployment(s: dict) -> str:
    n = s["name"]
    env = []
    if s["db"]:
        env.append(f"""            - name: DATABASE_URL
              valueFrom:
                secretKeyRef: {{ name: {n}-db, key: DATABASE_URL }}""")
    if s["queue"]:
        env.append(f"""            - name: QUEUE_URL
              value: https://sqs.{s['region']}.amazonaws.com/ACCOUNT_ID/{n}-events""")
    if s["cache"]:
        env.append(f"""            - name: REDIS_URL
              value: redis://{n}-cache:6379""")
    env_block = "\n          env:\n" + "\n".join(env) if env else ""
    probes = ""
    ports = ""
    svc = ""
    if s["http"]:
        probes = f"""
          readinessProbe:
            httpGet: {{ path: /health, port: {s['port']} }}
            periodSeconds: 5
          livenessProbe:
            httpGet: {{ path: /health, port: {s['port']} }}
            initialDelaySeconds: 10
            periodSeconds: 15"""
        ports = f"\n          ports: [{{ containerPort: {s['port']} }}]"
        svc = f"""---
apiVersion: v1
kind: Service
metadata:
  name: {n}
spec:
  selector: {{ app: {n} }}
  ports:
    - port: 80
      targetPort: {s['port']}
"""
    return f"""apiVersion: apps/v1
kind: Deployment
metadata:
  name: {n}
  labels: {{ app: {n}, paved-road: "true" }}
spec:
  replicas: {s['hpa_min']}
  selector:
    matchLabels: {{ app: {n} }}
  template:
    metadata:
      labels: {{ app: {n} }}
    spec:
      serviceAccountName: {n}
      securityContext: {{ runAsNonRoot: true, runAsUser: 1001 }}
      containers:
        - name: {n}
          image: ACCOUNT_ID.dkr.ecr.{s['region']}.amazonaws.com/{n}:GIT_SHA{ports}
          resources:
            requests: {{ cpu: 250m, memory: 256Mi }}
            limits: {{ cpu: 500m, memory: 512Mi }}{env_block}{probes}
{svc}"""


def k8s_hpa(s: dict) -> str:
    n = s["name"]
    return f"""apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: {n}
spec:
  scaleTargetRef: {{ apiVersion: apps/v1, kind: Deployment, name: {n} }}
  minReplicas: {s['hpa_min']}
  maxReplicas: {s['hpa_max']}
  metrics:
    - type: Resource
      resource:
        name: cpu
        target: {{ type: Utilization, averageUtilization: 70 }}
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: {n}
spec:
  minAvailable: 1
  selector:
    matchLabels: {{ app: {n} }}
"""


def k8s_serviceaccount(s: dict) -> str:
    n = s["name"]
    return f"""apiVersion: v1
kind: ServiceAccount
metadata:
  name: {n}
  annotations:
    eks.amazonaws.com/role-arn: arn:aws:iam::ACCOUNT_ID:role/{n}-irsa
"""


def argocd_root(s: dict) -> str:
    n = s["name"]
    return f"""apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: {n}-apps
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.invalid/cafe-platform/{n}.git
    targetRevision: main
    path: argocd/apps
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    automated: {{ prune: true, selfHeal: true }}
"""


def argocd_env(s: dict, env: str) -> str:
    n = s["name"]
    auto = "{ prune: true, selfHeal: true }" if env != "prod" else "{ selfHeal: true }"
    return f"""apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: {n}-{env}
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.invalid/cafe-platform/{n}.git
    targetRevision: main
    path: k8s
  destination:
    server: https://kubernetes.default.svc
    namespace: {n}-{env}
  syncPolicy:
    automated: {auto}
    syncOptions: [CreateNamespace=true]
"""


def terraform(s: dict) -> str:
    n, t = s["name"], _tf(s["name"])
    parts = [f"""module "vpc" {{
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.0"
  name    = "cafe-platform"
  cidr    = "10.20.0.0/16"
  azs     = ["{s['region']}a", "{s['region']}b", "{s['region']}c"]
  private_subnets = ["10.20.1.0/24", "10.20.2.0/24", "10.20.3.0/24"]
  public_subnets  = ["10.20.101.0/24", "10.20.102.0/24", "10.20.103.0/24"]
  enable_nat_gateway = true
}}

module "eks" {{
  source          = "terraform-aws-modules/eks/aws"
  version         = "~> 20.0"
  cluster_name    = "cafe-platform"
  cluster_version = "1.30"
  vpc_id          = module.vpc.vpc_id
  subnet_ids      = module.vpc.private_subnets
  enable_irsa     = true
}}
"""]
    if s["db"]:
        parts.append(f"""module "{t}_db" {{
  source     = "terraform-aws-modules/rds/aws"
  version    = "~> 6.0"
  identifier = "{n}"
  engine     = "postgres"
  engine_version = "16"
  instance_class = "db.t4g.medium"
  allocated_storage = 50
  multi_az   = true
  storage_encrypted = true
  backup_retention_period = 7
  subnet_ids = module.vpc.private_subnets
}}
""")
    if s["queue"]:
        parts.append(f"""resource "aws_sqs_queue" "{t}_events" {{
  name                       = "{n}-events"
  visibility_timeout_seconds = 60
  sqs_managed_sse_enabled    = true
}}
""")
    parts.append(f"""module "{t}_irsa" {{
  source    = "terraform-aws-modules/iam/aws//modules/iam-role-for-service-accounts-eks"
  version   = "~> 5.0"
  role_name = "{n}-irsa"
  oidc_providers = {{
    main = {{
      provider_arn               = module.eks.oidc_provider_arn
      namespace_service_accounts = ["{n}:{n}"]
    }}
  }}
}}
""")
    return "\n".join(parts)


def plan_resources(s: dict) -> list[str]:
    t = _tf(s["name"])
    res = ["module.vpc.aws_vpc.this[0]", "module.vpc.aws_subnet.private[0..2]",
           "module.vpc.aws_nat_gateway.this[0]", "module.eks.aws_eks_cluster.this[0]",
           "module.eks.aws_iam_openid_connect_provider.oidc_provider[0]"]
    if s["db"]:
        res += [f"module.{t}_db.module.db_instance.aws_db_instance.this[0]",
                f"module.{t}_db.module.db_subnet_group.aws_db_subnet_group.this[0]"]
    if s["queue"]:
        res.append(f"aws_sqs_queue.{t}_events")
    res += [f"module.{t}_irsa.aws_iam_role.this[0]",
            f"module.{t}_irsa.aws_iam_role_policy_attachment.this[0]"]
    return res


def plan_render(s: dict) -> str:
    res = plan_resources(s)
    lines = ["Terraform will perform the following actions (simulated plan, rendered from the "
             "template variables; no AWS account):", ""]
    lines += [f"  # {r} will be created\n  + resource {{ ... }}" for r in res]
    lines += ["", f"Plan: {len(res)} to add, 0 to change, 0 to destroy."]
    return "\n".join(lines)


def deploy_workflow(s: dict) -> str:
    n, r = s["name"], s["region"]
    return f"""name: deploy
on:
  push:
    branches: [main]
permissions:
  id-token: write
  contents: read
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::ACCOUNT_ID:role/{n}-ci
          aws-region: {r}
      - name: Build
        run: docker build -t {n}:${{{{ github.sha }}}} .
      - name: Scan
        run: trivy image --exit-code 1 --severity HIGH,CRITICAL {n}:${{{{ github.sha }}}}
      - name: Push
        run: |
          REG=ACCOUNT_ID.dkr.ecr.{r}.amazonaws.com
          aws ecr get-login-password | docker login --username AWS --password-stdin $REG
          docker push $REG/{n}:${{{{ github.sha }}}}
      - name: Terraform plan
        run: terraform -chdir=terraform plan -out=tfplan
      - name: Argo CD sync
        run: argocd app sync {n}-dev --revision ${{{{ github.sha }}}}
"""


def slo_yaml(s: dict) -> str:
    return f"""service: {s['name']}
window_days: 30
objective_pct: {s['objective']}
p95_latency_ms: {s['p95_ms']}
peak_rps: {s['peak_rps']}
pod_rps: {s['pod_rps']}
sli:
  availability: ratio of non-5xx responses to all requests
  latency: p95 request time below {s['p95_ms']} ms
alerts:
  - {{ name: page-on-burn, burn_rate_above: 1, action: page }}
"""


def readme(s: dict) -> str:
    parts = [s["language"], "HTTP" if s["http"] else "worker"]
    parts += [lbl for key, lbl in (("db", "Postgres"), ("queue", "SQS"), ("cache", "Redis"))
              if s[key]]
    return f"""# {s['name']}

Generated by the paved road: {", ".join(parts)}, {s['region']}, SLO {s['objective']}% over 30 days.

Autoscaling: HPA {s['hpa_min']} to {s['hpa_max']} pods (k8s/hpa.yaml). Delivery: GitHub Actions to
Argo CD app-of-apps (dev, staging, prod).
"""


def generate(s: dict) -> dict[str, str]:
    files = {
        "README.md": readme(s),
        "Dockerfile": dockerfile(s),
        "k8s/deployment.yaml": k8s_deployment(s),
        "k8s/hpa.yaml": k8s_hpa(s),
        "k8s/serviceaccount.yaml": k8s_serviceaccount(s),
        "argocd/app-of-apps.yaml": argocd_root(s),
        **{f"argocd/apps/{e}.yaml": argocd_env(s, e) for e in ENVS},
        "terraform/main.tf": terraform(s),
        ".github/workflows/deploy.yml": deploy_workflow(s),
        "slo.yaml": slo_yaml(s),
    }
    return dict(sorted(files.items()))


def pr_diff(files: dict[str, str], only: str | None = None) -> str:
    out = []
    for path, body in files.items():
        if only and path != only:
            continue
        lines = body.splitlines(keepends=True)
        out.append("".join(difflib.unified_diff([], lines, "/dev/null", f"b/{path}")))
    return "\n".join(out)


def revision(s: dict, env: str) -> str:
    return hashlib.sha256(f"{s['name']}:{env}:{s['hpa_max']}".encode()).hexdigest()[:7]
