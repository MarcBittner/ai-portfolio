"""Lambda entry points for the Terraform module: API Gateway -> SQS -> worker -> DynamoDB,
Bedrock Converse as the provider. boto3 ships with the Lambda runtime. Not applied to a
live account; tests drive these handlers with fake clients."""
from __future__ import annotations

import json
import os
import time
import uuid

from llmslice import corpus, guard, router


def _client(name: str):
    import boto3

    return boto3.client(name)


def api_handler(event: dict, _ctx=None, sqs=None, ddb=None) -> dict:
    sqs, ddb = sqs or _client("sqs"), ddb or _client("dynamodb")
    user = event["requestContext"]["authorizer"]["jwt"]["claims"]["sub"]
    try:
        question = str(json.loads(event.get("body") or "{}")["question"]).strip()
    except (ValueError, KeyError, TypeError):
        return {"statusCode": 400, "body": '{"error":"question required"}'}
    hits = guard.inspect(question)
    if not question or hits:
        return {"statusCode": 400, "body": json.dumps({"error": "rejected", "rules": hits})}
    jid = uuid.uuid4().hex
    safe, _ = guard.redact(question)
    ddb.put_item(TableName=os.environ["JOBS_TABLE"], Item={
        "pk": {"S": f"{user}#{jid}"}, "status": {"S": "queued"}, "expires": {"N": str(int(time.time()) + 7 * 86400)}})
    sqs.send_message(QueueUrl=os.environ["QUEUE_URL"], MessageBody=json.dumps({"pk": f"{user}#{jid}", "question": safe}))
    return {"statusCode": 202, "body": json.dumps({"job": jid})}


def worker_handler(event: dict, _ctx=None, bedrock=None, ddb=None) -> dict:
    bedrock, ddb = bedrock or _client("bedrock-runtime"), ddb or _client("dynamodb")
    failures = []
    for rec in event["Records"]:
        try:
            _work(json.loads(rec["body"]), bedrock, ddb)
        except Exception as e:  # noqa: BLE001 - report so only this message is redelivered
            print(json.dumps({"error": type(e).__name__, "message_id": rec["messageId"]}))
            failures.append({"itemIdentifier": rec["messageId"]})
    return {"batchItemFailures": failures}


def _work(msg: dict, bedrock, ddb) -> None:
    docs = corpus.retrieve(msg["question"])
    answer, model, cost, in_t, out_t = "", "none", 0.0, 0, 0
    if docs:
        route = router.pick(msg["question"])[0]
        model_id = os.environ["SMALL_MODEL_ID" if route is router.SMALL else "LARGE_MODEL_ID"]
        out = bedrock.converse(
            modelId=model_id, system=[{"text": router.SYSTEM}],
            messages=[{"role": "user", "content": [{"text": router.prompt_for(msg["question"], docs)}]}],
            inferenceConfig={"maxTokens": router.MAX_OUTPUT_TOKENS})
        text = out["output"]["message"]["content"][0]["text"]
        in_t, out_t = out["usage"]["inputTokens"], out["usage"]["outputTokens"]
        cost, model = router.cost_usd(route, in_t, out_t), model_id
        answer = text if router.guard_output(text, docs) else router.template_answer(docs)
    ddb.update_item(
        TableName=os.environ["JOBS_TABLE"], Key={"pk": {"S": msg["pk"]}},
        UpdateExpression="SET #s = :s, answer = :a, model = :m, cost_usd = :c",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":s": {"S": "done" if docs else "abstained"}, ":a": {"S": answer},
                                   ":m": {"S": model}, ":c": {"N": f"{cost:.8f}"}})
    print(json.dumps({"_aws": {"Timestamp": int(time.time() * 1000), "CloudWatchMetrics": [
        {"Namespace": "llmslice", "Dimensions": [[]], "Metrics": [{"Name": "CostUSD"}, {"Name": "OutputTokens"}]}]},
        "CostUSD": cost, "OutputTokens": out_t, "InputTokens": in_t, "model": model}))
