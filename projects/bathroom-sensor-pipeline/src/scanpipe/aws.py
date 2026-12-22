"""S3 and SQS adapters for the AWS deployment described in infra/. The public demo uses PostgreSQL instead."""

import json
import logging


class S3ImageStore:
    def __init__(self, client, bucket: str, kms_key: str):
        self.client, self.bucket, self.kms_key = client, bucket, kms_key

    def put(self, key: str, body: bytes) -> None:
        self.client.put_object(
            Bucket=self.bucket, Key=key, Body=body, ContentType="image/png",
            ServerSideEncryption="aws:kms", SSEKMSKeyId=self.kms_key,
        )


class SqsQueue:
    def __init__(self, client, url: str):
        self.client, self.url = client, url

    def send(self, body: dict) -> None:
        self.client.send_message(QueueUrl=self.url, MessageBody=json.dumps(body, sort_keys=True))

    def consume(self, handler, batch: int = 10) -> int:
        """Delete only after the handler succeeds; SQS redelivers the rest and dead-letters repeat failures."""
        reply = self.client.receive_message(QueueUrl=self.url, MaxNumberOfMessages=batch, WaitTimeSeconds=10)
        done = 0
        for message in reply.get("Messages", []):
            try:
                handler(json.loads(message["Body"]))
            except Exception:
                logging.getLogger(__name__).exception("scan message left for redelivery")
                continue
            self.client.delete_message(QueueUrl=self.url, ReceiptHandle=message["ReceiptHandle"])
            done += 1
        return done
