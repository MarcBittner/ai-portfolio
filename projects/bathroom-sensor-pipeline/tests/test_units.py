import json

import boto3
import pytest
from botocore.stub import Stubber

from scanpipe import contracts, rules
from scanpipe.aws import S3ImageStore, SqsQueue


def client(service):
    return boto3.client(service, region_name="us-west-2", aws_access_key_id="x", aws_secret_access_key="x")


def test_messy_numbers_are_cleaned_and_bad_ones_rejected():
    clean = contracts.clean_features({"specific_gravity": "1,020", "blood_index": "0.1", "turbidity": 0.2})
    assert clean == {"specific_gravity": 1.02, "blood_index": 0.1, "turbidity": 0.2, "bowel": False}
    with pytest.raises(contracts.Rejected):
        contracts.clean_features({"specific_gravity": 9, "blood_index": 0, "turbidity": 0})


def test_one_concentrated_sample_is_not_dehydration():
    scan = {"specific_gravity": 1.031, "blood_index": 0.0, "turbidity": 0.1}
    assert rules.from_scans([scan]) == []
    assert [s for s, _ in rules.from_scans([scan] * 3)] == ["dehydration"]


def test_images_are_written_encrypted():
    s3 = client("s3")
    with Stubber(s3) as stub:
        stub.add_response("put_object", {}, {"Bucket": "b", "Key": "scans/a.png", "Body": b"1", "ContentType": "image/png",
                                             "ServerSideEncryption": "aws:kms", "SSEKMSKeyId": "k"})
        S3ImageStore(s3, "b", "k").put("scans/a.png", b"1")
        stub.assert_no_pending_responses()


def test_sqs_deletes_only_what_was_processed():
    sqs = client("sqs")
    messages = [{"Body": json.dumps({"n": n}), "ReceiptHandle": f"r{n}"} for n in (1, 2)]

    def handler(body):
        if body["n"] == 1:
            raise RuntimeError("boom")

    with Stubber(sqs) as stub:
        stub.add_response("receive_message", {"Messages": messages},
                          {"QueueUrl": "u", "MaxNumberOfMessages": 10, "WaitTimeSeconds": 10})
        stub.add_response("delete_message", {}, {"QueueUrl": "u", "ReceiptHandle": "r2"})
        assert SqsQueue(sqs, "u").consume(handler) == 1
        stub.assert_no_pending_responses()
