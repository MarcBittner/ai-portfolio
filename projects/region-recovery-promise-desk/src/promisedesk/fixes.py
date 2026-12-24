"""Changes that would close a gap. Each one exists twice: as an effect on the facts, which the planner uses to
compare hundreds of combinations, and as text written into the reader's own files. Reading the changed files
again must give the facts that were predicted.
"""

import copy
import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from . import judge, kube
from .errors import ReadError
from .judge import STORE_HOST, Facts, Store
from .terraform import Resource, blocks, first
from .verdict import Result


@dataclass
class Fix:
    id: str
    group: str  # of the fixes in one group at most one is taken
    title: str
    days: float
    usd: float
    effect: Callable[[Facts], None] = field(repr=False)
    write: Callable[["Patch"], None] = field(repr=False)
    by_hand: str = ""


def applied(facts: Facts, fixes: list[Fix]) -> Facts:
    changed = copy.copy(facts)
    for name in ("stores", "secrets", "images", "certificates", "conditions", "why"):
        setattr(changed, name, dict(getattr(facts, name)))
    changed.edits = set(facts.edits)
    for fix in fixes:
        fix.effect(changed)
    return changed


class Patch:
    """Collects insertions against the original line numbers, then writes them from the bottom up."""

    def __init__(self, result: Result, manifests: str, recovery: str):
        self.tf, self.given = result.estate, result.settings
        self.manifests, self.recovery = manifests, recovery
        self.inserts: list[tuple[int, str]] = []
        self.swaps: dict[int, str] = {}
        self.added: list[str] = []
        self.names = set(result.estate.addresses)
        self.made: dict[str, str] = {}

    def before_end(self, line: int, text: str) -> None:
        """Puts text in front of the closing brace on this line."""
        self.inserts.append((line, text))

    def name(self, kind: str, wanted: str) -> str:
        wanted = re.sub(r"\W", "_", wanted)
        name, number = wanted, 2
        while f"{kind}.{name}" in self.names:
            name, number = f"{wanted}_{number}", number + 1
        self.names.add(f"{kind}.{name}")
        return name

    def add(self, kind: str, wanted: str, body: str, provider: bool = True) -> str:
        name = self.name(kind, wanted)
        head = f"  provider = aws.{self.provider()}\n" if provider else ""
        self.added.append(f'resource "{kind}" "{name}" {{\n{head}{body.strip(chr(10))}\n}}\n')
        return f"{kind}.{name}"

    def provider(self) -> str:
        away = self.given.recovery_region
        known = next((alias for alias, region in self.tf.providers.items() if alias and region == away), None)
        if known:
            return known
        if "provider" not in self.made:
            alias = "recovery" if "recovery" not in self.tf.providers else "recovery_region"
            self.made["provider"] = alias
            self.added.append(f'provider "aws" {{\n  alias  = "{alias}"\n  region = "{away}"\n}}\n')
        return self.made["provider"]

    def key(self) -> str:
        away = self.given.recovery_region
        for kind in ("aws_kms_key", "aws_kms_replica_key"):
            for resource in self.tf.of(kind):
                if resource.region == away and "count" not in resource.body and "for_each" not in resource.body:
                    return f"{resource.address}.arn"
        if "key" not in self.made:
            text = '  description         = "Data at rest, recovery region"\n  enable_key_rotation = true'
            self.made["key"] = self.add("aws_kms_key", "recovery", text) + ".arn"
        return self.made["key"]

    def subnets(self) -> str:
        away = self.given.recovery_region
        found = [r for r in self.tf.of("aws_subnet") if r.region == away and r.sure]
        if found:
            many = [r for r in found if "count" in r.body]
            return f"{many[0].address}[*].id" if many else f"[{', '.join(f'{r.address}.id' for r in found)}]"
        if "subnets" not in self.made:
            vpc = self.add("aws_vpc", "recovery", '  cidr_block = "10.250.0.0/16"')
            body = f"""  count             = 2
  vpc_id            = {vpc}.id
  cidr_block        = cidrsubnet({vpc}.cidr_block, 4, count.index)
  availability_zone = "{away}${{element(["a", "b"], count.index)}}\""""
            self.made["subnets"] = self.add("aws_subnet", "recovery", body) + "[*].id"
        return self.made["subnets"]

    def subnet_group(self) -> str:
        away = self.given.recovery_region
        for resource in self.tf.of("aws_db_subnet_group"):
            if resource.region == away and "count" not in resource.body and "for_each" not in resource.body:
                return f"{resource.address}.name"
        if "group" not in self.made:
            body = f'  name       = "recovery"\n  subnet_ids = {self.subnets()}'
            self.made["group"] = self.add("aws_db_subnet_group", "recovery", body) + ".name"
        return self.made["group"]

    def plan_older_copy(self, name: str) -> None:
        """Says in recovery.yaml that the one-time copy of older data is planned. Only a person may write done."""
        if name in self.given.copied_older_data or f"older {name}" in self.made:
            return
        self.made[f"older {name}"] = name
        lines = self.recovery.rstrip("\n").split("\n")
        at = next((i for i, text in enumerate(lines) if re.match(r"copied_older_data\s*:", text)), None)
        if at is None:
            lines += ["", "copied_older_data:"]
            at = len(lines) - 1
        elif lines[at].partition(":")[2].split("#")[0].strip():
            known = [f"  {json_key(k)}: {v}" for k, v in self.given.copied_older_data.items()]
            lines[at : at + 1] = ["copied_older_data:", *known]
        lines.insert(at + 1, f"  {json_key(name)}: planned")
        self.recovery = "\n".join(lines) + "\n"

    def terraform(self) -> str:
        lines = self.tf.text.rstrip("\n").split("\n")
        for number, text in self.swaps.items():
            lines[number - 1] = text
        for number, text in sorted(self.inserts, key=lambda i: i[0], reverse=True):
            closing = lines[number - 1]
            if closing.strip().startswith("}"):
                lines[number - 1 : number - 1] = text.strip("\n").split("\n")
            else:
                body, _, _ = closing.rpartition("}")
                lines[number - 1 : number] = [body.rstrip(), *text.strip("\n").split("\n"), "}"]
        text = "\n".join(lines) + "\n"
        return text + "".join(f"\n{block}" for block in self.added)


def json_key(name: str) -> str:
    return name if re.fullmatch(r"[A-Za-z][\w./-]*", name) else f'"{name}"'


def code(value: object) -> str:
    """An attribute as it was read, back as Terraform text."""
    if isinstance(value, str):
        whole = re.fullmatch(r"\$\{(.*)\}", value, re.DOTALL)
        return whole.group(1) if whole and "${" not in whole.group(1) else f'"{value}"'
    if isinstance(value, list):
        return f"[{', '.join(code(v) for v in value)}]"
    return str(value).lower() if isinstance(value, bool) else str(value)


def options(result: Result, manifests: str) -> list[Fix]:
    """Every ready-made change these files have room for. A gap without one is left for a person."""
    maker = _Maker(result, manifests)
    found: list[Fix] = []
    for store in result.facts.stores.values():
        if store.resource and store.state != "safe" and store.kind == "database":
            found += maker.database(store)
        elif store.resource and store.kind == "bucket" and store.state in ("lost", "unknown"):
            found += maker.bucket(store.resource, store.name)
    found += maker.state() + maker.secrets() + maker.images() + maker.manifests_fix()
    found += maker.cluster() + maker.certificate()
    return found


class _Maker:
    def __init__(self, result: Result, manifests: str):
        self.result, self.tf, self.facts, self.given = result, result.estate, result.facts, result.settings
        self.manifests = manifests
        self.home, self.away = self.given.lost_region, self.given.recovery_region

    def fix(self, id: str, kind: str, title: str, effect, write, usd: float = 0, group: str = "", hand: str = "") -> Fix:
        cost = self.given.fix(kind)
        return Fix(id, group or id, title, cost.days, round(cost.usd_per_month + usd), effect, write, hand)

    # ------------------------------------------------------------ databases

    def database(self, store: Store) -> list[Fix]:
        source, name, group = store.resource, store.name, f"store {store.name}"
        known = self.given.store(name)
        copies = known.size_gb * self.given.prices.backup_usd_per_gb_month
        keeps = self.tf.literal(source.body.get("backup_retention_period", 0))
        encrypted = self.tf.literal(source.body.get("storage_encrypted", False))
        found = []

        def becomes(method: str, loss: int):
            def effect(facts: Facts) -> None:
                facts.stores[name] = replace(store, state="copied", method=method, loss=loss, condition="")

            return effect

        tagged = self._tag(store)
        if tagged and store.state != "copied":
            line, text, loss = tagged

            def write_tag(patch: Patch) -> None:
                if line in (source.line, source.end):
                    patch.before_end(source.end, text)
                else:
                    patch.swaps[line] = text

            title = f"Tag {name}, so the backup plan copies it out"
            found.append(
                self.fix(f"tag-{name}", "backup_tag", title, becomes("backup", loss), write_tag, copies, group)
            )
        if not keeps or encrypted is None:
            return found

        def key_line(patch: Patch) -> str:
            return f"  kms_key_id = {patch.key()}\n" if encrypted else ""

        if store.method not in ("logs", "replica"):

            def write_logs(patch: Patch) -> None:
                body = f"  source_db_instance_arn = {source.address}.arn\n{key_line(patch)}  retention_period = 14"
                patch.add("aws_db_instance_automated_backups_replication", source.name, body)

            title = f"Copy the snapshots and logs of {name} to {self.away}"
            effect = becomes("logs", self.given.minutes("log_copy_delay"))
            found.append(self.fix(f"logs-{name}", "database_log_copy", title, effect, write_logs, copies, group))
        if store.method != "replica":

            def write_replica(patch: Patch) -> None:
                body = f"""  identifier           = "{name}-recovery"
  replicate_source_db  = {source.address}.arn
  instance_class       = {code(source.body.get("instance_class", "db.r7g.large"))}
  db_subnet_group_name = {patch.subnet_group()}
{key_line(patch)}  storage_encrypted    = {code(encrypted)}
  skip_final_snapshot  = true"""
                patch.add("aws_db_instance", f"{source.name}_recovery", body)

            money = known.replica_usd_per_month
            effect = becomes("replica", self.given.minutes("replica_lag"))
            title = f"Keep a live replica of {name} in {self.away}"
            found.append(
                self.fix(
                    f"replica-{name}",
                    "database_replica",
                    title,
                    effect,
                    write_replica,
                    500 if money is None else money,
                    group,
                    "The price of the replica is a guess: set replica_usd_per_month." if money is None else "",
                )
            )
        return found

    def _tag(self, store: Store) -> tuple[int, str, int] | None:
        """The one tag that would make an existing plan pick this store, as (line, text, loss)."""
        source = store.resource
        for selection in self.tf.of("aws_backup_selection"):
            wanted = blocks(selection.body, "selection_tag")
            key, value = (self.tf.literal(first({"t": wanted}, "t").get(k)) for k in ("key", "value"))
            own = source.body.get("tags", {})
            if not key or not value or not isinstance(own, dict) or not re.fullmatch(r"\w+", str(key)) or key in own:
                continue
            trial = Resource(
                source.type, source.name, {**source.body, "tags": {**own, key: value}}, 0, 0, source.region
            )
            ways = judge._Judge(self.tf, self.result.cluster, self.given)._backup_ways(trial, store.name)
            good = [w for w in ways if w.ok]
            if not good:
                continue
            loss = min(w.loss for w in good)
            if not own:
                return source.end, f'  tags = {{\n    {key} = "{value}"\n  }}', loss
            lines = self.tf.text.split("\n")
            for number in range(source.line, source.end + 1):
                if re.match(r"\s*tags\s*=\s*\{\s*$", lines[number - 1]):
                    return number, f'{lines[number - 1]}\n    {key} = "{value}"', loss
        return None

    # ------------------------------------------------------------ buckets

    def bucket(self, source: Resource, name: str) -> list[Fix]:
        plan = self._bucket_plan(source, name)
        if not plan:
            return []
        title, write_rule = plan
        condition = f"the one-time batch copy of older objects in {name} has run"
        if self.given.copied_older_data.get(name) == "done":
            condition = ""

        def effect(facts: Facts) -> None:
            facts.stores[name] = replace(
                facts.stores[name],
                state="copied",
                method="objects",
                loss=self.given.minutes("object_copy_delay"),
                condition=condition,
            )

        def write(patch: Patch) -> None:
            write_rule(patch)
            patch.plan_older_copy(name)

        usd = self.given.store(name).size_gb * self.given.prices.object_usd_per_gb_month
        hand = "Run S3 Batch Replication once for the objects that exist today, then write done in recovery.yaml."
        return [self.fix(f"bucket-{name}", "bucket_copy", title, effect, write, usd, hand=hand if condition else "")]

    def _bucket_plan(self, source: Resource, name: str) -> tuple[str, Callable[[Patch], None]] | None:
        encryption = [
            d
            for c in self.tf.of("aws_s3_bucket_server_side_encryption_configuration")
            if self.tf.points_at(c.body.get("bucket"), source, name)
            for d in blocks(c.body, "rule", "apply_server_side_encryption_by_default")
        ]
        kinds = [self.tf.literal(d.get("sse_algorithm")) for d in encryption]
        if None in kinds:
            return None
        kms = next((d for d, k in zip(encryption, kinds, strict=True) if str(k).startswith("aws:kms")), None)
        found = [
            c
            for c in self.tf.of("aws_s3_bucket_replication_configuration")
            if self.tf.points_at(c.body.get("bucket"), source, name) is not False
        ]
        if found:
            rules = blocks(found[0].body, "rule")
            if len(found) > 1 or len(rules) != 1 or not self.tf.points_at(found[0].body.get("bucket"), source, name):
                return None
            return self._existing_rule(found[0], rules[0], source, name, kms)
        return f"Copy {name} to {self.away}", lambda patch: self._new_rule(patch, source, name, kms)

    def _existing_rule(self, config: Resource, rule: dict, source: Resource, name: str, kms: dict | None):
        """Only the KMS part of a rule is written for the reader. A filter or a disabled rule may be on purpose."""
        whole = copy.deepcopy(rule)
        target = first(whole, "destination")
        whole["source_selection_criteria"] = [{"sse_kms_encrypted_objects": [{"status": "Enabled"}]}]
        away_key = f"arn:aws:kms:{self.away}:000000000000:key/x"
        target["encryption_configuration"] = [{"replica_kms_key_id": away_key}]
        trial = self.given.model_copy(update={"copied_older_data": {name: "done"}})
        checker = judge._Judge(self.tf, self.result.cluster, trial)
        if checker._bucket_rule(source, name, config, rule).ok:
            return f"Copy the older objects of {name} once", lambda patch: None
        partly = "source_selection_criteria" in rule or "encryption_configuration" in first(rule, "destination")
        if partly or not checker._bucket_rule(source, name, config, whole).ok:
            return None

        def write(patch: Patch) -> None:
            patch.before_end(rule["__end_line__"], _KMS_CRITERIA)
            encrypted = f"""      encryption_configuration {{
        replica_kms_key_id = {patch.key()}
      }}"""
            patch.before_end(first(rule, "destination")["__end_line__"], encrypted)
            role = self.tf.target(config.body.get("role"))
            if role:
                body = _kms_statement(kms, patch.key())
                patch.add(
                    "aws_iam_role_policy",
                    f"{source.name}_copy_keys",
                    f'  name = "{name[:40]}-copy-keys"\n  role = {role.address}.id\n  policy = jsonencode({{\n'
                    f'    Version = "2012-10-17"\n    Statement = [\n{body}    ]\n  }})',
                    provider=False,
                )

        return f"Make the copy rule of {name} include encrypted objects", write

    def _new_rule(self, patch: Patch, source: Resource, name: str, kms: dict | None) -> None:
        target = patch.add("aws_s3_bucket", f"{source.name}_recovery", f'  bucket = "{name[:54]}-recovery"')
        versioning = '  bucket = {}.id\n  versioning_configuration {{\n    status = "Enabled"\n  }}'
        patch.add("aws_s3_bucket_versioning", f"{source.name}_recovery", versioning.format(target))
        checker = judge._Judge(self.tf, self.result.cluster, self.given)
        if not checker._versioned(source, name):
            patch.add("aws_s3_bucket_versioning", source.name, versioning.format(source.address), provider=False)
        role = patch.add("aws_iam_role", f"{source.name}_copy", _ROLE.format(name=name[:50]), provider=False)
        keys = _kms_statement(kms, patch.key()) if kms else ""
        patch.add(
            "aws_iam_role_policy",
            f"{source.name}_copy",
            _POLICY.format(name=name[:50], role=role, source=source.address, target=target, keys=keys),
            provider=False,
        )
        criteria = f"{_KMS_CRITERIA}\n" if kms else ""
        encryption = (
            f"\n      encryption_configuration {{\n        replica_kms_key_id = {patch.key()}\n      }}" if kms else ""
        )
        body = f"""  bucket = {source.address}.id
  role   = {role}.arn

  rule {{
    id     = "everything"
    status = "Enabled"

    filter {{}}
{criteria}
    delete_marker_replication {{
      status = "Enabled"
    }}

    destination {{
      bucket = {target}.arn{encryption}
    }}
  }}"""
        patch.add("aws_s3_bucket_replication_configuration", source.name, body, provider=False)

    def state(self) -> list[Fix]:
        name = self.tf.literal((self.tf.backend or {}).get("bucket"))
        source = next((r for r in self.tf.of("aws_s3_bucket") if self.tf.literal(r.body.get("bucket")) == name), None)
        if self.facts.state_kept or not name or not source or name in self.facts.stores:
            return []
        made = self.bucket(source, name)

        def effect(facts: Facts) -> None:
            facts.state_kept = True
            planned = self.given.copied_older_data.get(name) != "done"
            facts.conditions["state"] = (
                f"the one-time batch copy of older objects in {name} has run" if planned else ""
            )

        for fix in made:
            fix.id, fix.group, fix.effect = "state", "state", effect
            fix.title = f"Copy the Terraform state to {self.away}"
            fix.by_hand = f"{fix.by_hand} On the night, point the backend at the copy.".strip()
        return made

    # ------------------------------------------------------------ secrets, images, manifests

    def secrets(self) -> list[Fix]:
        lost = {name for name, copied in self.facts.secrets.items() if not copied}
        found = [
            (self.tf.literal(r.body.get("name")), r)
            for r in self.tf.of("aws_secretsmanager_secret")
            if self.tf.literal(r.body.get("name")) in lost and r.region == self.home and not {"replica", "dynamic"} & r.body.keys()
        ]
        if not found:
            return []

        def effect(facts: Facts) -> None:
            facts.secrets.update({name: True for name, _ in found})

        def write(patch: Patch) -> None:
            for _, resource in found:
                patch.before_end(resource.end, f'\n  replica {{\n    region = "{self.away}"\n  }}'.strip("\n"))

        title = f"Keep a replica of {len(found)} secret{'s' if len(found) != 1 else ''} in {self.away}"
        return [self.fix("secrets", "secret_copy", title, effect, write, 0.4 * len(found))]

    def images(self) -> list[Fix]:
        lost = [name for name, copied in self.facts.images.items() if not copied]
        existing = self.tf.of("aws_ecr_replication_configuration")
        covered = [n for n in lost if self.facts.why[f"image {n}"][1]]
        if not lost or (existing and len(covered) != len(lost)):
            return []

        def effect(facts: Facts) -> None:
            for name in lost:
                facts.images[name] = True
                facts.conditions[f"image {name}"] = "the running image tags have been pushed once more"

        def write(patch: Patch) -> None:
            if not existing:
                patch.added.append(
                    'data "aws_caller_identity" "registry" {}\n'
                    if not re.search(r'data\s+"aws_caller_identity"\s+"registry"', self.tf.text)
                    else ""
                )
                body = f"""  replication_configuration {{
    rule {{
      destination {{
        region      = "{self.away}"
        registry_id = data.aws_caller_identity.registry.account_id
      }}
    }}
  }}"""
                patch.add("aws_ecr_replication_configuration", "recovery", body, provider=False)
            patch.plan_older_copy("images")

        hand = "Push the running image tags once more: ECR copies only what is pushed after the rule."
        return [self.fix("images", "image_copy", f"Copy container images to {self.away}", effect, write, 0, hand=hand)]

    def manifests_fix(self) -> list[Fix]:
        if not self.facts.edits:
            return []
        buckets = [s.name for s in self.facts.stores.values() if s.kind == "bucket" and s.state != "safe"]
        lines = []
        for line in self.manifests.split("\n"):
            if not STORE_HOST.search(line) and not line.lstrip().startswith("#"):
                line = line.replace(self.home, "${aws_region}")
                for name in buckets:
                    line = re.sub(rf"(?<![\w.-]){re.escape(name)}(?![\w.${{-])", f"{name}${{bucket_suffix}}", line)
            lines.append(line)
        text = "\n".join(lines)
        try:
            again = judge.judge(self.tf, kube.read(text), self.given)
        except ReadError:
            return []
        if again.edits == self.facts.edits or again.links != self.facts.links:
            return []

        def effect(facts: Facts) -> None:
            facts.edits &= again.edits

        def write(patch: Patch) -> None:
            patch.manifests = text

        hand = (
            "Give each cluster its own aws_region and bucket_suffix, for example with Flux postBuild.substitute."
            " In the home region the suffix is empty."
        )
        title = "Take the region out of the manifests"
        return [self.fix("manifests", "region_free_manifests", title, effect, write, hand=hand)]

    # ------------------------------------------------------------ cluster and certificate

    def cluster(self) -> list[Fix]:
        if self.facts.cluster or any(r.region == self.away for r in self.tf.of("aws_eks_cluster")):
            return []
        here = next((r for r in self.tf.of("aws_eks_cluster") if r.region == self.home), None)
        nodes = next((r for r in self.tf.of("aws_eks_node_group") if r.region == self.home), None)
        if not here or not nodes or "role_arn" not in here.body or "node_role_arn" not in nodes.body:
            return []

        def effect(facts: Facts) -> None:
            facts.cluster = facts.network = True

        def write(patch: Patch) -> None:
            version = f"\n  version  = {code(here.body['version'])}" if "version" in here.body else ""
            subnets = patch.subnets()
            body = f"""  name     = "recovery"
  role_arn = {code(here.body["role_arn"])}{version}

  vpc_config {{
    subnet_ids = {subnets}
  }}"""
            address = patch.add("aws_eks_cluster", "recovery", body)
            same = "".join(
                f"\n  {key} = {code(nodes.body[key])}" for key in ("instance_types", "ami_type") if key in nodes.body
            )
            most = self.tf.literal(first(nodes.body, "scaling_config").get("max_size"))
            body = f"""  cluster_name    = {address}.name
  node_group_name = "general"
  node_role_arn   = {code(nodes.body["node_role_arn"])}
  subnet_ids      = {subnets}{same}

  scaling_config {{
    desired_size = 2
    max_size     = {most if isinstance(most, int) and most > 2 else 10}
    min_size     = 2
  }}"""
            patch.add("aws_eks_node_group", "recovery", body)

        hand = "Install the add-ons, the ingress controller and the delivery tool in the new cluster."
        title = f"Keep a small cluster running in {self.away}"
        return [self.fix("cluster", "recovery_cluster", title, effect, write, hand=hand)]

    def certificate(self) -> list[Fix]:
        checker = judge._Judge(self.tf, self.result.cluster, self.given)
        bare = {host for host, covered in self.facts.certificates.items() if not covered}
        useful = [
            (c, {h for h in bare if checker._covers(c, h)})
            for c in self.tf.of("aws_acm_certificate")
            if c.region == self.home and "domain_name" in c.body
        ]
        useful = [(c, hosts) for c, hosts in useful if hosts]
        if not useful:
            return []

        def effect(facts: Facts) -> None:
            for _, hosts in useful:
                facts.certificates.update(dict.fromkeys(hosts, True))

        def write(patch: Patch) -> None:
            for source, _ in useful:
                more = source.body.get("subject_alternative_names")
                body = f"  domain_name       = {code(source.body['domain_name'])}\n"
                body += f"  subject_alternative_names = {code(more)}\n" if more else ""
                patch.add("aws_acm_certificate", f"{source.name}_recovery", body + '  validation_method = "DNS"')

        title = f"Issue the certificate in {self.away} now"
        hand = "Validate the new certificate in DNS."
        return [self.fix("certificate", "recovery_certificate", title, effect, write, hand=hand)]


_KMS_CRITERIA = """
    source_selection_criteria {
      sse_kms_encrypted_objects {
        status = "Enabled"
      }
    }"""


def _kms_statement(kms: dict | None, away_key: str) -> str:
    home_key = code(kms["kms_master_key_id"]) if kms and "kms_master_key_id" in kms else '"*"'
    return f"""      {{
        Effect   = "Allow"
        Action   = ["kms:Decrypt"]
        Resource = {home_key}
      }},
      {{
        Effect   = "Allow"
        Action   = ["kms:Encrypt", "kms:GenerateDataKey"]
        Resource = {away_key}
      }},
"""


_ROLE = """  name = "{name}-copy"
  assume_role_policy = jsonencode({{
    Version   = "2012-10-17"
    Statement = [{{ Effect = "Allow", Action = "sts:AssumeRole", Principal = {{ Service = "s3.amazonaws.com" }} }}]
  }})"""

_POLICY = """  name = "{name}-copy"
  role = {role}.id
  policy = jsonencode({{
    Version = "2012-10-17"
    Statement = [
      {{
        Effect   = "Allow"
        Action   = ["s3:GetReplicationConfiguration", "s3:ListBucket"]
        Resource = {source}.arn
      }},
      {{
        Effect   = "Allow"
        Action   = ["s3:GetObjectVersionForReplication", "s3:GetObjectVersionAcl", "s3:GetObjectVersionTagging"]
        Resource = "${{{source}.arn}}/*"
      }},
      {{
        Effect   = "Allow"
        Action   = ["s3:ReplicateObject", "s3:ReplicateDelete", "s3:ReplicateTags"]
        Resource = "${{{target}.arn}}/*"
      }},
{keys}    ]
  }})"""
