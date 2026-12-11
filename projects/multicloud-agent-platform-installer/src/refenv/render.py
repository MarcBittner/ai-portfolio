"""Generate the reference repo: Terraform per cloud, one Helm chart with per-cloud values, an Argo CD ApplicationSet."""

from __future__ import annotations

import json

import yaml

from . import catalog as C
from . import cost
from .spec import Service


def _tags(s: Service) -> str:
    return json.dumps({"service": s.name, "managed-by": "terraform", "env": "prod"})


def terraform_aws(s: Service) -> str:
    sz = cost.size(s)
    itype = C.NODE[sz["vcpu"]]["aws"][0]
    q = f'''
resource "aws_sqs_queue" "work" {{
  name                      = "{s.name}-work"
  message_retention_seconds = 345600
  sqs_managed_sse_enabled   = true
  tags                      = local.tags
}}
''' if s.queue else ""
    return f'''terraform {{
  required_version = ">= 1.6"
  required_providers {{
    aws = {{
      source  = "hashicorp/aws"
      version = "~> 5.70"
    }}
  }}
}}

variable "admin_cidr" {{
  type        = string
  description = "CIDR allowed to reach the Kubernetes API"
  validation {{
    condition     = var.admin_cidr != "0.0.0.0/0"
    error_message = "Do not open the API server to the world."
  }}
}}

locals {{
  tags = {_tags(s)}
}}

provider "aws" {{
  region = "{C.REGION["aws"]}"
}}

data "aws_availability_zones" "available" {{
  state = "available"
}}

module "vpc" {{
  source             = "terraform-aws-modules/vpc/aws"
  version            = "~> 5.13"
  name               = "{s.name}"
  cidr               = "10.10.0.0/16"
  azs                = slice(data.aws_availability_zones.available.names, 0, 3)
  private_subnets    = ["10.10.1.0/24", "10.10.2.0/24", "10.10.3.0/24"]
  public_subnets     = ["10.10.101.0/24", "10.10.102.0/24", "10.10.103.0/24"]
  enable_nat_gateway = true
  single_nat_gateway = true
  tags               = local.tags
}}

module "eks" {{
  source                               = "terraform-aws-modules/eks/aws"
  version                              = "~> 20.24"
  cluster_name                         = "{s.name}"
  cluster_version                      = "1.31"
  vpc_id                               = module.vpc.vpc_id
  subnet_ids                           = module.vpc.private_subnets
  cluster_endpoint_public_access       = true
  cluster_endpoint_public_access_cidrs = [var.admin_cidr]
  eks_managed_node_groups = {{
    default = {{
      instance_types = ["{itype}"]
      min_size       = {sz["nodes"]}
      max_size       = {sz["nodes"] * 2}
      desired_size   = {sz["nodes"]}
    }}
  }}
  tags = local.tags
}}
{q}
output "cluster_name" {{
  value = module.eks.cluster_name
}}
'''


def terraform_gcp(s: Service) -> str:
    sz = cost.size(s)
    itype = C.NODE[sz["vcpu"]]["gcp"][0]
    zones, per_zone = cost.gcp_layout(sz["nodes"])
    q = f'''
resource "google_pubsub_topic" "work" {{
  name   = "{s.name}-work"
  labels = local.labels
}}
''' if s.queue else ""
    return f'''terraform {{
  required_version = ">= 1.6"
  required_providers {{
    google = {{
      source  = "hashicorp/google"
      version = "~> 6.8"
    }}
  }}
}}

variable "project_id" {{
  type = string
}}

variable "admin_cidr" {{
  type        = string
  description = "CIDR allowed to reach the Kubernetes API"
  validation {{
    condition     = var.admin_cidr != "0.0.0.0/0"
    error_message = "Do not open the API server to the world."
  }}
}}

locals {{
  labels = {_tags(s)}
}}

provider "google" {{
  project = var.project_id
  region  = "{C.REGION["gcp"]}"
}}

resource "google_container_cluster" "main" {{
  name                     = "{s.name}"
  location                 = "{C.REGION["gcp"]}"
  remove_default_node_pool = true
  initial_node_count       = 1
  deletion_protection      = true
  resource_labels          = local.labels
  private_cluster_config {{
    enable_private_nodes    = true
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }}
  master_authorized_networks_config {{
    cidr_blocks {{
      cidr_block   = var.admin_cidr
      display_name = "admin"
    }}
  }}
}}

resource "google_container_node_pool" "default" {{
  name       = "default"
  cluster    = google_container_cluster.main.name
  location   = "{C.REGION["gcp"]}"
  node_count = {per_zone}
  node_locations = {json.dumps([f"{C.REGION['gcp']}-{z}" for z in "abc"[:zones]])}
  node_config {{
    machine_type = "{itype}"
    labels       = local.labels
  }}
}}
{q}
output "cluster_name" {{
  value = google_container_cluster.main.name
}}
'''


def terraform_azure(s: Service) -> str:
    sz = cost.size(s)
    itype = C.NODE[sz["vcpu"]]["azure"][0]
    tier = cost.azure_tier(s)
    q = f'''
resource "azurerm_servicebus_namespace" "main" {{
  name                = "{s.name}-sb"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  sku                 = "Standard"
  tags                = local.tags
}}

resource "azurerm_servicebus_queue" "work" {{
  name         = "work"
  namespace_id = azurerm_servicebus_namespace.main.id
}}
''' if s.queue else ""
    return f'''terraform {{
  required_version = ">= 1.6"
  required_providers {{
    azurerm = {{
      source  = "hashicorp/azurerm"
      version = "~> 4.8"
    }}
  }}
}}

variable "subscription_id" {{
  type = string
}}

variable "admin_cidr" {{
  type        = string
  description = "CIDR allowed to reach the Kubernetes API"
  validation {{
    condition     = var.admin_cidr != "0.0.0.0/0"
    error_message = "Do not open the API server to the world."
  }}
}}

locals {{
  tags = {_tags(s)}
}}

provider "azurerm" {{
  features {{}}
  subscription_id = var.subscription_id
}}

resource "azurerm_resource_group" "main" {{
  name     = "{s.name}"
  location = "{C.REGION["azure"]}"
  tags     = local.tags
}}

resource "azurerm_kubernetes_cluster" "main" {{
  name                = "{s.name}"
  location            = azurerm_resource_group.main.location
  resource_group_name = azurerm_resource_group.main.name
  dns_prefix          = "{s.name}"
  sku_tier            = "{tier}"
  tags                = local.tags
  default_node_pool {{
    name       = "default"
    vm_size    = "{itype}"
    node_count = {sz["nodes"]}
    zones      = ["1", "2", "3"]
  }}
  identity {{
    type = "SystemAssigned"
  }}
  api_server_access_profile {{
    authorized_ip_ranges = [var.admin_cidr]
  }}
}}
{q}
output "cluster_name" {{
  value = azurerm_kubernetes_cluster.main.name
}}
'''


TERRAFORM = {"aws": terraform_aws, "gcp": terraform_gcp, "azure": terraform_azure}

INGRESS = {
    "aws": ("alb", {"alb.ingress.kubernetes.io/scheme": "internet-facing", "alb.ingress.kubernetes.io/target-type": "ip"}),
    "gcp": ("gce", {"kubernetes.io/ingress.class": "gce"}),
    "azure": ("nginx", {"service.beta.kubernetes.io/azure-load-balancer-health-probe-request-path": "/healthz"}),
}
STORAGE_CLASS = {"aws": "gp3", "gcp": "premium-rwo", "azure": "managed-csi"}
SA_ANNOTATION = {
    "aws": {},
    "gcp": {"iam.gke.io/gcp-service-account": "SA@PROJECT_ID.iam.gserviceaccount.com"},
    "azure": {"azure.workload.identity/client-id": "CLIENT_ID"},
}


def helm_values(s: Service, cloud: str) -> dict:
    cls, ann = INGRESS[cloud]
    sa = {"eks.amazonaws.com/role-arn": f"arn:aws:iam::ACCOUNT_ID:role/{s.name}"} if cloud == "aws" else dict(SA_ANNOTATION[cloud])
    return {
        "cloud": cloud,
        "image": {"repository": s.image, "tag": s.tag},
        "replicaCount": s.replicas,
        "service": {"port": s.port},
        "resources": {
            "requests": {"cpu": f"{int(s.cpu_request * 1000)}m", "memory": f"{s.mem_request_mb}Mi"},
            "limits": {"cpu": f"{int((s.cpu_limit or s.cpu_request) * 1000)}m", "memory": f"{s.mem_limit_mb or s.mem_request_mb}Mi"},
        },
        "securityContext": {"runAsNonRoot": not s.run_as_root, "readOnlyRootFilesystem": True, "allowPrivilegeEscalation": False},
        "probes": {"path": s.health_path or "/health", "port": s.port},
        "topologySpread": {"key": "topology.kubernetes.io/zone", "maxSkew": 1},
        "env": dict(s.env),
        "externalSecrets": list(s.secret_env),
        "serviceAccount": {"annotations": sa},
        "ingress": {"enabled": bool(s.host), "className": cls, "host": s.host or "example.invalid", "annotations": ann},
        "persistence": {"enabled": s.storage_gb > 0, "size": f"{s.storage_gb}Gi", "storageClass": STORAGE_CLASS[cloud]},
        "queue": {"enabled": s.queue, "provider": C.QUEUE_NAME[cloud].lower().replace("/", "").replace(" ", "-")},
    }


CHART_YAML = "apiVersion: v2\nname: web-service\ndescription: One service, the same on every cloud\ntype: application\nversion: 0.1.0\nappVersion: \"1.0\"\n"

DEPLOYMENT = '''apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels: {app: {{ .Release.Name }}}
  template:
    metadata:
      labels: {app: {{ .Release.Name }}}
    spec:
      serviceAccountName: {{ .Release.Name }}
      securityContext: {{- toYaml .Values.securityContext | nindent 8 }}
      topologySpreadConstraints:
        - maxSkew: {{ .Values.topologySpread.maxSkew }}
          topologyKey: {{ .Values.topologySpread.key }}
          whenUnsatisfiable: DoNotSchedule
          labelSelector: {matchLabels: {app: {{ .Release.Name }}}}
      containers:
        - name: app
          image: "{{ .Values.image.repository }}:{{ .Values.image.tag }}"
          ports: [{containerPort: {{ .Values.service.port }}}]
          resources: {{- toYaml .Values.resources | nindent 12 }}
          readinessProbe: {httpGet: {path: {{ .Values.probes.path }}, port: {{ .Values.probes.port }}}}
          livenessProbe: {httpGet: {path: {{ .Values.probes.path }}, port: {{ .Values.probes.port }}}}
          env:
            {{- range $k, $v := .Values.env }}
            - {name: {{ $k }}, value: {{ $v | quote }}}
            {{- end }}
            {{- range .Values.externalSecrets }}
            - name: {{ . }}
              valueFrom: {secretKeyRef: {name: {{ $.Release.Name }}-secrets, key: {{ . }}}}
            {{- end }}
'''

SERVICE = '''apiVersion: v1
kind: Service
metadata:
  name: {{ .Release.Name }}
spec:
  selector: {app: {{ .Release.Name }}}
  ports: [{port: 80, targetPort: {{ .Values.service.port }}}]
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: {{ .Release.Name }}
  annotations: {{- toYaml .Values.serviceAccount.annotations | nindent 4 }}
'''

INGRESS_T = '''{{- if .Values.ingress.enabled }}
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {{ .Release.Name }}
  annotations: {{- toYaml .Values.ingress.annotations | nindent 4 }}
spec:
  ingressClassName: {{ .Values.ingress.className }}
  rules:
    - host: {{ .Values.ingress.host }}
      http:
        paths:
          - {path: /, pathType: Prefix, backend: {service: {name: {{ .Release.Name }}, port: {number: 80}}}}
{{- end }}
'''


def applicationset(s: Service) -> str:
    els = [{"cluster": f"{s.name}-{c}", "cloud": c, "server": f"https://{s.name}-{c}.clusters.internal"} for c in s.clouds]
    doc = {
        "apiVersion": "argoproj.io/v1alpha1",
        "kind": "ApplicationSet",
        "metadata": {"name": s.name, "namespace": "argocd"},
        "spec": {
            "generators": [{"list": {"elements": els}}],
            "template": {
                "metadata": {"name": "{{cluster}}"},
                "spec": {
                    "project": "default",
                    "source": {"repoURL": "https://git.example.invalid/platform/reference-env.git", "targetRevision": "v1.0.0", "path": "helm/web-service",
                               "helm": {"releaseName": s.name, "valueFiles": ["../values-{{cloud}}.yaml"]}},
                    "destination": {"server": "{{server}}", "namespace": s.name},
                    "syncPolicy": {"automated": {"prune": True, "selfHeal": True}, "syncOptions": ["CreateNamespace=true"]},
                },
            },
        },
    }
    return yaml.safe_dump(doc, sort_keys=False)


def render(s: Service) -> dict[str, str]:
    files: dict[str, str] = {}
    for c in s.clouds:
        files[f"terraform/{c}/main.tf"] = TERRAFORM[c](s)
        files[f"helm/values-{c}.yaml"] = yaml.safe_dump(helm_values(s, c), sort_keys=False)
    files["helm/web-service/Chart.yaml"] = CHART_YAML
    files["helm/web-service/templates/deployment.yaml"] = DEPLOYMENT
    files["helm/web-service/templates/service.yaml"] = SERVICE
    files["helm/web-service/templates/ingress.yaml"] = INGRESS_T
    files["gitops/applicationset.yaml"] = applicationset(s)
    return files
