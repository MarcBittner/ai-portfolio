"""Read the three files once and answer the questions that several checks ask."""

import re

from . import net
from .parse import InputError, Map, Terraform, load_task, load_yaml, nested, unquote_json

WORKLOADS = ("Deployment", "StatefulSet", "DaemonSet")


def cite(file, line):
    return {"file": file, "line": line}


class Context:
    def __init__(self, task_text, tf_text, k8s_text, workload=None):
        self.task = load_task(task_text)
        self.tf = Terraform(tf_text)
        self.docs = load_yaml(k8s_text)
        self._read_task()
        self._read_service()
        self._read_workload(workload)
        self._read_cluster()

    # Fargate side
    def _read_task(self):
        cs = self.task["containerDefinitions"]
        self.ecs_containers = cs
        self.ecs_main = next((c for c in cs if c.get("essential", True) and c.get("portMappings")), cs[0])
        ports = self.ecs_main.get("portMappings") or []
        self.port = ports[0].get("containerPort") if ports else None
        self.family = str(self.task.get("family") or self.ecs_main.get("name"))

    def _read_service(self):
        services = self.tf.all("aws_ecs_service")
        named = [s for s in services if self.tf.value(s.get("name")) == self.family]
        self.service = (named or services or [None])[0]
        n = nested(self.service, "network_configuration") if self.service else None
        self.task_sgs = net.group_names(self.tf, n.get("security_groups")) if n else None
        self.task_cidrs = net.subnet_cidrs(self.tf, n.get("subnets")) if n else []

    # EKS side
    def _read_workload(self, wanted):
        found = [d for d in self.docs if d.get("kind") in WORKLOADS and isinstance(d.get("spec"), Map)]
        self.workloads = [str((d.get("metadata") or {}).get("name")) for d in found]
        if not found:
            raise InputError("manifests.yaml: no Deployment, StatefulSet or DaemonSet was found.")
        names = [wanted] if wanted else [self.family, str(self.ecs_main.get("name"))]
        self.workload = next((d for d, n in zip(found, self.workloads, strict=True) if n in names), found[0])
        self.workload_name = str((self.workload.get("metadata") or {}).get("name"))
        self.namespace = (self.workload.get("metadata") or {}).get("namespace", "default")
        template = self.workload["spec"].get("template") or {}
        self.pod = template.get("spec")
        self.labels = (template.get("metadata") or {}).get("labels") or {}
        if not isinstance(self.pod, Map) or not isinstance(self.pod.get("containers"), list) or not self.pod["containers"]:
            raise InputError(f"manifests.yaml: {self.workload_name} has no pod template with containers.")
        self.containers = self.pod["containers"] + (self.pod.get("initContainers") or [])
        name = self.ecs_main.get("name")
        self.main = next((c for c in self.pod["containers"] if c.get("name") == name), self.pod["containers"][0])
        sa = self.pod.get("serviceAccountName", "default")
        self.sa_name = sa
        self.sa = next(
            (d for d in self.docs if d.get("kind") == "ServiceAccount" and (d.get("metadata") or {}).get("name") == sa
             and (d.get("metadata") or {}).get("namespace", "default") == self.namespace), None)
        self.policies = net.Policies(self.docs, self.namespace, self.labels)
        self.host_network = self.pod.get("hostNetwork") is True

    def _read_cluster(self):
        tf = self.tf
        self.cluster = (tf.all("aws_eks_cluster") or [None])[0]
        self.node_group = (tf.all("aws_eks_node_group") or [None])[0]
        ref = nested(self.node_group, "launch_template") if self.node_group else None
        self.launch_template = tf.ref(ref.get("id") or ref.get("name"))[0] if ref else None
        lt = self.launch_template
        self.node_sgs = net.group_names(tf, lt.get("vpc_security_group_ids")) if lt else None
        self.node_cidrs = net.subnet_cidrs(tf, self.node_group.get("subnet_ids")) if self.node_group else []
        self.cni = next((a for a in tf.all("aws_eks_addon") if tf.value(a.get("addon_name")) == "vpc-cni"), None)
        config = unquote_json(self.cni.get("configuration_values")) if self.cni else None
        self.cni_config = config or {}
        env = self.cni_config.get("env") or {}
        self.pod_eni = str(env.get("ENABLE_POD_ENI", "")).lower() == "true"
        self.other_engine = next(
            (d for d in self.docs if d.get("kind") == "DaemonSet"
             and re.match(r"(calico-node|cilium)$", str((d.get("metadata") or {}).get("name")))), None)
        self.enforced = (str(self.cni_config.get("enableNetworkPolicy", "")).lower() == "true"
                         or self.other_engine is not None) and not self.host_network
        self._read_pod_groups()
        vpc = [tf.value(v.get("cidr_block")) for v in tf.all("aws_vpc")]
        self.vpc_cidrs = [c for c in vpc if net.network(c)] or ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"]
        self.nat = (tf.all("aws_nat_gateway") or [None])[0]

    def _read_pod_groups(self):
        """Security groups for pods: which of the task's groups follow the pod, if any."""
        self.sgp, self.sgp_unresolved, self.small_nodes = None, False, []
        for b in self.tf.all("kubernetes_manifest"):
            m = b.get("manifest")
            if not isinstance(m, dict) or m.get("kind") != "SecurityGroupPolicy":
                continue
            spec = m.get("spec") or {}
            if (m.get("metadata") or {}).get("namespace", "default") == self.namespace and net.selects(
                    spec.get("podSelector") or {}, self.labels):
                self.sgp = (b, net.group_names(self.tf, (spec.get("securityGroups") or {}).get("groupIds")))
        for d in self.docs:
            if d.get("kind") == "SecurityGroupPolicy" and net.selects(
                    (d.get("spec") or {}).get("podSelector") or {}, self.labels):
                self.sgp_unresolved = True
        if self.node_group:
            self.small_nodes = [t for t in self.tf.values(self.node_group.get("instance_types"))
                                if re.match(r"t\d", str(t))]
        works = self.sgp and self.sgp[1] and self.pod_eni and not self.small_nodes and not self.host_network
        self.pod_sgs = self.sgp[1] if works else self.node_sgs
        self.own_groups = bool(works)

    # Shared answers
    def databases(self):
        out = []
        for d in self.tf.all("aws_rds_cluster", "aws_db_instance"):
            group = self.tf.ref(d.get("db_subnet_group_name"))[0]
            default = 3306 if "mysql" in str(d.get("engine")) else 5432
            out.append({
                "block": d,
                "port": net._number(self.tf.value(d.get("port")), default),
                "sgs": net.group_names(self.tf, d.get("vpc_security_group_ids")),
                "cidrs": net.subnet_cidrs(self.tf, group.get("subnet_ids")) if group is not None else [],
            })
        return out

    def endpoint(self, service):
        for e in self.tf.all("aws_vpc_endpoint"):
            if str(self.tf.value(e.get("service_name"))).endswith("." + service):
                return e
        return None

    def region(self):
        for e in self.tf.all("aws_vpc_endpoint"):
            m = re.match(r"com\.amazonaws\.([\w-]+)\.", str(self.tf.value(e.get("service_name"))))
            if m:
                return m[1]
        return "us-gov-west-1"

    def load_balancer(self):
        """(lb block, sg names, subnet cidrs) of the balancer the task's groups admit."""
        admitted = {g for n in self.task_sgs or [] for r in net.sg_rules(self.tf, n, "ingress") for g in r.groups}
        for lb in self.tf.all("aws_lb", "aws_alb"):
            sgs = net.group_names(self.tf, lb.get("security_groups")) or []
            if admitted & set(sgs):
                return lb, sgs, net.subnet_cidrs(self.tf, lb.get("subnets"))
        return None

    def probes(self):
        out = []
        for c in self.containers:
            for key in ("startupProbe", "readinessProbe", "livenessProbe"):
                p = c.get(key)
                if isinstance(p, Map):
                    kind = next((k for k in ("httpGet", "tcpSocket", "grpc", "exec") if k in p), None)
                    out.append((c, key, kind, p))
        return out

    def role_name(self):
        """The IAM role the pod is bound to: (name, arn, how, cites)."""
        notes = (self.sa.get("metadata") or {}).get("annotations") if self.sa else None
        arn = (notes or {}).get("eks.amazonaws.com/role-arn")
        if arn:
            at = cite("k8s", notes.line_of("eks.amazonaws.com/role-arn"))
            return str(arn).rsplit("/", 1)[-1], arn, "irsa", at
        for a in self.tf.all("aws_eks_pod_identity_association"):
            if self.tf.value(a.get("service_account")) == self.sa_name and self.tf.value(a.get("namespace")) == self.namespace:
                role, _ = self.tf.ref(a.get("role_arn"))
                name = self.tf.value(role.get("name")) if role is not None else str(a.get("role_arn")).rsplit("/", 1)[-1]
                return name, None, "pod identity", cite("tf", a.line)
        return None, None, None, None

    def role_block(self, name):
        return next((r for r in self.tf.all("aws_iam_role") if self.tf.value(r.get("name")) == name), None)

    def execution_role(self):
        return self.role_block(str(self.task.get("executionRoleArn")).rsplit("/", 1)[-1])

    def others_with_role(self, role):
        """Other service accounts that pod identity associations give the same role."""
        return sorted({f"{self.tf.value(a.get('namespace'))}:{self.tf.value(a.get('service_account'))}"
                       for a in self.tf.all("aws_eks_pod_identity_association") if self.tf.ref(a.get("role_arn"))[0] is role}
                      - {f"{self.namespace}:{self.sa_name}"})

    def mounts_secrets(self):
        return next((v for v in self.pod.get("volumes") or []
                     if (v.get("csi") or {}).get("driver") == "secrets-store.csi.k8s.io"), None)

    def reads_secrets(self, role):
        """May this role read Secrets Manager? None when one of its policies is not in the file."""
        if role is None:
            return None
        texts = [key for key, label in self.role_policies(role).items() if label.startswith("inline ")]
        hidden = False
        for a in self.tf.all("aws_iam_role_policy_attachment"):
            if self.tf.ref(a.get("role"))[0] is role:
                target = self.tf.ref(a.get("policy_arn"))[0]
                texts.append(str(target.get("policy")) if target is not None else "")
                hidden = hidden or target is None
        hidden = hidden or bool(role.get("managed_policy_arns")) or any('"Action"' not in t and "Action" not in t for t in texts if t)
        if any(re.search(r"secretsmanager:(\*|Get\*|GetSecret\*|GetSecretValue)|Action\W+\*", t) for t in texts):
            return True
        return None if hidden else False

    def role_policies(self, role):
        """Policies of a role in the file, {what it is: how to call it}. Inline ones are compared by their text."""
        out = {}
        for a in self.tf.all("aws_iam_role_policy_attachment"):
            if role is not None and self.tf.ref(a.get("role"))[0] is role:
                target = self.tf.ref(a.get("policy_arn"))[0]
                name = str(self.tf.value(target.get("name"))) if target is not None else str(a["policy_arn"]).rsplit("/", 1)[-1]
                out[name] = name
        for p in self.tf.all("aws_iam_role_policy"):
            if role is not None and self.tf.ref(p.get("role"))[0] is role:
                out[re.sub(r"\s+", "", str(p.get("policy")))] = f"inline {p.name}"
        for arn in (role.get("managed_policy_arns") or []) if role is not None else []:
            target = self.tf.ref(arn)[0]
            name = str(self.tf.value(target.get("name")) if target is not None else arn).rsplit("/", 1)[-1]
            out[name] = name
        for p in (role.get("inline_policy") or []) if role is not None else []:
            if isinstance(p, dict):
                out[re.sub(r"\s+", "", str(p.get("policy")))] = f"inline {self.tf.value(p.get('name'))}"
        return out

    def image_digest(self, image):
        m = re.search(r"@(sha256:[0-9a-f]{64})$", str(image or ""))
        return m[1] if m else None
