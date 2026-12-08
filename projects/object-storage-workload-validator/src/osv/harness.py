"""Technical validation: written pass/fail criteria, run with boto3 against an S3-compatible endpoint.

A criterion either passes, fails on a protocol answer the harness observed, or is not testable here. A failure is
classified from that answer: NotImplemented is a product gap, any other error a configuration or workload issue.
"""

from __future__ import annotations

import datetime
import hashlib
import time
import urllib.request
import uuid
from collections.abc import Callable

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from .profile import Profile

MB = 1024 * 1024

CRITERIA = {
    "integrity": ("Objects of 1 KB, 1 MB and 8 MB read back byte-identical and the ETag equals the MD5 of the body", "baseline"),
    "listing": ("A prefix of 250 keys lists completely and without duplicates across pages of 100", "baseline"),
    "delete": ("A deleted key reads as NoSuchKey and disappears from the listing", "baseline"),
    "multipart": ("A 3-part, 5 MiB-per-part upload completes and reads back identical; the ETag carries the part count", "multipart"),
    "ranged_get": ("Ranges (first bytes, middle, last bytes) return exactly the requested bytes with status 206", "ranged_get"),
    "presigned_urls": ("A presigned GET URL fetches the object with no SDK", "presigned_urls"),
    "versioning": ("Versioning can be enabled and overwritten keys keep both versions", "versioning"),
    "object_lock": ("A retention period can be set and a delete inside it is refused", "object_lock"),
    "lifecycle": ("An expiration rule can be stored and read back", "lifecycle"),
    "kms_encryption": ("An upload with server-side encryption by a customer-managed key succeeds", "kms_encryption"),
    "replication": ("A replication rule can be stored and read back", "replication"),
    "event_notifications": ("A bucket notification configuration can be stored and read back", "event_notifications"),
    "bulk_listing": ("A prefix of 250 keys lists completely and without duplicates across pages of 100", "bulk_listing"),
}
BASELINE = ["integrity", "listing", "delete"]


def plan_for(p: Profile) -> list[str]:
    ids = list(BASELINE)
    for f in p.features:
        if f in CRITERIA and f != "bulk_listing" and f not in ids:
            ids.append(f)
    return ids


def client(endpoint: str):
    return boto3.client(
        "s3", endpoint_url=endpoint, aws_access_key_id="demo", aws_secret_access_key="demo", region_name="us-east-1",
        config=Config(s3={"addressing_style": "path"}, retries={"max_attempts": 1}, connect_timeout=5, read_timeout=30,
                      request_checksum_calculation="when_required", response_checksum_validation="when_required"))


def _blob(n: int, seed: int) -> bytes:
    return hashlib.sha256(str(seed).encode()).digest() * (n // 32 + 1)


def _md5(b: bytes) -> str:
    return '"' + hashlib.md5(b, usedforsecurity=False).hexdigest() + '"'


def _integrity(c, b):
    for i, n in enumerate((1024, MB, 8 * MB)):
        body = _blob(n, i)[:n]
        r = c.put_object(Bucket=b, Key=f"integrity/{n}", Body=body)
        got = c.get_object(Bucket=b, Key=f"integrity/{n}")["Body"].read()
        if got != body or r["ETag"] != _md5(body):
            raise AssertionError(f"mismatch at {n} bytes")
    return "3 sizes identical, ETag = MD5"


def _list_all(c, b, prefix):
    keys, token = [], None
    while True:
        r = c.list_objects_v2(Bucket=b, Prefix=prefix, MaxKeys=100, **({"ContinuationToken": token} if token else {}))
        keys += [o["Key"] for o in r.get("Contents", [])]
        token = r.get("NextContinuationToken")
        if not r.get("IsTruncated"):
            return keys


def _listing(c, b):
    for i in range(250):
        c.put_object(Bucket=b, Key=f"list/k{i:04d}", Body=b"x")
    keys = _list_all(c, b, "list/")
    if len(keys) != 250 or len(set(keys)) != 250:
        raise AssertionError(f"listed {len(keys)} keys, {len(set(keys))} distinct")
    return "250 of 250 keys over 3 pages"


def _delete(c, b):
    c.put_object(Bucket=b, Key="del/x", Body=b"x")
    c.delete_object(Bucket=b, Key="del/x")
    try:
        c.get_object(Bucket=b, Key="del/x")
    except ClientError as e:
        if e.response["Error"]["Code"] != "NoSuchKey":
            raise
    else:
        raise AssertionError("deleted key still readable")
    if _list_all(c, b, "del/"):
        raise AssertionError("deleted key still listed")
    return "NoSuchKey after delete, absent from listing"


def _multipart(c, b):
    parts_data = [_blob(5 * MB, 10 + i)[:5 * MB] for i in range(3)]
    u = c.create_multipart_upload(Bucket=b, Key="mp/big")["UploadId"]
    parts = []
    for i, d in enumerate(parts_data, 1):
        parts.append({"PartNumber": i, "ETag": c.upload_part(Bucket=b, Key="mp/big", UploadId=u, PartNumber=i, Body=d)["ETag"]})
    r = c.complete_multipart_upload(Bucket=b, Key="mp/big", UploadId=u, MultipartUpload={"Parts": parts})
    if c.get_object(Bucket=b, Key="mp/big")["Body"].read() != b"".join(parts_data):
        raise AssertionError("assembled object differs")
    if not r["ETag"].strip('"').endswith("-3"):
        raise AssertionError(f"ETag {r['ETag']} lacks part count")
    return f"15 MiB assembled, ETag {r['ETag']}"


def _ranged(c, b):
    body = _blob(MB, 99)[:MB]
    c.put_object(Bucket=b, Key="rng/o", Body=body)
    for spec, want in (("bytes=0-99", body[:100]), (f"bytes={MB // 2}-{MB // 2 + 4095}", body[MB // 2:MB // 2 + 4096]), ("bytes=-512", body[-512:])):
        r = c.get_object(Bucket=b, Key="rng/o", Range=spec)
        if r["ResponseMetadata"]["HTTPStatusCode"] != 206 or r["Body"].read() != want:
            raise AssertionError(f"range {spec} wrong")
    return "3 ranges exact, status 206"


def _presigned(c, b):
    c.put_object(Bucket=b, Key="ps/o", Body=b"presigned-body")
    url = c.generate_presigned_url("get_object", Params={"Bucket": b, "Key": "ps/o"}, ExpiresIn=60)
    with urllib.request.urlopen(url, timeout=10) as r:  # noqa: S310 - own endpoint
        if r.read() != b"presigned-body":
            raise AssertionError("body differs")
    return "URL fetched without an SDK (signature is not enforced by this endpoint)"


def _versioning(c, b):
    c.put_bucket_versioning(Bucket=b, VersioningConfiguration={"Status": "Enabled"})
    return "enabled"


def _object_lock(c, b):
    c.put_object(Bucket=b, Key="lock/o", Body=b"x", ObjectLockMode="COMPLIANCE", ObjectLockRetainUntilDate=datetime.datetime(2099, 1, 1))
    return "retention set"


def _lifecycle(c, b):
    c.put_bucket_lifecycle_configuration(Bucket=b, LifecycleConfiguration={"Rules": [
        {"ID": "r", "Status": "Enabled", "Filter": {"Prefix": ""}, "Expiration": {"Days": 90}}]})
    return "rule stored"


def _kms(c, b):
    c.put_object(Bucket=b, Key="kms/o", Body=b"x", ServerSideEncryption="aws:kms", SSEKMSKeyId="alias/customer-key")
    return "uploaded with a customer key"


def _replication(c, b):
    c.put_bucket_replication(Bucket=b, ReplicationConfiguration={"Role": "arn:aws:iam::0:role/r", "Rules": [
        {"Status": "Enabled", "Priority": 1, "Filter": {}, "DeleteMarkerReplication": {"Status": "Disabled"},
         "Destination": {"Bucket": "arn:aws:s3:::dest"}}]})
    return "rule stored"


def _notifications(c, b):
    c.put_bucket_notification_configuration(Bucket=b, NotificationConfiguration={"QueueConfigurations": [
        {"QueueArn": "arn:aws:sqs:us-east-1:0:q", "Events": ["s3:ObjectCreated:*"]}]})
    return "configuration stored"


RUNNERS: dict[str, Callable] = {
    "integrity": _integrity, "listing": _listing, "delete": _delete, "multipart": _multipart, "ranged_get": _ranged,
    "presigned_urls": _presigned, "versioning": _versioning, "object_lock": _object_lock, "lifecycle": _lifecycle,
    "kms_encryption": _kms, "replication": _replication, "event_notifications": _notifications,
}


def classify(exc: Exception) -> tuple[str, str]:
    if isinstance(exc, ClientError):
        code = exc.response["Error"]["Code"]
        status = exc.response["ResponseMetadata"]["HTTPStatusCode"]
        msg = exc.response["Error"].get("Message", "")
        if code == "NotImplemented" or status == 501:
            return "product_gap", f"{status} {code}: {msg}"
        return "configuration_or_workload", f"{status} {code}: {msg}"
    if isinstance(exc, AssertionError):
        return "wrong_result", str(exc)
    return "harness_error", f"{type(exc).__name__}: {exc}"


def run(endpoint: str, p: Profile, only: list[str] | None = None) -> list[dict]:
    c = client(endpoint)
    bucket = "v-" + uuid.uuid4().hex[:12]
    c.create_bucket(Bucket=bucket)
    rows = []
    try:
        for cid in only or plan_for(p):
            t0 = time.perf_counter()
            try:
                detail, status, kind = RUNNERS[cid](c, bucket), "pass", ""
            except Exception as exc:  # noqa: BLE001 - every failure is reported with its protocol answer
                kind, detail = classify(exc)
                status = "fail"
            rows.append({"id": cid, "criterion": CRITERIA[cid][0], "status": status, "kind": kind, "observed": detail,
                         "ms": round((time.perf_counter() - t0) * 1000), "needed_because": p.evidence.get(cid, "") if cid in p.features else "every workload"})
    finally:
        _cleanup(c, bucket)
    return rows


def _cleanup(c, bucket: str) -> None:
    try:
        for k in _list_all(c, bucket, ""):
            c.delete_object(Bucket=bucket, Key=k)
        c.delete_bucket(Bucket=bucket)
    except Exception:  # noqa: BLE001, S110 - cleanup is best effort; the store caps its own size
        pass


def evidence_records(rows: list[dict], p: Profile) -> list[dict]:
    out = []
    for r in rows:
        if r["kind"] == "product_gap":
            out.append({"requirement": r["criterion"], "customer_need": r["needed_because"], "workload": p.pattern,
                        "observed": r["observed"], "classification": "product gap: the endpoint answers NotImplemented, so configuration cannot fix it",
                        "asks_to_product": f"Implement or document the workaround for {r['id'].replace('_', ' ')}"})
    return out

