"""Turns the Beanstalk settings into Kubernetes, Terraform and pipeline files.

A straight translation carries what is listed in option_settings. Each fix is one decision a person
takes for something that has no automatic counterpart on EKS.
"""

import json
import re
from dataclasses import dataclass

import yaml

from .beanstalk import ENV, MASK, RDS, Config

ACCOUNT, REGION = "000000000000", "us-east-1"
APP_PORT = 8080
SIZES = {"t3.small": ("250m", "512Mi"), "t3.medium": ("500m", "1Gi"), "t3.large": ("1", "2Gi")}
REF = re.compile(r'`\s*\{\s*"Ref"\s*:\s*"(\w+)"\s*\}\s*`')
MKDIR = re.compile(r"^mkdir -p (/[\w./-]+)$")
TIME_ZONE = re.compile(r"^timedatectl set-timezone ([\w/+-]+)$")
CRON = re.compile(r"^(\S+ \S+ \S+ \S+ \S+) \S+ curl -s -X POST http://localhost(/[\w/-]+)$")
DB_HOST = "payoff-quote-db.made-up.us-east-1.rds.amazonaws.com"

CARRIED, CHANGED, NONE, PERSON = "carried", "changed", "no counterpart", "a person decides"


def resource_value(config, logical):
    """What CloudFormation's Ref gives for the two resource types the samples declare."""
    kind = config.find("Resources", logical)
    name = re.search(r"(?:QueueName|TopicName):\s*(\S+)", "\n".join(config.files[kind.file].splitlines()
                                                                    [kind.line:]))
    if kind.value == "AWS::SQS::Queue":
        return f"https://sqs.{REGION}.amazonaws.com/{ACCOUNT}/{name[1]}"
    return f"arn:aws:sns:{REGION}:{ACCOUNT}:{name[1]}"


def secret_id(service, name):
    return f"{service}/{name}"


@dataclass
class Translation:
    rows: list
    files: dict


def _dump(*documents):
    return "---\n".join(yaml.safe_dump(d, sort_keys=False, width=200) for d in documents)


def _meta(service, **extra):
    return {"name": service, "labels": {"app": service}, **extra}


class Builder:
    def __init__(self, config: Config, service, fixes):
        self.config, self.service, self.fixes = config, service, set(fixes)
        self.data, self.annotations, self.mounts, self.secret_env = {}, {}, [], []
        self.cron = None
        self.resources = []

    def decide(self, s):
        """(status, note, fix, (file, text to find) or None) for one setting, filling the files."""
        g, n, v = s.group, s.name, s.value
        cm, dep, hpa = "k8s/configmap.yaml", "k8s/deployment.yaml", "k8s/hpa.yaml"
        ing, tf, svc = "k8s/ingress.yaml", "infra/main.tf", "k8s/service.yaml"

        if g == ENV:
            if s.secret:
                self.secret_env.append(n)
                return (CHANGED, "Now a reference to Secrets Manager. The value is written nowhere.", None,
                        (dep, f"name: {n}"))
            ref = REF.fullmatch(v)
            if ref:
                fix = {"ScanQueue": "scan-queue", "FailedImportTopic": "alert-topic"}.get(ref[1])
                if fix in self.fixes:
                    self.data[n] = resource_value(self.config, ref[1])
                    return (CARRIED, "Terraform creates the resource and the program gets its address.", fix,
                            (cm, f"{n}:"))
                self.data[n] = v
                return (PERSON, "Beanstalk fills this in. Copied as text, it is not an address.", fix,
                        (cm, f"{n}:"))
            self.data[n] = v
            return CARRIED, "An environment variable in the ConfigMap.", None, (cm, f"{n}:")

        if g == "Resources":
            fix = {"ScanQueue": "scan-queue", "FailedImportTopic": "alert-topic"}.get(n)
            if fix in self.fixes:
                self.resources.append((n, v))
                return (CARRIED, "Created by Terraform; the pod role may use it.", fix,
                        (tf, "aws_sqs_queue" if "SQS" in v else "aws_sns_topic"))
            return PERSON, "Beanstalk creates this. Someone must say who creates it now.", fix, None

        if g in ("commands", "container_commands"):
            folder, zone = MKDIR.match(v), TIME_ZONE.match(v)
            if folder:
                fix = {"/var/lending/previews": "preview-folder",
                       "/var/lending/rates-archive": "archive-folder"}.get(folder[1])
                if fix in self.fixes:
                    self.mounts.append(folder[1])
                    return (CARRIED, "An empty folder mounted into the pod. It is lost with the pod.", fix,
                            (dep, f"mountPath: {folder[1]}"))
                return NONE, "A container runs no setup commands, so the folder is not there.", fix, None
            if zone:
                if "time-zone" in self.fixes:
                    self.data["TZ"] = zone[1]
                    return CARRIED, "The time zone is set by a TZ variable.", "time-zone", (cm, "TZ:")
                return NONE, "A container starts on UTC and runs no setup commands.", "time-zone", None
            if v.startswith("chown "):
                if "/var/lending/previews" in v and "preview-folder" not in self.fixes:
                    return NONE, "There is no mounted folder to own yet.", None, None
                return CHANGED, "The pod's file group owns mounted folders.", None, (dep, "fsGroup:")
            return PERSON, "A setup command the translation does not understand.", None, None

        if g == "files":
            if n == "/etc/cron.d/rate-import" and CRON.match(v):
                if "nightly-job" in self.fixes:
                    self.cron = CRON.match(v).groups()
                    return CARRIED, "A CronJob sends the same request.", "nightly-job", (
                        "k8s/cronjob.yaml", "schedule:")
                return NONE, "A container has no cron, so nothing starts the job.", "nightly-job", None
            return PERSON, "A file written onto the instance.", None, None

        if g == "nginx":
            if n == "client_max_body_size":
                if "upload-limit" in self.fixes:
                    self.annotations["nginx.org/client-max-body-size"] = v
                    return CARRIED, "An annotation on the Ingress.", "upload-limit", (
                        ing, "client-max-body-size")
                return NONE, "Beanstalk's proxy file is not read on EKS. nginx allows 1 MB.", \
                    "upload-limit", None
            if n == "add_header":
                if "frame-header" in self.fixes:
                    self.annotations["nginx.org/server-snippets"] = f"add_header {v};\n"
                    return (CARRIED, "An Ingress snippet. The controller must allow snippets.",
                            "frame-header", (ing, "add_header"))
                return NONE, "Beanstalk's proxy file is not read on EKS.", "frame-header", None
            return PERSON, "A proxy directive the translation does not understand.", None, None

        if g == RDS:
            if n in ("DBUser", "DBPassword"):
                if n == "DBPassword":
                    self.secret_env.append("RDS_PASSWORD")
                if "database" in self.fixes:
                    if n == "DBUser":
                        self.data.update(RDS_HOSTNAME=DB_HOST, RDS_PORT="1433", RDS_USERNAME=v)
                        return (CARRIED, "Handed over as RDS_USERNAME, with host and port.", "database",
                                (cm, "RDS_USERNAME:"))
                    return (CARRIED, "Read from Secrets Manager into RDS_PASSWORD.", "database",
                            (dep, "name: RDS_PASSWORD"))
                if n == "DBPassword":
                    return (PERSON, "Referenced in Secrets Manager, but nothing hands it to the program.",
                            "database", (tf, "aws_secretsmanager_secret"))
                return NONE, "Beanstalk sets RDS_ variables itself. EKS does not.", "database", None
            return PERSON, "The database must live outside the environment before the move.", None, None

        table = {
            ("aws:autoscaling:launchconfiguration", "InstanceType"):
                (CHANGED, "Instance size becomes the CPU and memory one pod asks for.", (dep, "cpu:")),
            ("aws:autoscaling:launchconfiguration", "IamInstanceProfile"):
                (CHANGED, "One role for this service's pods, not one for the machine.",
                 (tf, '"aws_iam_role"')),
            ("aws:autoscaling:asg", "MinSize"): (CARRIED, "Fewest pods.", (hpa, "minReplicas:")),
            ("aws:autoscaling:asg", "MaxSize"): (CARRIED, "Most pods.", (hpa, "maxReplicas:")),
            ("aws:autoscaling:trigger", "MeasureName"): (CARRIED, "Scales on CPU.", (hpa, "name: cpu")),
            ("aws:autoscaling:trigger", "Unit"): (CARRIED, "A percentage.", (hpa, "type: Utilization")),
            ("aws:autoscaling:trigger", "UpperThreshold"):
                (CHANGED, "Percent of what a pod asks for, not of a machine.", (hpa, "averageUtilization:")),
            ("aws:autoscaling:trigger", "LowerThreshold"):
                (NONE, "The autoscaler has one target and no lower bound.", None),
            ("aws:elasticbeanstalk:environment", "EnvironmentType"):
                (CHANGED, "An Ingress in front of a Service.", (ing, "kind: Ingress")),
            ("aws:elasticbeanstalk:environment", "LoadBalancerType"):
                (CHANGED, "An NGINX Ingress replaces the load balancer's rules.", (ing, "ingressClassName:")),
            ("aws:elasticbeanstalk:environment", "ServiceRole"):
                (NONE, "Beanstalk's own role. Nothing on EKS needs it.", None),
            ("aws:elasticbeanstalk:environment:process:default", "HealthCheckPath"):
                (CARRIED, "The readiness probe's path.", (dep, "path:")),
            ("aws:elasticbeanstalk:environment:process:default", "MatcherHTTPCode"):
                (CHANGED, "A probe accepts any code from 200 to 399.", (dep, "readinessProbe:")),
            ("aws:elasticbeanstalk:environment:process:default", "Port"):
                (CHANGED, "The Service listens here and sends to port 8080.", (svc, "port: 80")),
            ("aws:elasticbeanstalk:environment:process:default", "Protocol"):
                (CHANGED, "Plain HTTP to the pod.", (svc, "protocol: TCP")),
            ("aws:elasticbeanstalk:command", "DeploymentPolicy"):
                (CHANGED, "A rolling update.", (dep, "type: RollingUpdate")),
            ("aws:elasticbeanstalk:command", "BatchSize"):
                (CHANGED, "Share of pods replaced at once.", (dep, "maxUnavailable:")),
            ("aws:elasticbeanstalk:command", "BatchSizeType"):
                (CHANGED, "Written as a percentage.", (dep, "maxUnavailable:")),
            ("aws:elbv2:listener:443", "Protocol"):
                (PERSON, "HTTPS needs a certificate the cluster can read.", None),
            ("aws:elbv2:listener:443", "SSLCertificateArns"):
                (PERSON, "An Ingress here cannot use a certificate by its AWS name.", None),
            ("aws:ec2:vpc", "VPCId"): (PERSON, "Which cluster, in which network?", None),
            ("aws:ec2:vpc", "Subnets"): (PERSON, "Decided by the cluster's node groups.", None),
            ("aws:elasticbeanstalk:healthreporting:system", "SystemType"):
                (NONE, "Beanstalk's health dashboard. Monitoring has to be set up.", None),
            ("aws:elasticbeanstalk:managedactions", "ManagedActionsEnabled"):
                (NONE, "Beanstalk patched the platform. Nodes and images need their own plan.", None),
            ("aws:elasticbeanstalk:managedactions", "PreferredStartTime"):
                (NONE, "The patch window goes with it.", None),
            ("aws:elasticbeanstalk:cloudwatch:logs", "StreamLogs"):
                (PERSON, "The cluster needs a log agent.", None),
            ("aws:elasticbeanstalk:cloudwatch:logs", "RetentionInDays"):
                (PERSON, "Set on the log group by whoever runs logging.", None),
            ("aws:elasticbeanstalk:sns:topics", "Notification Endpoint"):
                (NONE, "Beanstalk's event mail. Alerts have to be set up.", None),
            ("Platform", "PlatformArn"):
                (CHANGED, "A .NET container image replaces the platform.", (dep, "image:")),
        }
        status, note, where = table.get((g, n), (PERSON, "Not known to this tool.", None))
        return status, note, None, where


def translate(config, service, fixes):
    build = Builder(config, service, fixes)
    decided = [(s, build.decide(s)) for s in config.settings]
    files = render(build)
    rows = []
    for number, (s, (status, note, fix, where)) in enumerate(decided):
        became = None
        if where and where[0] in files:
            lines = files[where[0]].splitlines()
            hit = next((i for i, line in enumerate(lines) if where[1] in line), None)
            if hit is not None:
                became = {"file": where[0], "line": hit + 1, "text": lines[hit].strip()}
        rows.append({
            "id": f"r{number}", "group": s.group, "name": s.name,
            "value": MASK if s.secret else config.masked(s.value),
            "source": {"file": s.file, "line": s.line, "text": config.masked(s.text)},
            "also": [{**a, "text": config.masked(a["text"])} for a in s.also],
            "status": status, "note": note, "fix": fix, "became": became,
        })
    return Translation(rows, files)


def render(b):
    config, service = b.config, b.service

    def value(group, name, default):
        found = config.find(group, name)
        return found.value if found else default

    asg, trigger, command = ("aws:autoscaling:asg", "aws:autoscaling:trigger",
                             "aws:elasticbeanstalk:command")
    process = "aws:elasticbeanstalk:environment:process:default"
    cpu, memory = SIZES.get(value("aws:autoscaling:launchconfiguration", "InstanceType", ""), SIZES["t3.small"])
    image = f"{ACCOUNT}.dkr.ecr.{REGION}.amazonaws.com/{service}:1.0.0"

    secret_volume = {"name": "secrets", "csi": {
        "driver": "secrets-store.csi.k8s.io", "readOnly": True,
        "volumeAttributes": {"secretProviderClass": service}}}
    mounts = [{"name": "secrets", "mountPath": "/mnt/secrets", "readOnly": True}]
    volumes = [secret_volume]
    for number, path in enumerate(b.mounts):
        mounts.append({"name": f"folder-{number}", "mountPath": path})
        volumes.append({"name": f"folder-{number}", "emptyDir": {}})
    # The RDS password is only handed to the program once a person has moved the database.
    handed = [n for n in b.secret_env if n != "RDS_PASSWORD" or "database" in b.fixes]
    env = [{"name": "ASPNETCORE_HTTP_PORTS", "value": str(APP_PORT)}]
    env += [{"name": n, "valueFrom": {"secretKeyRef": {"name": f"{service}-secrets", "key": n}}}
            for n in handed]

    container = {
        "name": service, "image": image, "args": [service],
        "ports": [{"containerPort": APP_PORT}],
        "envFrom": [{"configMapRef": {"name": service}}], "env": env,
        "resources": {"requests": {"cpu": cpu, "memory": memory}, "limits": {"memory": memory}},
        "readinessProbe": {"httpGet": {"path": value(process, "HealthCheckPath", "/"), "port": APP_PORT},
                           "periodSeconds": 15},
        "volumeMounts": mounts,
    }
    deployment = {
        "apiVersion": "apps/v1", "kind": "Deployment", "metadata": _meta(service),
        "spec": {
            "selector": {"matchLabels": {"app": service}},
            "strategy": {"type": "RollingUpdate", "rollingUpdate": {
                "maxUnavailable": f"{value(command, 'BatchSize', '25')}%", "maxSurge": 1}},
            "template": {"metadata": {"labels": {"app": service}}, "spec": {
                "serviceAccountName": service,
                "securityContext": {"runAsNonRoot": True, "fsGroup": 1654},
                "containers": [container], "volumes": volumes}},
        },
    }
    secrets = [{"objectName": secret_id(service, n), "objectType": "secretsmanager", "objectAlias": n}
               for n in b.secret_env]
    provider = {
        "apiVersion": "secrets-store.csi.x-k8s.io/v1", "kind": "SecretProviderClass",
        "metadata": _meta(service),
        "spec": {"provider": "aws",
                 "parameters": {"usePodIdentity": "true", "objects": yaml.safe_dump(secrets, sort_keys=False)},
                 "secretObjects": [{"secretName": f"{service}-secrets", "type": "Opaque",
                                    "data": [{"objectName": n, "key": n} for n in b.secret_env]}]},
    }
    metadata = _meta(service)
    if b.annotations:
        metadata["annotations"] = b.annotations
    ingress = {
        "apiVersion": "networking.k8s.io/v1", "kind": "Ingress", "metadata": metadata,
        "spec": {"ingressClassName": "nginx", "rules": [{"host": f"{service}.internal.example.com", "http": {
            "paths": [{"path": "/", "pathType": "Prefix", "backend": {
                "service": {"name": service, "port": {"number": 80}}}}]}}]},
    }
    files = {
        "k8s/serviceaccount.yaml": _dump(
            {"apiVersion": "v1", "kind": "ServiceAccount", "metadata": _meta(service)}),
        "k8s/configmap.yaml": _dump(
            {"apiVersion": "v1", "kind": "ConfigMap", "metadata": _meta(service), "data": b.data}),
        "k8s/secretproviderclass.yaml": _dump(provider),
        "k8s/deployment.yaml": _dump(deployment),
        "k8s/service.yaml": _dump({
            "apiVersion": "v1", "kind": "Service", "metadata": _meta(service),
            "spec": {"selector": {"app": service},
                     "ports": [{"port": 80, "targetPort": APP_PORT, "protocol": "TCP"}]}}),
        "k8s/ingress.yaml": _dump(ingress),
        "k8s/hpa.yaml": _dump({
            "apiVersion": "autoscaling/v2", "kind": "HorizontalPodAutoscaler", "metadata": _meta(service),
            "spec": {"scaleTargetRef": {"apiVersion": "apps/v1", "kind": "Deployment", "name": service},
                     "minReplicas": int(value(asg, "MinSize", "1")),
                     "maxReplicas": int(value(asg, "MaxSize", "1")),
                     "metrics": [{"type": "Resource", "resource": {"name": "cpu", "target": {
                         "type": "Utilization",
                         "averageUtilization": int(value(trigger, "UpperThreshold", "70"))}}}]}}),
    }
    if b.cron:
        schedule, path = b.cron
        files["k8s/cronjob.yaml"] = _dump({
            "apiVersion": "batch/v1", "kind": "CronJob", "metadata": _meta(service),
            "spec": {"schedule": schedule, "timeZone": "Etc/UTC", "concurrencyPolicy": "Forbid",
                     "jobTemplate": {"spec": {"template": {"spec": {
                         "restartPolicy": "OnFailure",
                         "containers": [{"name": "send", "image": "curlimages/curl:8.11.1",
                                         "args": ["-s", "-X", "POST", f"http://{service}{path}"]}]}}}}}})
    files["infra/main.tf"] = terraform(b)
    files["azure-pipelines.yml"] = pipeline(b)
    return files


def terraform(b):
    service = b.service
    secret = secret_id(service, b.secret_env[0]) if b.secret_env else None
    extra, statements = [], []
    if secret:
        statements.append('''  statement {
    actions   = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"]
    resources = [data.aws_secretsmanager_secret.app.arn]
  }''')
        extra.append(f'''# A person puts the value into this secret once. No file holds it.
data "aws_secretsmanager_secret" "app" {{
  name = {json.dumps(secret)}
}}''')
    for _, kind in b.resources:
        queue = "SQS" in kind
        resource, action = ("aws_sqs_queue", "sqs:SendMessage") if queue else ("aws_sns_topic", "sns:Publish")
        name = f"{service}-scan" if queue else f"{service}-failed"
        extra.append(f'resource "{resource}" "app" {{\n  name = "{name}"\n}}')
        statements.append(f'  statement {{\n    actions   = ["{action}"]\n'
                          f'    resources = [{resource}.app.arn]\n  }}')
    head = '''terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

variable "cluster_name" {
  type = string
}'''
    role = f'''data "aws_iam_policy_document" "trust" {{
  statement {{
    actions = ["sts:AssumeRole", "sts:TagSession"]
    principals {{
      type        = "Service"
      identifiers = ["pods.eks.amazonaws.com"]
    }}
  }}
}}

resource "aws_iam_role" "app" {{
  name               = "{service}-pod"
  assume_role_policy = data.aws_iam_policy_document.trust.json
}}'''
    policy = f'''data "aws_iam_policy_document" "app" {{
{chr(10).join(statements)}
}}

resource "aws_iam_role_policy" "app" {{
  name   = "{service}"
  role   = aws_iam_role.app.id
  policy = data.aws_iam_policy_document.app.json
}}

resource "aws_eks_pod_identity_association" "app" {{
  cluster_name    = var.cluster_name
  namespace       = "default"
  service_account = "{service}"
  role_arn        = aws_iam_role.app.arn
}}'''
    return "\n\n".join([head, *extra, role, policy]) + "\n"


def pipeline(b):
    service = b.service
    flags = "".join(f" --fix {f}" for f in sorted(b.fixes))
    return f'''trigger:
  branches:
    include: [main]

pool:
  vmImage: ubuntu-latest

stages:
  - stage: Check
    jobs:
      - job: move_check
        steps:
          # Exit 1 stops the pipeline: at least one request is answered differently.
          # movecheckImage: this tool's image, pushed to your registry.
          - script: docker run --rm $(movecheckImage) python -m movecheck check {service}{flags}
            displayName: Compare the Beanstalk and Kubernetes behavior
  - stage: Infrastructure
    dependsOn: Check
    jobs:
      - job: terraform
        steps:
          # AWS Toolkit for Azure DevOps. The agent needs terraform and kubectl.
          - task: AWSShellScript@1
            displayName: Create the role and resources
            inputs:
              awsCredentials: $(awsServiceConnection)
              regionName: {REGION}
              scriptType: inline
              inlineScript: |
                terraform -chdir=infra init
                terraform -chdir=infra validate
                terraform -chdir=infra plan -var cluster_name=$(clusterName) -out plan.out
                terraform -chdir=infra apply plan.out
  - stage: Deploy
    dependsOn: Infrastructure
    jobs:
      - deployment: apply
        # Add an approval on this environment to hold the release for a person.
        environment: {service}-production
        strategy:
          runOnce:
            deploy:
              steps:
                - checkout: self
                - task: AWSShellScript@1
                  displayName: Apply the manifests
                  inputs:
                    awsCredentials: $(awsServiceConnection)
                    regionName: {REGION}
                    scriptType: inline
                    inlineScript: |
                      aws eks update-kubeconfig --name $(clusterName)
                      kubectl apply -f k8s/
'''
