import pytest
from botocore.exceptions import ClientError

from osv import harness, s3store


@pytest.fixture
def s3(endpoint):
    s3store.reset()
    c = harness.client(endpoint)
    c.create_bucket(Bucket="t")
    return c


def test_roundtrip_and_etag(s3):
    r = s3.put_object(Bucket="t", Key="a/b", Body=b"hello")
    assert r["ETag"] == '"5d41402abc4b2a76b9719d911017c592"'
    assert s3.get_object(Bucket="t", Key="a/b")["Body"].read() == b"hello"
    assert s3.head_object(Bucket="t", Key="a/b")["ContentLength"] == 5


def test_missing_key_and_bucket(s3):
    with pytest.raises(ClientError) as e:
        s3.get_object(Bucket="t", Key="nope")
    assert e.value.response["Error"]["Code"] == "NoSuchKey"
    with pytest.raises(ClientError) as e:
        s3.get_object(Bucket="zzz", Key="nope")
    assert e.value.response["Error"]["Code"] == "NoSuchBucket"


def test_range(s3):
    s3.put_object(Bucket="t", Key="r", Body=b"0123456789")
    r = s3.get_object(Bucket="t", Key="r", Range="bytes=2-4")
    assert r["Body"].read() == b"234" and r["ResponseMetadata"]["HTTPStatusCode"] == 206
    assert s3.get_object(Bucket="t", Key="r", Range="bytes=-3")["Body"].read() == b"789"


def test_multipart_rejects_small_part(s3):
    u = s3.create_multipart_upload(Bucket="t", Key="m")["UploadId"]
    e1 = s3.upload_part(Bucket="t", Key="m", UploadId=u, PartNumber=1, Body=b"x" * 10)["ETag"]
    e2 = s3.upload_part(Bucket="t", Key="m", UploadId=u, PartNumber=2, Body=b"y")["ETag"]
    with pytest.raises(ClientError) as e:
        s3.complete_multipart_upload(Bucket="t", Key="m", UploadId=u,
                                     MultipartUpload={"Parts": [{"PartNumber": 1, "ETag": e1}, {"PartNumber": 2, "ETag": e2}]})
    assert e.value.response["Error"]["Code"] == "EntityTooSmall"


@pytest.mark.parametrize("call", [
    lambda c: c.put_bucket_versioning(Bucket="t", VersioningConfiguration={"Status": "Enabled"}),
    lambda c: c.put_object(Bucket="t", Key="k", Body=b"x", ServerSideEncryption="aws:kms"),
])
def test_unimplemented_is_501(s3, call):
    with pytest.raises(ClientError) as e:
        call(s3)
    assert e.value.response["ResponseMetadata"]["HTTPStatusCode"] == 501
    assert harness.classify(e.value)[0] == "product_gap"


def test_storage_cap(s3, monkeypatch):
    monkeypatch.setattr(s3store, "MAX_TOTAL", 1000)
    with pytest.raises(ClientError) as e:
        s3.put_object(Bucket="t", Key="big", Body=b"x" * 2000)
    assert e.value.response["Error"]["Code"] == "SlowDown"
