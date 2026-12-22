BLOCK_FLAGS = ("block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")


def _of(res: dict[str, dict], kind: str) -> list[tuple[str, dict]]:
    return [(a, r["values"]) for a, r in res.items() if r["type"] == kind]


def _open_to_world(values: dict) -> bool:
    return any("0.0.0.0/0" in (rule.get("cidr_blocks") or []) for rule in values.get("ingress") or [])


def evaluate(res: dict[str, dict]) -> list[dict]:
    buckets = _of(res, "aws_s3_bucket")
    blocks = _of(res, "aws_s3_bucket_public_access_block")
    dbs = _of(res, "aws_db_instance")
    rules = [
        (
            "Report storage blocks all public access",
            [a for a, v in blocks if not all(v.get(f) for f in BLOCK_FLAGS)]
            + (["no public access block"] if len(blocks) < len(buckets) else []),
        ),
        (
            "Report storage is encrypted with a managed key",
            ["no encryption configuration"] if len(_of(res, "aws_s3_bucket_server_side_encryption_configuration")) < len(buckets) else [],
        ),
        ("Order database is encrypted at rest", [a for a, v in dbs if not v.get("storage_encrypted")]),
        ("Order database keeps at least 7 days of backups", [a for a, v in dbs if (v.get("backup_retention_period") or 0) < 7]),
        ("Order database is private", [a for a, v in dbs if v.get("publicly_accessible")]),
        ("No service port is open to the internet", [a for a, v in _of(res, "aws_security_group") if _open_to_world(v)]),
    ]
    return [{"rule": name, "ok": not bad, "failed": bad} for name, bad in rules]


def passes(results: list[dict]) -> bool:
    return all(r["ok"] for r in results)
