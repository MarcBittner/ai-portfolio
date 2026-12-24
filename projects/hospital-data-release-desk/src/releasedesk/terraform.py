"""Reads the landing zone's Terraform, judges it against the signed terms and writes the missing change."""

import re
from dataclasses import dataclass

import hcl2

from .sources import InputError

DOORS = ("CLIPBOARD_COPY_TO_LOCAL_DEVICE", "FILE_DOWNLOAD", "PRINTING_TO_LOCAL_DEVICE")
OUTSIDE_DRIVES = ("GOOGLE_DRIVE", "ONE_DRIVE")
PUBLIC = ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")
SSE = "aws_s3_bucket_server_side_encryption_configuration"
LIFECYCLE = "aws_s3_bucket_lifecycle_configuration"
LOGGING = "aws_s3_bucket_logging"
ACCESS = "aws_s3_bucket_public_access_block"


@dataclass
class Result:
    ok: bool | None  # None: the file does not say
    where: str
    found: str


def _plain(value):
    if isinstance(value, dict):
        return {_plain(k): _plain(v) for k, v in value.items() if k != "__is_block__"}
    if isinstance(value, list):
        return [_plain(v) for v in value]
    if isinstance(value, str) and len(value) > 1 and value[0] == value[-1] == '"':
        return value[1:-1]
    return value


class Config:
    def __init__(self, text: str):
        try:
            tree = _plain(hcl2.loads(text if text.endswith("\n") else text + "\n"))
        except Exception as e:  # the parser raises its library's own types, which differ by version
            line = getattr(e, "line", None)
            at = f" near line {line}" if isinstance(line, int) and line > 0 else ""
            raise InputError("main.tf", f"cannot be read as Terraform{at}") from e
        self.vars = {n: b.get("default") for v in tree.get("variable", []) for n, b in v.items()}
        self.locals = {k: v for block in tree.get("locals", []) for k, v in block.items()}
        self.providers = [b for p in tree.get("provider", []) for n, b in p.items() if n == "aws"]
        self.modules = [n for m in tree.get("module", []) for n in m]
        self.resources = [(kind, name, body) for r in tree.get("resource", [])
                          for kind, named in r.items() for name, body in named.items()]

    def value(self, raw, depth=0):
        """Follows var.x and local.x. Anything else that is not a literal stays unknown (None)."""
        if isinstance(raw, str) and "${" in raw:
            ref = re.fullmatch(r"\$\{(var|local)\.(\w+)\}", raw)
            if not ref or depth > 5:
                return None
            return self.value((self.vars if ref[1] == "var" else self.locals).get(ref[2]), depth + 1)
        return raw

    def number(self, raw):
        value = self.value(raw)
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    def of(self, kind):
        return [(name, body) for k, name, body in self.resources if k == kind]

    def for_bucket(self, kind, bucket):
        """The resource of this kind attached to the bucket, by reference or by literal bucket name."""
        literal = next((self.value(b.get("bucket")) for n, b in self.of("aws_s3_bucket") if n == bucket), None)
        for name, body in self.of(kind):
            target = str(body.get("bucket", ""))
            if re.search(rf"\baws_s3_bucket\.{re.escape(bucket)}\.(?:id|bucket)\b", target) or (
                    literal and target == literal):
                return name, body
        return None, None

    def landing(self):
        tagged = [n for n, b in self.of("aws_s3_bucket")
                  if isinstance(b.get("tags"), dict) and self.value(b["tags"].get("zone")) == "landing"]
        return tagged[0] if len(tagged) == 1 else None


def _first(body, name):
    got = (body or {}).get(name)
    return got[0] if isinstance(got, list) and got else got if isinstance(got, dict) else None


def _region(cfg, rules):
    regions = [cfg.value(p.get("region")) for p in cfg.providers]
    if not regions or None in regions:
        return Result(None, "provider aws", "The region is not written in this file, so it cannot be checked.")
    outside = sorted({r for r in regions if r not in rules["regions"]})
    return Result(not outside, "provider aws",
                  f"Resources are also built in {', '.join(outside)}." if outside
                  else f"Everything is built in {', '.join(sorted(set(regions)))}.")


def _encryption(cfg, bucket, rules):
    name, body = cfg.for_bucket(SSE, bucket)
    if body is None:
        return Result(False, f"aws_s3_bucket.{bucket}", "No customer-managed key is set. S3 uses its own key.")
    how = _first(_first(body, "rule"), "apply_server_side_encryption_by_default") or {}
    algorithm, key = cfg.value(how.get("sse_algorithm")), str(how.get("kms_master_key_id") or "")
    ok = algorithm in ("aws:kms", "aws:kms:dsse") and bool(key) and "alias/aws/" not in key
    return Result(ok, f"{SSE}.{name}",
                  "Raw files are encrypted with your own KMS key." if ok
                  else f"Algorithm {algorithm or 'unknown'} without a key of your own. The provider holds the key.")


def _lifetime(cfg, bucket):
    """Days until every copy of an object is gone, or a reason why that never happens."""
    name, body = cfg.for_bucket(LIFECYCLE, bucket)
    where = f"{LIFECYCLE}.{name}" if name else f"aws_s3_bucket.{bucket}"
    whole = []
    for rule in (body or {}).get("rule", []):
        limit = _first(rule, "filter") or {}
        if cfg.value(rule.get("status")) == "Enabled" and not limit and not rule.get("prefix"):
            whole.append(rule)
    expiry = min((d for r in whole if (d := cfg.number((_first(r, "expiration") or {}).get("days")))), default=None)
    if expiry is None:
        return None, where, "No active rule deletes every raw file."
    # S3 rounds each step up to the next midnight UTC, so a step can last one day longer than written.
    total, text = expiry + 1, f"{expiry} days, plus 1 for rounding"
    _, versioning = cfg.for_bucket("aws_s3_bucket_versioning", bucket)
    if versioning is not None:
        status = cfg.value((_first(versioning, "versioning_configuration") or {}).get("status"))
        if status != "Disabled":
            old = min((d for r in whole if (d := cfg.number(
                (_first(r, "noncurrent_version_expiration") or {}).get("noncurrent_days")))), default=None)
            if old is None:
                return None, where, (f"Files expire after {expiry} days, but the bucket keeps versions. Expiry only "
                                     "hides the file: older versions stay for ever.")
            total, text = total + old + 1, f"{text}, then {old} days as an old version, plus 1"
    return total, where, f"Every copy is gone after at most {total} days ({text})."


def _retention(cfg, bucket, rules):
    total, where, text = _lifetime(cfg, bucket)
    return Result(total is not None and total <= rules["raw_retention_days"], where, text)


def _access_log(cfg, bucket, rules):
    name, body = cfg.for_bucket(LOGGING, bucket)
    if body is None:
        return Result(False, f"aws_s3_bucket.{bucket}", "Nobody records who opens the raw files.")
    target = re.search(r"aws_s3_bucket\.(\w+)\.", str(body.get("target_bucket", "")))
    if not target:
        return Result(None, f"{LOGGING}.{name}", "The log bucket is not in this file, so its lifetime is unknown.")
    kept = [cfg.number((_first(r, "expiration") or {}).get("days"))
            for r in (cfg.for_bucket(LIFECYCLE, target[1])[1] or {}).get("rule", [])
            if cfg.value(r.get("status")) != "Disabled" and _first(r, "expiration")]
    if None in kept:
        return Result(None, f"{LIFECYCLE} for {target[1]}", "The lifetime of the access logs is not a plain number.")
    short = [d for d in kept if d < rules["access_log_days"]]
    text = f"Access logs are deleted after {min(kept)} days." if kept else "Access logs are written and never deleted."
    return Result(not short, f"{LOGGING}.{name}", text)


def _local_copies(cfg, rules):
    stacks = cfg.of("aws_appstream_stack")
    if not stacks:
        return Result(None, "aws_appstream_stack", "No research desktop is defined in this file.")
    for name, body in stacks:
        settings = {cfg.value(s.get("action")): cfg.value(s.get("permission")) for s in body.get("user_settings", [])}
        doors = [d for d in DOORS if settings.get(d) != "DISABLED"]
        drives = [t for c in body.get("storage_connectors", [])
                  if (t := cfg.value(c.get("connector_type"))) in OUTSIDE_DRIVES]
        if doors or drives:
            return Result(False, f"aws_appstream_stack.{name}",
                          "Researchers can carry data out of the desktop: "
                          + ", ".join(d.lower().replace("_", " ") for d in doors + drives) + ".")
    return Result(True, f"aws_appstream_stack.{stacks[0][0]}", "Copy, download and print to a local device are off.")


def _public(cfg, bucket, rules):
    name, body = cfg.for_bucket(ACCESS, bucket)
    off = [p for p in PUBLIC if cfg.value((body or {}).get(p)) not in (True, "true")]
    return Result(not off, f"{ACCESS}.{name}" if name else f"aws_s3_bucket.{bucket}",
                  f"Not switched on: {', '.join(off)}." if off else "The bucket cannot be made public.")


def check(text: str, rules: dict) -> dict[str, Result]:
    cfg = Config(text)
    results = {"region": _region(cfg, rules), "local_copies": _local_copies(cfg, rules)}
    bucket = cfg.landing()
    for name, rule in (("encryption", _encryption), ("retention", _retention), ("access_log", _access_log),
                       ("public_access", _public)):
        if bucket:
            results[name] = rule(cfg, bucket, rules)
        else:
            hint = " Resources inside a module are not visible here." if cfg.modules else ""
            results[name] = Result(None, "aws_s3_bucket",
                                   f'Exactly one bucket must carry the tag zone = "landing".{hint}')
    return results


def _span(text: str, head: str, start: int = 0) -> tuple[int, int] | None:
    """Start and end of a block. Braces inside strings and comments do not count."""
    found = re.compile(rf"^[ \t]*{head}[ \t]*\{{", re.MULTILINE).search(text, start)
    if not found:
        return None
    depth = 0
    for m in re.compile(r'"(?:\\.|[^"\\])*"|#[^\n]*|//[^\n]*|/\*.*?\*/|[{}]', re.DOTALL).finditer(text, found.start()):
        depth += {"{": 1, "}": -1}.get(m[0], 0)
        if m[0] == "}" and depth == 0:
            return found.start(), m.end()
    return None


def _put(text: str, kind: str, name: str | None, fallback: str, body: str) -> str:
    block = f'resource "{kind}" "{name or fallback}" {{\n{body}\n}}'
    span = _span(text, rf'resource[ \t]+"{kind}"[ \t]+"{re.escape(name)}"') if name else None
    if span:
        return text[:span[0]] + block + text[span[1]:]
    return text.rstrip("\n") + "\n\n" + block + "\n"


def _lifecycle(bucket: str, days: int, old: int | None = None) -> str:
    extra = f"\n    noncurrent_version_expiration {{\n      noncurrent_days = {old}\n    }}" if old else ""
    return (f'  bucket = aws_s3_bucket.{bucket}.id\n  rule {{\n    id     = "delete-after-agreed-days"\n'
            f'    status = "Enabled"\n    filter {{}}\n    expiration {{\n      days = {days}\n    }}{extra}\n  }}')


def _close_doors(text: str, name: str) -> str:
    head = rf'resource[ \t]+"aws_appstream_stack"[ \t]+"{re.escape(name)}"'
    start, end = _span(text, head)
    block, at = text[start:end], 0
    gone = [("user_settings", d) for d in DOORS] + [("storage_connectors", d) for d in OUTSIDE_DRIVES]
    while span := _span(block, r"(?:user_settings|storage_connectors)", at):
        inner = block[span[0]:span[1]]
        if any(kind in inner and f'"{word}"' in inner for kind, word in gone):
            block, at = block[:span[0]] + block[span[1]:].lstrip("\n"), span[0]
        else:
            at = span[1]
    shut = "".join(f'  user_settings {{\n    action     = "{d}"\n    permission = "DISABLED"\n  }}\n' for d in DOORS)
    return text[:start] + block[:-1].rstrip() + "\n" + shut + "}" + text[end:]


FIXABLE = ("encryption", "retention", "access_log", "local_copies", "public_access")


def fix(text: str, names: list[str], rules: dict) -> str:
    """Writes the change for each named rule. The caller checks the result again; nothing passes by being fixed."""
    for name in names:
        cfg = Config(text)
        bucket = cfg.landing()
        if name == "local_copies":
            for stack, _ in cfg.of("aws_appstream_stack"):
                text = _close_doors(text, stack)
        elif bucket is None:
            continue
        elif name == "encryption":
            keys = cfg.of("aws_kms_key")
            if not keys:
                text = _put(text, "aws_kms_key", None, "landing", "  enable_key_rotation = true")
            key = keys[0][0] if keys else "landing"
            text = _put(text, SSE, cfg.for_bucket(SSE, bucket)[0], bucket,
                        f"  bucket = aws_s3_bucket.{bucket}.id\n  rule {{\n"
                        "    apply_server_side_encryption_by_default {\n"
                        '      sse_algorithm     = "aws:kms"\n'
                        f"      kms_master_key_id = aws_kms_key.{key}.arn\n    }}\n  }}")
        elif name == "retention":
            limit = rules["raw_retention_days"]
            versioned = cfg.for_bucket("aws_s3_bucket_versioning", bucket)[1] is not None
            old = min(7, max((limit - 2) // 2, 1)) if versioned else None
            days = limit - 1 - (old + 1 if old else 0)
            if days < 1:
                continue
            text = _put(text, LIFECYCLE, cfg.for_bucket(LIFECYCLE, bucket)[0], bucket, _lifecycle(bucket, days, old))
        elif name == "access_log":
            logs = next((n for n, _ in cfg.of("aws_s3_bucket") if n != bucket and "log" in n), None)
            if logs is None:
                logs = "access_logs"
                text = _put(text, "aws_s3_bucket", None, logs, '  bucket_prefix = "access-logs-"')
            life, _ = cfg.for_bucket(LIFECYCLE, logs)
            if life:
                text = _put(text, LIFECYCLE, life, logs, _lifecycle(logs, rules["access_log_days"]))
            if cfg.for_bucket(LOGGING, bucket)[1] is None:
                taken = {n for n, _ in cfg.of(LOGGING)}
                text = _put(text, LOGGING, None, f"{bucket}_access" if bucket in taken else bucket,
                            f"  bucket        = aws_s3_bucket.{bucket}.id\n"
                            f'  target_bucket = aws_s3_bucket.{logs}.id\n  target_prefix = "raw/"')
        elif name == "public_access":
            width = max(map(len, PUBLIC))
            text = _put(text, ACCESS, cfg.for_bucket(ACCESS, bucket)[0], bucket,
                        f"  {'bucket'.ljust(width)} = aws_s3_bucket.{bucket}.id\n"
                        + "\n".join(f"  {p.ljust(width)} = true" for p in PUBLIC))
    return text
