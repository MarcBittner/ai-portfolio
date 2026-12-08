"""A small S3-compatible endpoint, in memory.

It is the system under test: the harness drives it with boto3 exactly as a customer's tools would. It implements the
object API a typical data platform uses and answers 501 NotImplemented for the rest, so a failed check is a real
protocol answer, not a scripted one. Request signatures are not verified.
"""

from __future__ import annotations

import hashlib
import re
import threading
import uuid
from xml.sax.saxutils import escape

from fastapi import APIRouter, Request, Response

MAX_TOTAL = 96 * 1024 * 1024
MAX_OBJECT = 40 * 1024 * 1024
NS = 'xmlns="http://s3.amazonaws.com/doc/2006-03-01/"'

SUBRESOURCES_501 = {"versioning", "object-lock", "lifecycle", "replication", "notification", "retention", "legal-hold", "encryption"}
SUPPORTED = ["PutObject", "GetObject (Range)", "HeadObject", "DeleteObject", "ListObjectsV2", "CopyObject",
             "CreateMultipartUpload", "UploadPart", "CompleteMultipartUpload", "AbortMultipartUpload", "CreateBucket"]
NOT_IMPLEMENTED = ["bucket versioning", "object lock and retention", "lifecycle rules", "replication",
                   "event notifications", "server-side encryption with KMS keys"]

router = APIRouter()
_lock = threading.Lock()
_buckets: dict[str, dict[str, tuple[bytes, str]]] = {}
_uploads: dict[str, dict] = {}


def _xml(body: str, status: int = 200, headers: dict | None = None) -> Response:
    return Response('<?xml version="1.0" encoding="UTF-8"?>\n' + body, status, headers, media_type="application/xml")


def _err(status: int, code: str, msg: str) -> Response:
    return _xml(f"<Error><Code>{code}</Code><Message>{escape(msg)}</Message></Error>", status)


def _etag(data: bytes) -> str:
    return '"' + hashlib.md5(data, usedforsecurity=False).hexdigest() + '"'


def _total() -> int:
    return sum(len(v[0]) for b in _buckets.values() for v in b.values()) + sum(len(p) for u in _uploads.values() for p in u["parts"].values())


def reset() -> None:
    with _lock:
        _buckets.clear()
        _uploads.clear()


def _not_impl(request: Request) -> Response | None:
    for q in request.query_params:
        if q in SUBRESOURCES_501:
            return _err(501, "NotImplemented", f"A header or query you provided requested a function that is not implemented: {q}")
    if request.headers.get("x-amz-server-side-encryption", "").lower() == "aws:kms":
        return _err(501, "NotImplemented", "server-side encryption with KMS keys is not implemented")
    if "x-amz-object-lock-mode" in request.headers or "x-amz-object-lock-retain-until-date" in request.headers:
        return _err(501, "NotImplemented", "object lock is not implemented")
    return None


@router.put("/s3/{bucket}")
async def create_bucket(bucket: str, request: Request) -> Response:
    await request.body()
    if (r := _not_impl(request)):
        return r
    with _lock:
        _buckets.setdefault(bucket, {})
    return Response(status_code=200, headers={"Location": "/" + bucket})


@router.delete("/s3/{bucket}")
def delete_bucket(bucket: str) -> Response:
    with _lock:
        _buckets.pop(bucket, None)
    return Response(status_code=204)


@router.get("/s3/{bucket}")
def list_objects(bucket: str, request: Request) -> Response:
    if (r := _not_impl(request)):
        return r
    q = request.query_params
    with _lock:
        b = _buckets.get(bucket)
        if b is None:
            return _err(404, "NoSuchBucket", "The specified bucket does not exist")
        prefix = q.get("prefix", "")
        start = q.get("continuation-token") or q.get("start-after") or ""
        mx = max(1, min(int(q.get("max-keys", "1000")), 1000))
        keys = sorted(k for k in b if k.startswith(prefix) and k > start)
        page, more = keys[:mx], len(keys) > mx
        items = "".join(f"<Contents><Key>{escape(k)}</Key><Size>{len(b[k][0])}</Size><ETag>{escape(b[k][1])}</ETag></Contents>" for k in page)
    nxt = f"<NextContinuationToken>{escape(page[-1])}</NextContinuationToken>" if more else ""
    return _xml(f"<ListBucketResult {NS}><Name>{escape(bucket)}</Name><Prefix>{escape(prefix)}</Prefix><KeyCount>{len(page)}</KeyCount>"
                f"<MaxKeys>{mx}</MaxKeys><IsTruncated>{'true' if more else 'false'}</IsTruncated>{nxt}{items}</ListBucketResult>")


def _store(bucket: str, key: str, data: bytes, etag: str) -> Response | None:
    if len(data) > MAX_OBJECT:
        return _err(400, "EntityTooLarge", "this demo endpoint caps objects at 40 MB")
    b = _buckets.get(bucket)
    if b is None:
        return _err(404, "NoSuchBucket", "The specified bucket does not exist")
    if _total() + len(data) > MAX_TOTAL:
        return _err(503, "SlowDown", "demo endpoint storage is full; the harness deletes its data after each run")
    b[key] = (data, etag)
    return None


@router.put("/s3/{bucket}/{key:path}")
async def put_object(bucket: str, key: str, request: Request) -> Response:
    body = await request.body()
    if (r := _not_impl(request)):
        return r
    q = request.query_params
    with _lock:
        if "uploadId" in q:
            u = _uploads.get(q["uploadId"])
            if u is None:
                return _err(404, "NoSuchUpload", "The specified upload does not exist")
            if _total() + len(body) > MAX_TOTAL:
                return _err(503, "SlowDown", "demo endpoint storage is full")
            u["parts"][int(q["partNumber"])] = body
            return Response(status_code=200, headers={"ETag": _etag(body)})
        src = request.headers.get("x-amz-copy-source")
        if src:
            sb, _, sk = src.lstrip("/").partition("/")
            hit = _buckets.get(sb, {}).get(sk)
            if hit is None:
                return _err(404, "NoSuchKey", "The specified key does not exist")
            err = _store(bucket, key, hit[0], hit[1])
            return err or _xml(f"<CopyObjectResult {NS}><ETag>{escape(hit[1])}</ETag></CopyObjectResult>")
        etag = _etag(body)
        err = _store(bucket, key, body, etag)
    return err or Response(status_code=200, headers={"ETag": etag})


@router.post("/s3/{bucket}/{key:path}")
async def post_object(bucket: str, key: str, request: Request) -> Response:
    raw = await request.body()
    if (r := _not_impl(request)):
        return r
    q = request.query_params
    if "uploads" in q:
        uid = uuid.uuid4().hex
        with _lock:
            if bucket not in _buckets:
                return _err(404, "NoSuchBucket", "The specified bucket does not exist")
            _uploads[uid] = {"bucket": bucket, "key": key, "parts": {}}
        return _xml(f"<InitiateMultipartUploadResult {NS}><Bucket>{escape(bucket)}</Bucket><Key>{escape(key)}</Key><UploadId>{uid}</UploadId></InitiateMultipartUploadResult>")
    if "uploadId" in q:
        xml = raw.decode()
        wanted = [int(n) for n in re.findall(r"<PartNumber>(\d+)</PartNumber>", xml)]
        with _lock:
            u = _uploads.get(q["uploadId"])
            if u is None:
                return _err(404, "NoSuchUpload", "The specified upload does not exist")
            if not wanted or wanted != sorted(wanted) or any(n not in u["parts"] for n in wanted):
                return _err(400, "InvalidPart", "one or more parts are missing or out of order")
            parts = [u["parts"][n] for n in wanted]
            if any(len(p) < 5 * 1024 * 1024 for p in parts[:-1]):
                return _err(400, "EntityTooSmall", "all parts except the last must be at least 5 MiB")
            data = b"".join(parts)
            etag = '"' + hashlib.md5(b"".join(hashlib.md5(p, usedforsecurity=False).digest() for p in parts), usedforsecurity=False).hexdigest() + f'-{len(parts)}"'
            del _uploads[q["uploadId"]]
            err = _store(bucket, key, data, etag)
        return err or _xml(f"<CompleteMultipartUploadResult {NS}><Bucket>{escape(bucket)}</Bucket><Key>{escape(key)}</Key><ETag>{escape(etag)}</ETag></CompleteMultipartUploadResult>")
    return _err(501, "NotImplemented", "this POST operation is not implemented")


def _lookup(bucket: str, key: str) -> tuple[bytes, str] | Response:
    b = _buckets.get(bucket)
    if b is None:
        return _err(404, "NoSuchBucket", "The specified bucket does not exist")
    hit = b.get(key)
    return hit if hit else _err(404, "NoSuchKey", "The specified key does not exist")


@router.get("/s3/{bucket}/{key:path}")
def get_object(bucket: str, key: str, request: Request) -> Response:
    if (r := _not_impl(request)):
        return r
    with _lock:
        hit = _lookup(bucket, key)
    if isinstance(hit, Response):
        return hit
    data, etag = hit
    rng = request.headers.get("range")
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng or "")
    if m and (m.group(1) or m.group(2)):
        n = len(data)
        a, z = (n - int(m.group(2)), n - 1) if not m.group(1) else (int(m.group(1)), int(m.group(2) or n - 1))
        z = min(z, n - 1)
        if a > z or a >= n:
            return _err(416, "InvalidRange", "The requested range is not satisfiable")
        return Response(data[a:z + 1], 206, {"ETag": etag, "Content-Range": f"bytes {a}-{z}/{n}", "Accept-Ranges": "bytes"},
                        media_type="application/octet-stream")
    return Response(data, 200, {"ETag": etag, "Accept-Ranges": "bytes"}, media_type="application/octet-stream")


@router.head("/s3/{bucket}/{key:path}")
def head_object(bucket: str, key: str) -> Response:
    with _lock:
        hit = _lookup(bucket, key)
    if isinstance(hit, Response):
        return Response(status_code=hit.status_code)
    return Response(status_code=200, headers={"ETag": hit[1], "Content-Length": str(len(hit[0])), "Accept-Ranges": "bytes"})


@router.delete("/s3/{bucket}/{key:path}")
def delete_object(bucket: str, key: str, request: Request) -> Response:
    q = request.query_params
    with _lock:
        if "uploadId" in q:
            _uploads.pop(q["uploadId"], None)
        else:
            _buckets.get(bucket, {}).pop(key, None)
    return Response(status_code=204)
