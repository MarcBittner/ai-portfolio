import boto3
from botocore.config import Config

BUCKET = "allergy-raw-messages"
TABLE = "allergy-chart"
QUEUE = "allergy-lab-results"
DLQ = "allergy-lab-results-dlq"
MAX_RECEIVES = 3

_config = Config(region_name="us-west-2", retries={"max_attempts": 3, "mode": "standard"})


def client(service: str):
    return boto3.client(service, config=_config)


def table():
    return boto3.resource("dynamodb", config=_config).Table(TABLE)


def queue_url(name: str) -> str:
    return client("sqs").get_queue_url(QueueName=name)["QueueUrl"]


def create_resources() -> None:
    """Local stand-in for template.yaml, used against the in-process emulator."""
    import json

    client("s3").create_bucket(Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "us-west-2"})
    client("dynamodb").create_table(
        TableName=TABLE,
        KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
        AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}],
        BillingMode="PAY_PER_REQUEST",
    )
    sqs = client("sqs")
    dlq = sqs.create_queue(QueueName=DLQ)["QueueUrl"]
    arn = sqs.get_queue_attributes(QueueUrl=dlq, AttributeNames=["QueueArn"])["Attributes"]["QueueArn"]
    policy = json.dumps({"deadLetterTargetArn": arn, "maxReceiveCount": MAX_RECEIVES})
    sqs.create_queue(QueueName=QUEUE, Attributes={"RedrivePolicy": policy, "VisibilityTimeout": "0"})
