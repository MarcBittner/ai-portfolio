"""What is still there when the region is gone. Three answers: copied, lost, or unknown.

The rule for doubt: an expression this reader cannot work out is "unknown", never "copied".
"""

import re
from dataclasses import dataclass, field, replace
from fnmatch import fnmatchcase

from .cron import longest_gap_minutes
from .errors import ReadError
from .kube import ECR, Cluster, Workload
from .settings import Settings
from .terraform import Estate, Resource, blocks, first, tags_of

NAME_OF = {"aws_db_instance": "identifier", "aws_s3_bucket": "bucket", "aws_dynamodb_table": "name"}
NOT_JUDGED = {
    "aws_rds_cluster": "cluster_identifier",
    "aws_elasticache_replication_group": "replication_group_id",
    "aws_elasticache_cluster": "cluster_id",
    "aws_opensearch_domain": "domain_name",
    "aws_redshift_cluster": "cluster_identifier",
    "aws_docdb_cluster": "cluster_identifier",
    "aws_msk_cluster": "cluster_name",
    "aws_sqs_queue": "name",
    "aws_efs_file_system": "creation_token",
}
STORE_KEY = re.compile(
    r"(BUCKET|TABLE|QUEUE|REDIS|KAFKA|BROKER|(DATABASE|DB|POSTGRES|MYSQL|PG|MONGO).*(URL|URI|HOST|DSN|ENDPOINT)|PGHOST)"
)
STORE_HOST = re.compile(r"\.(rds|cache|es|kafka|redshift|docdb)\.|^sqs\.")
METHOD_ORDER = ["replica", "logs", "backup"]


@dataclass(frozen=True)
class Store:
    name: str
    kind: str
    state: str  # copied, lost, unknown or safe (it does not live in the lost region)
    reason: str
    method: str = ""  # replica, logs, backup or objects
    loss: int | None = None
    line: int = 0
    condition: str = ""
    resource: Resource | None = field(default=None, compare=False)


@dataclass
class Facts:
    stores: dict[str, Store] = field(default_factory=dict)
    links: dict[str, set[str]] = field(default_factory=dict)
    secrets: dict[str, bool] = field(default_factory=dict)
    images: dict[str, bool] = field(default_factory=dict)
    edits: set[str] = field(default_factory=set)
    cluster: bool = False
    network: bool = False
    state_kept: bool = False
    certificates: dict[str, bool] = field(default_factory=dict)
    dns_blocked: bool = False
    why: dict[str, tuple[str, int]] = field(default_factory=dict)
    conditions: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


@dataclass
class _Way:
    """One possible way back for a store."""

    ok: bool | None
    reason: str
    line: int
    method: str = ""
    loss: int = 0
    condition: str = ""


def judge(estate: Estate, cluster: Cluster, settings: Settings) -> Facts:
    if not any(r.region == settings.lost_region for r in estate.resources):
        found = sorted({r.region for r in estate.resources if r.region})
        text = f"nothing in main.tf lives in {settings.lost_region}. Regions found: {', '.join(found) or 'none'}."
        raise ReadError("recovery.yaml", text)
    return _Judge(estate, cluster, settings).run()


def _switch(resource: Resource) -> str:
    return f"Whether {resource.address} exists hangs on a count or for_each that cannot be read."


class _Judge:
    def __init__(self, estate: Estate, cluster: Cluster, settings: Settings):
        self.tf, self.kube, self.set = estate, cluster, settings
        self.home, self.away = settings.lost_region, settings.recovery_region
        self.facts = Facts(notes=list(estate.notes))

    def run(self) -> Facts:
        stores = self._stores()
        for work in self.kube.workloads.values():
            self._link(work, stores)
            self._secrets(work)
            self._images(work)
        used = set().union(*self.facts.links.values())
        for name, store in stores.items():
            if name in used:
                self.facts.stores[name] = store
        self._platform(stores)
        self._edits()
        copies = {r.address for r in self.tf.resources if r.region != self.home}
        for name, store in stores.items():
            backend = self.tf.literal((self.tf.backend or {}).get("bucket"))
            if name not in used and name != backend and store.resource.address not in copies:
                self.facts.notes.append(f"No service points at {name} ({store.kind}), so no promise counts it.")
        return self.facts

    # ------------------------------------------------------------ stores

    def _stores(self) -> dict[str, Store]:
        found: dict[str, Store] = {}
        for resource in self.tf.resources:
            key = NAME_OF.get(resource.type) or NOT_JUDGED.get(resource.type)
            if not key:
                continue
            name = self.tf.literal(resource.body.get(key))
            if not isinstance(name, str):
                self.facts.notes.append(f"{resource.address} has no {key} that can be read, so it is not judged.")
                continue
            store = self._store(resource, name)
            found[name] = replace(store, line=store.line or resource.line, resource=resource)
        return found

    def _store(self, resource: Resource, name: str) -> Store:
        kind = {"aws_db_instance": "database", "aws_s3_bucket": "bucket", "aws_dynamodb_table": "table"}.get(
            resource.type, resource.type
        )
        if resource.region is None:
            return Store(name, kind, "unknown", "Its region cannot be read.")
        if resource.region != self.home:
            return Store(name, kind, "safe", f"It lives in {resource.region}, not in the lost region.", loss=0)
        if resource.type in NOT_JUDGED:
            return Store(name, kind, "unknown", f"This tool does not judge {resource.type}. Check it by hand.")
        ways = {
            "aws_db_instance": self._database_ways,
            "aws_s3_bucket": self._bucket_ways,
            "aws_dynamodb_table": self._table_ways,
        }[resource.type](resource, name)
        ways += self._backup_ways(resource, name)
        good = [w for w in ways if w.ok]
        if good:
            best = min(good, key=lambda w: METHOD_ORDER.index(w.method) if w.method in METHOD_ORDER else 0)
            return Store(name, kind, "copied", best.reason, best.method, best.loss, best.line, best.condition)
        doubtful = next((w for w in ways if w.ok is None), None)
        if doubtful:
            return Store(name, kind, "unknown", doubtful.reason, line=doubtful.line)
        text = " ".join(w.reason for w in ways) or f"Nothing copies it out of {self.home}."
        line = next((w.line for w in ways if w.line), 0)
        return Store(name, kind, "lost", f"{text}{self._false_comfort(resource)}", line=line)

    def _false_comfort(self, resource: Resource) -> str:
        body = resource.body
        said = []
        if self.tf.literal(body.get("multi_az")) is True:
            said.append("multi_az only covers the loss of one zone.")
        if self.tf.literal(body.get("backup_retention_period")):
            said.append("Its automated backups stay in the same region.")
        if self.tf.literal(first(body, "point_in_time_recovery").get("enabled")) is True:
            said.append("Point-in-time recovery stays in the same region.")
        return "".join(f" {s}" for s in said)

    def _place(self, region: str | None, what: str, *parts: Resource | None) -> tuple[bool | None, str]:
        """Whether a copy lives in the recovery region. `parts` are the resources that must exist for it."""
        if region == self.away:
            doubt = next((p for p in parts if p and not p.sure), None)
            return (None, _switch(doubt)) if doubt else (True, "")
        if region is None:
            return None, f"The region of {what} cannot be read."
        if region == self.home:
            return False, f"{what} is in {self.home} too, so it is lost as well."
        return None, f"{what} is in {region}, not in the recovery region {self.away}."

    def _key(self, encrypted: bool | None, value: object, what: str) -> tuple[bool | None, str]:
        """An encrypted copy in another region needs a key that lives there."""
        if encrypted is False:
            return True, ""
        if value is None:
            if encrypted is None:
                return None, "Whether the source is encrypted cannot be read."
            return False, f"{what} names no kms_key_id. An encrypted copy needs a key in {self.away}."
        region = self.tf.region_of(value)
        if region is None:
            return None, f"The region of the key for {what} cannot be read."
        return region == self.away, f"The key for {what} lives in {region}. It must live in {self.away}."

    def _database_ways(self, resource: Resource, name: str) -> list[_Way]:
        ways = []
        raw = resource.body.get("storage_encrypted")
        encrypted = False if raw is None else self.tf.literal(raw)
        keeps = self.tf.literal(resource.body.get("backup_retention_period", 0))
        sources = [
            (r, r.body["replicate_source_db"], "replica")
            for r in self.tf.of("aws_db_instance")
            if r is not resource and "replicate_source_db" in r.body
        ] + [
            (r, r.body.get("source_db_instance_arn"), "logs")
            for r in self.tf.of("aws_db_instance_automated_backups_replication")
        ]
        for copy, source, method in sources:
            points = self.tf.points_at(source, resource, name)
            if points is False:
                continue
            if points is None:
                ways.append(_Way(None, f"What {copy.address} copies cannot be read.", copy.line))
                continue
            ok, why = self._place(copy.region, copy.address, copy)
            if ok:
                ok, why = self._key(encrypted, copy.body.get("kms_key_id"), copy.address)
            if ok and keeps == 0:
                ok, why = False, f"{copy.address} cannot exist while backup_retention_period is 0."
            elif ok and keeps is None:
                ok, why = None, "backup_retention_period cannot be read."
            if ok and method == "replica":
                why = f"{copy.address} is a live copy in {self.away}. It is promoted."
            elif ok:
                why = f"{copy.address} keeps snapshots and logs in {self.away}. The database is restored from them."
            loss = self.set.minutes("replica_lag" if method == "replica" else "log_copy_delay")
            ways.append(_Way(ok, why, copy.line, method, loss))
        return ways

    def _bucket_ways(self, resource: Resource, name: str) -> list[_Way]:
        ways = []
        for config in self.tf.of("aws_s3_bucket_replication_configuration"):
            points = self.tf.points_at(config.body.get("bucket"), resource, name)
            if points is None:
                ways.append(_Way(None, f"Which bucket {config.address} copies cannot be read.", config.line))
            elif points:
                rules = blocks(config.body, "rule")
                ways += [self._bucket_rule(resource, name, config, rule) for rule in rules]
                if "dynamic" in config.body:
                    ways.append(_Way(None, f"The rules of {config.address} are dynamic and cannot be read.", config.line))
        return ways

    def _bucket_rule(self, resource: Resource, name: str, config: Resource, rule: dict) -> _Way:
        line = rule.get("__start_line__", config.line)
        target = first(rule, "destination")

        def no(text: str, ok: bool | None = False) -> _Way:
            return _Way(ok, text, line)

        status = self.tf.literal(rule.get("status"))
        if status != "Enabled":
            return no(f"The copy rule in {config.address} is not enabled.", None if status is None else False)
        copy = self.tf.target(target.get("bucket"))
        region = copy.region if copy else None
        ok, why = self._place(region, copy.address if copy else "the destination bucket", config, copy)
        if not ok:
            return no(why, ok)
        part = rule.get("prefix") or any(
            value for block in blocks(rule, "filter") for key, value in block.items() if not key.startswith("__")
        )
        if part:
            return no(f"The copy rule in {config.address} has a filter, so it copies only part of the bucket.")
        for owner, label in ((resource, name), (copy, self.tf.literal(copy.body.get("bucket")) or "")):
            versioned = self._versioned(owner, str(label))
            if versioned is None:
                return no(f"Whether {owner.address} is versioned cannot be read, and copying needs it.", None)
            if not versioned:
                return no(f"{owner.address} has no versioning that is enabled here, and copying needs it on both sides.")
        ok, why = self._kms_objects(resource, name, rule, target)
        if not ok:
            return no(why, ok)
        older = self.set.copied_older_data.get(name)
        if older is None:
            return no(
                f"{config.address} copies new objects. Nothing says that objects written before the rule were copied"
                " too: see copied_older_data in recovery.yaml.",
                None,
            )
        condition = f"the one-time batch copy of older objects in {name} has run" if older == "planned" else ""
        text = f"{config.address} copies every object to {self.away}."
        return _Way(True, text, line, "objects", self.set.minutes("object_copy_delay"), condition)

    def _versioned(self, bucket: Resource, name: str) -> bool | None:
        found: bool | None = False
        for config in self.tf.of("aws_s3_bucket_versioning"):
            if not self.tf.points_at(config.body.get("bucket"), bucket, name):
                continue
            status = self.tf.literal(first(config.body, "versioning_configuration").get("status"))
            if status == "Enabled" and config.sure:
                return True
            if status in ("Enabled", None):
                found = None
        return found

    def _kms_objects(self, resource: Resource, name: str, rule: dict, target: dict) -> tuple[bool | None, str]:
        algorithms = [
            self.tf.literal(d.get("sse_algorithm"))
            for config in self.tf.of("aws_s3_bucket_server_side_encryption_configuration")
            if self.tf.points_at(config.body.get("bucket"), resource, name) is not False
            for d in blocks(config.body, "rule", "apply_server_side_encryption_by_default")
        ]
        if None in algorithms:
            return None, "How the bucket is encrypted cannot be read."
        if not any(str(a).startswith("aws:kms") for a in algorithms):
            return True, ""
        chosen = first(rule, "source_selection_criteria", "sse_kms_encrypted_objects").get("status")
        if self.tf.literal(chosen) != "Enabled":
            return False, (
                "The bucket is encrypted with a KMS key, and S3 skips such objects unless the rule has"
                " sse_kms_encrypted_objects. The rule looks healthy and copies nothing."
            )
        key = first(target, "encryption_configuration").get("replica_kms_key_id")
        return self._key(True, key, "the copy")

    def _table_ways(self, resource: Resource, name: str) -> list[_Way]:
        regions = [self.tf.literal(r.get("region_name")) for r in blocks(resource.body, "replica")]
        loss = self.set.minutes("replica_lag")
        if self.away in regions:
            return [_Way(True, f"A global table keeps a live copy in {self.away}.", resource.line, "replica", loss)]
        if regions or "dynamic" in resource.body:
            return [_Way(None, f"Its copies are not known to be in {self.away}.", resource.line)]
        return []

    # ------------------------------------------------------------ AWS Backup

    def _backup_ways(self, resource: Resource, name: str) -> list[_Way]:
        ways = []
        for selection in self.tf.of("aws_backup_selection"):
            plan = self.tf.target(selection.body.get("plan_id"))
            if plan is None:
                self.facts.notes.append(f"The plan of {selection.address} is not in main.tf, so it is not judged.")
                continue
            picked, why = self._picked(selection, resource, name)
            if picked is False:
                if any(blocks(plan.body, "rule", "copy_action")):
                    ways.append(_Way(False, f"{plan.address} copies backups out, but does not pick it: {why}", 0))
                continue
            for rule in blocks(plan.body, "rule"):
                for copy in blocks(rule, "copy_action"):
                    way = self._backup_copy(plan, rule, copy, name, selection)
                    if way.ok and picked is None:
                        way = _Way(None, f"Whether {selection.address} picks it cannot be read.", selection.line)
                    ways.append(way)
        return ways

    def _backup_copy(self, plan: Resource, rule: dict, copy: dict, name: str, selection: Resource) -> _Way:
        line = copy.get("__start_line__", plan.line)
        vault = self.tf.target(copy.get("destination_vault_arn"))
        region = vault.region if vault else self.tf.region_of(copy.get("destination_vault_arn"))
        ok, why = self._place(region, vault.address if vault else "the destination vault", plan, vault, selection)
        if ok and vault and "kms_key_arn" in vault.body:
            ok, why = self._key(True, vault.body["kms_key_arn"], vault.address)
        if not ok:
            return _Way(ok, why, line)
        schedule = self.tf.literal(rule.get("schedule"))
        gap = longest_gap_minutes(schedule) if isinstance(schedule, str) else None
        if gap is None:
            return _Way(None, f"The schedule of {plan.address} cannot be read.", line)
        loss = gap + self.set.store(name).copy_minutes()
        kept = first(copy, "lifecycle").get("delete_after")
        days = self.tf.literal(kept) if kept is not None else None
        if kept is not None and not isinstance(days, int):
            return _Way(None, "How long the copy is kept cannot be read.", line)
        if days is not None and days * 1440 < loss:
            text = f"Copies are deleted after {days} days, before the next one has landed."
            return _Way(False, text, line)
        text = f"{plan.address} copies a backup to {self.away}. The data is restored from the last one that landed."
        return _Way(True, text, line, "backup", loss)

    def _picked(self, selection: Resource, resource: Resource, name: str) -> tuple[bool | None, str]:
        """With tags and a resource list together, both must match: the careful reading of the two."""
        body = selection.body
        for value in self.tf.resolve(body.get("not_resources")) or []:
            if self._matches_arn(value, resource, name) is not False:
                return False, "it is listed in not_resources."
        verdicts: list[bool | None] = []
        why = "nothing is selected."
        if blocks(body, "condition"):
            verdicts.append(None)
        wanted = blocks(body, "selection_tag")
        if wanted:
            tags = tags_of(self.tf, resource)
            pairs = [(self.tf.literal(t.get("key")), self.tf.literal(t.get("value"))) for t in wanted]
            if any(None in pair for pair in pairs):
                verdicts.append(None)
            else:
                verdicts.append(any(str(self.tf.literal(tags.get(k))) == str(v) for k, v in pairs if k in tags))
                why = f"it lacks the tag {' or '.join(f'{k} = {v}' for k, v in pairs)}."
        listed = self.tf.resolve(body.get("resources"))
        if isinstance(listed, str):
            verdicts.append(None)
        elif listed:
            found = [self._matches_arn(v, resource, name) for v in listed]
            verdicts.append(True if True in found else None if None in found else False)
            why = why if False in verdicts[:-1] else "it is not in the list of resources."
        if not verdicts or False in verdicts:
            return False, why
        return (None if None in verdicts else True), ""

    def _matches_arn(self, value: object, resource: Resource, name: str) -> bool | None:
        text = self.tf.literal(value)
        if isinstance(text, str) and "*" in text:
            middle = f":{self.home}:000000000000:"
            arn = {
                "aws_db_instance": f"arn:aws:rds{middle}db:{name}",
                "aws_s3_bucket": f"arn:aws:s3:::{name}",
                "aws_dynamodb_table": f"arn:aws:dynamodb{middle}table/{name}",
            }[resource.type]
            return fnmatchcase(arn, text)
        return self.tf.points_at(value, resource, name)

    # ------------------------------------------------------------ what a service needs

    def _link(self, work: Workload, stores: dict[str, Store]) -> None:
        linked = self.facts.links.setdefault(work.name, set())

        def doubt(name: str, reason: str) -> None:
            self.facts.stores[name] = Store(name, "store", "unknown", reason, line=0)
            linked.add(name)

        for name in self.set.uses.get(work.name, []):
            if name in stores:
                linked.add(name)
            else:
                doubt(name, "recovery.yaml says it is used, but it is not in main.tf.")
        told = work.name in self.set.uses
        for key, value in work.values:
            tokens = [t.strip(".") for t in re.split(r"[^A-Za-z0-9._-]+", value) if t]
            hits = {t for t in tokens if t in stores} | {
                t.split(".")[0] for t in tokens if "." in t and t.split(".")[0] in stores
            }
            linked |= hits
            if hits:
                continue
            foreign = next((t for t in tokens if STORE_HOST.search(t)), None)
            if foreign:
                doubt(foreign, "Its address is in the manifest, but the store is not in main.tf.")
            elif STORE_KEY.search(key.upper()) and not told:
                doubt(value or key, f"{key} points at it, but it is not in main.tf.")
        for key, secret in work.hidden_values:
            if STORE_KEY.search(key.upper()) and not told and "PASS" not in key.upper():
                doubt(f"{work.name} {key}", f"The address is inside the secret {secret}. Name the store under uses.")
        for config in [] if told else work.missing_configs:
            doubt(f"ConfigMap {config}", f"{work.name} reads it, but it is not in manifests.yaml.")
        for secret in [] if told or linked else work.secret_settings:
            doubt(
                f"secret {secret}",
                f"{work.name} takes its settings from it, and a store address may be inside."
                f" Name the stores of {work.name} under uses in recovery.yaml, or write an empty list if it has none.",
            )
        for host in work.unknown_calls:
            if not any(host in name for name in linked):
                doubt(host, f"{work.name} calls it, but no Service in manifests.yaml leads to it.")
        for volume in work.volumes:
            doubt(f"{work.name}/{volume} volume", "A volume in the cluster lives in one region and is not judged.")

    def _secrets(self, work: Workload) -> None:
        known = {self.tf.literal(r.body.get("name")): r for r in self.tf.of("aws_secretsmanager_secret")}
        for name in work.secrets:
            resource = known.get(name)
            if resource is None:
                self.facts.secrets[name] = False
                self.facts.why[f"secret {name}"] = ("It is not in main.tf, so it counts as lost.", 0)
                continue
            copied = resource.region not in (self.home, None)
            reason = f"It has no replica block for {self.away}." if not copied else "It lives outside the lost region."
            for block in blocks(resource.body, "replica"):
                if self.tf.literal(block.get("region")) != self.away:
                    continue
                key_region = self.tf.region_of(block["kms_key_id"]) if "kms_key_id" in block else self.away
                copied = key_region == self.away
                reason = f"It has a replica in {self.away}." if copied else "Its replica uses a key in another region."
                if key_region is None:
                    reason = "The region of the key for its replica cannot be read, so it counts as lost."
            self.facts.secrets[name] = copied
            self.facts.why[f"secret {name}"] = (reason, resource.line)
        for name in work.unknown_secrets:
            self.facts.secrets[name] = False
            text = "No ExternalSecret fills it, so where it comes from is not known. It counts as lost."
            self.facts.why[f"secret {name}"] = (text, 0)

    def _images(self, work: Workload) -> None:
        for image in work.images:
            match = ECR.match(image)
            if not match or match.group(2) == self.away:
                continue
            region, repository = match.group(2), match.group(3)
            if region != self.home and not region.startswith("${"):
                continue
            self.facts.images[repository], line = self._image_copied(repository)
            planned = self.set.copied_older_data.get("images")
            copied = self.facts.images[repository]
            if copied and planned == "planned":
                self.facts.conditions[f"image {repository}"] = "the running image tags have been pushed once more"
            text = f"ECR copies it to {self.away}." if copied else f"No ECR rule copies it to {self.away}."
            if line and not copied and planned is None:
                text = "ECR copies only images pushed after the rule. Nothing says the running tags were pushed again."
            self.facts.why[f"image {repository}"] = (text, line)

    def _image_copied(self, repository: str) -> tuple[bool, int]:
        for config in self.tf.of("aws_ecr_replication_configuration"):
            for rule in blocks(config.body, "replication_configuration", "rule"):
                regions = [self.tf.literal(d.get("region")) for d in blocks(rule, "destination")]
                filters = [str(self.tf.literal(f.get("filter"))) for f in blocks(rule, "repository_filter")]
                if config.sure and self.away in regions and (not filters or any(repository.startswith(f) for f in filters)):
                    return "images" in self.set.copied_older_data, config.line
        return False, 0

    # ------------------------------------------------------------ cluster, state, front door

    def _platform(self, stores: dict[str, Store]) -> None:
        facts = self.facts
        facts.network = any(r.region == self.away and r.sure for r in self.tf.of("aws_vpc"))
        clusters = [r for r in self.tf.of("aws_eks_cluster") if r.region == self.away and r.sure]
        nodes = [
            r
            for kind in ("aws_eks_node_group", "aws_eks_fargate_profile")
            for r in self.tf.of(kind)
            if r.region == self.away and r.sure
        ]
        automatic = any(blocks(c.body, "compute_config") for c in clusters)
        facts.cluster = bool(clusters) and (bool(nodes) or automatic)
        if facts.cluster:
            facts.why["cluster"] = (f"{clusters[0].address} waits in {self.away}.", clusters[0].line)
        elif clusters:
            text = f"{clusters[0].address} has no nodes in main.tf, so it counts as not built."
            facts.why["cluster"] = (text, clusters[0].line)
        else:
            facts.why["cluster"] = (f"There is no cluster in {self.away}. Terraform has to build it.", 0)
        self._state(stores)
        for host in {h for w in self.kube.workloads.values() for h in w.hosts}:
            facts.certificates[host] = any(
                self._covers(c, host) for c in self.tf.of("aws_acm_certificate") if c.region == self.away and c.sure
            )
        # Route 53 answers from everywhere, but its records can only be changed through us-east-1.
        facts.dns_blocked = self.home == "us-east-1"

    def _state(self, stores: dict[str, Store]) -> None:
        backend, facts = self.tf.backend, self.facts
        if backend is None:
            facts.state_kept = self.tf.has_other_backend
            text = "is not in S3." if facts.state_kept else "has no backend in main.tf, so it counts as lost."
            facts.why["state"] = (f"The Terraform state {text}", 0)
            return
        line = backend.get("__start_line__", 0)
        region, name = self.tf.literal(backend.get("region")), self.tf.literal(backend.get("bucket"))
        store = stores.get(str(name))
        if region is not None and region != self.home:
            facts.state_kept, text = True, f"The Terraform state lives in {region}."
        elif store and store.state in ("copied", "safe"):
            facts.state_kept, text = True, f"The Terraform state is copied to {self.away}."
            facts.conditions["state"] = store.condition
        else:
            text = (
                f"The Terraform state is in {name}, in the lost region. Without it Terraform does not know what it"
                " already built, so the state is rebuilt by hand first."
            )
        facts.why["state"] = (text, line)

    def _covers(self, certificate: Resource, host: str) -> bool:
        names = [certificate.body.get("domain_name"), *(certificate.body.get("subject_alternative_names") or [])]
        literal = [str(self.tf.literal(n)) for n in names]
        return host in literal or any(n.startswith("*.") and host.partition(".")[2] == n[2:] for n in literal)

    def _edits(self) -> None:
        for work in self.kube.workloads.values():
            buckets = {n for n in self.facts.links[work.name] if self._is_home_bucket(n)}
            for key in work.objects:
                texts, line = self.kube.strings.get(key, []), self.kube.lines.get(key, 0)
                named = next((b for b in buckets if any(b in t and "${" not in t for t in texts)), None)
                if any(self.home in text for text in texts):
                    self.facts.edits.add(key)
                    self.facts.why[f"edit {key}"] = (f"It names {self.home} in its text.", line)
                elif named:
                    self.facts.edits.add(key)
                    self.facts.why[f"edit {key}"] = (f"It names {named}. The copy has another name.", line)

    def _is_home_bucket(self, name: str) -> bool:
        store = self.facts.stores.get(name)
        return store is not None and store.kind == "bucket" and store.state != "safe"
