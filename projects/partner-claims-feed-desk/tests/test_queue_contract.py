import boto3
import pytest
from moto import mock_aws

from pcf.queue import LocalQueue, SqsQueue


@pytest.fixture(params=["local", "sqs"])
def queue(request, monkeypatch):
    if request.param == "local":
        yield LocalQueue(max_receives=2, visibility=0)
        return
    for var in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
        monkeypatch.setenv(var, "test")
    with mock_aws():
        sqs = boto3.client("sqs", region_name="us-east-1")
        dlq = sqs.create_queue(QueueName="dlq")["QueueUrl"]
        arn = sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
        url = sqs.create_queue(QueueName="q", Attributes={"VisibilityTimeout": "0", "RedrivePolicy": f'{{"deadLetterTargetArn":"{arn}","maxReceiveCount":2}}'})["QueueUrl"]
        yield SqsQueue(sqs, url, dlq)


def test_acknowledged_message_is_gone(queue):
    queue.send({"n": 1})
    msg = queue.receive()
    assert (msg.body, msg.receives) == ({"n": 1}, 1)
    queue.delete(msg.receipt)
    assert queue.receive() is None


def test_unacknowledged_message_dead_letters_and_redrives(queue):
    queue.send({"n": 2})
    for attempt in (1, 2):
        msg = queue.receive()
        assert msg.receives == attempt
        queue.retry(msg.receipt, 0)
    assert queue.receive() is None
    assert queue.dead_letters() == [{"n": 2}]
    assert queue.redrive() == 1
    assert queue.receive().body == {"n": 2}
