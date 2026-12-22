"""AWS Lambda handlers: API Gateway -> ingest -> S3 + SQS -> worker -> DynamoDB."""

import json
import uuid
from decimal import Decimal

from botocore.exceptions import ClientError

from . import aws
from .catalog import ALLERGENS, ige_class
from .messages import Rejected, Report, parse

MAX_BYTES = 64_000


def _response(status: int, body: dict) -> dict:
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body)}


def ingest(event: dict, _context=None) -> dict:
    body = event.get("body") or ""
    if not body.strip() or len(body.encode()) > MAX_BYTES:
        return _response(400, {"error": f"send one HL7 v2 message or FHIR bundle of at most {MAX_BYTES} bytes"})
    key = f"raw/{uuid.uuid4().hex}"
    aws.client("s3").put_object(Bucket=aws.BUCKET, Key=key, Body=body.encode(), ServerSideEncryption="AES256")
    # Only the object key goes on the queue, so no patient data sits in the message.
    aws.client("sqs").send_message(QueueUrl=aws.queue_url(aws.QUEUE), MessageBody=json.dumps({"key": key}))
    return _response(202, {"key": key})


def _set_status(key: str, **fields) -> None:
    aws.table().put_item(Item={"pk": "MSG", "sk": key, **{k: v for k, v in fields.items() if v is not None}})


def process(key: str) -> None:
    text = aws.client("s3").get_object(Bucket=aws.BUCKET, Key=key)["Body"].read().decode()
    report = parse(text)
    try:
        _file(key, report)
    except Rejected as error:
        error.report = report
        raise


def _file(key: str, report: Report) -> None:
    table = aws.table()
    patient = table.get_item(Key={"pk": f"PAT#{report.mrn}", "sk": "PROFILE"}).get("Item")
    if patient is None:
        raise Rejected(f"no patient with record number {report.mrn}")
    if patient["birth_date"] != report.birth_date:
        raise Rejected(f"date of birth {report.birth_date} does not match the chart for {report.mrn}; not filed")

    mapped = {item["sk"].split("#", 1)[1] for item in table.query(**_prefix("MAP", "CODE#"))["Items"]}
    for code, _ in report.results:
        if code not in ALLERGENS or code not in mapped:
            raise Rejected(f"local test code '{code}' is not mapped to an allergen", code=code)

    try:
        table.put_item(
            Item={"pk": "SEEN", "sk": report.message_id, "key": key},
            ConditionExpression="attribute_not_exists(sk) OR #k = :k",
            ExpressionAttributeNames={"#k": "key"},
            ExpressionAttributeValues={":k": key},
        )
    except ClientError as error:
        if error.response["Error"]["Code"] != "ConditionalCheckFailedException":
            raise
        _set_status(key, status="duplicate", message_id=report.message_id, mrn=report.mrn, source=report.source,
                    detail="same message id already filed; nothing written twice")
        return

    for code, value in report.results:
        table.put_item(
            Item={
                "pk": f"PAT#{report.mrn}",
                "sk": f"RESULT#{code}#{report.collected}",
                "code": code,
                "collected": report.collected,
                "value": Decimal(str(value)),
                "ige_class": ige_class(value),
                "message_id": report.message_id,
            }
        )
    _set_status(key, status="stored", message_id=report.message_id, mrn=report.mrn, source=report.source,
                detail=f"{len(report.results)} results filed")


def _prefix(pk: str, prefix: str) -> dict:
    return {
        "KeyConditionExpression": "pk = :pk AND begins_with(sk, :p)",
        "ExpressionAttributeValues": {":pk": pk, ":p": prefix},
        "ConsistentRead": True,
    }


def worker(event: dict, _context=None) -> dict:
    """SQS batch handler. Failed records are reported so only they are redelivered."""
    failures = []
    for record in event["Records"]:
        key = json.loads(record["body"])["key"]
        try:
            process(key)
        except Rejected as error:
            seen = error.report
            _set_status(key, status="dead-letter", detail=str(error), unmapped_code=error.code,
                        message_id=seen and seen.message_id, source=seen and seen.source, mrn=seen and seen.mrn)
            failures.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failures}
