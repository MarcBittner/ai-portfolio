import json
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from moto import mock_aws
from pydantic import BaseModel, Field

from . import aws, chart, handlers, sample
from .catalog import ALLERGENS, UNMAPPED_AT_START

STATIC = Path(__file__).parent / "static"
LOCK = threading.RLock()
_emulator = None
_sequence = 0


def reset() -> None:
    """Start a fresh in-process AWS emulator; this demo never talks to a real AWS account."""
    global _emulator, _sequence
    with LOCK:
        if _emulator is not None:
            _emulator.stop()
        for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY"):
            os.environ[name] = "emulator"
        _emulator = mock_aws()
        _emulator.start()
        _sequence = 0
        aws.create_resources()
        table = aws.table()
        for mrn, (name, born) in sample.PATIENTS.items():
            table.put_item(Item={"pk": "PATIENTS", "sk": mrn, "name": name})
            table.put_item(Item={"pk": f"PAT#{mrn}", "sk": "PROFILE", "name": name, "birth_date": born})
        for index, (mrn, date, text) in enumerate(sample.NOTES):
            table.put_item(Item={"pk": f"PAT#{mrn}", "sk": f"NOTE#{index}", "date": date, "text": text})
        for code in ALLERGENS:
            if code not in UNMAPPED_AT_START:
                table.put_item(Item={"pk": "MAP", "sk": f"CODE#{code}"})
        for message in sample.HISTORY:
            receive(message)
        drain()


def receive(body: str) -> dict:
    global _sequence
    response = handlers.ingest({"body": body})
    if response["statusCode"] == 202:
        key = json.loads(response["body"])["key"]
        _sequence += 1
        aws.table().put_item(Item={"pk": "LOG", "sk": key, "order": _sequence})
        handlers._set_status(key, status="queued", detail="waiting for the worker")
    return response


def drain() -> int:
    """Stand in for the SQS event source mapping: deliver, delete successes, let failures redeliver."""
    sqs = aws.client("sqs")
    url = aws.queue_url(aws.QUEUE)
    delivered = 0
    for _ in range(200):
        batch = sqs.receive_message(QueueUrl=url, MaxNumberOfMessages=10).get("Messages", [])
        if not batch:
            break
        event = {"Records": [{"messageId": m["MessageId"], "body": m["Body"]} for m in batch]}
        failed = {f["itemIdentifier"] for f in handlers.worker(event)["batchItemFailures"]}
        for message in batch:
            if message["MessageId"] not in failed:
                sqs.delete_message(QueueUrl=url, ReceiptHandle=message["ReceiptHandle"])
                delivered += 1
    return delivered


@asynccontextmanager
async def lifespan(_app: FastAPI):
    reset()
    yield


app = FastAPI(title="Allergy lab results pipeline", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.post("/api/lab-results", status_code=202)
async def lab_results(request: Request):
    """Same handler API Gateway would invoke; the body is one HL7 v2 message or FHIR bundle."""
    raw = await request.body()
    if len(raw) > handlers.MAX_BYTES:
        raise HTTPException(413, "message too large")
    with LOCK:
        if len(chart.query("LOG")) >= 100:
            raise HTTPException(429, "demo limit reached; press Reset sample data")
        response = receive(raw.decode("utf-8", "replace"))
        drain()
    return JSONResponse(json.loads(response["body"]), status_code=response["statusCode"])


@app.post("/api/demo/batch")
def demo_batch():
    with LOCK:
        reset()
        for message in sample.batch():
            receive(message)
            # One at a time, so the list reads in arrival order and the resend meets an already filed message.
            drain()
    return state()


@app.post("/api/demo/reset")
def demo_reset():
    reset()
    return state()


@app.get("/api/state")
def state():
    with LOCK:
        log = {i["sk"]: int(i["order"]) for i in chart.query("LOG")}
        messages = []
        for item in chart.query("MSG"):
            messages.append({**item, "key": item["sk"], "order": log.get(item["sk"], 0)})
        for m in messages:
            del m["pk"], m["sk"]
        messages.sort(key=lambda m: m["order"])
        attributes = aws.client("sqs").get_queue_attributes(
            QueueUrl=aws.queue_url(aws.DLQ), AttributeNames=["ApproximateNumberOfMessages"]
        )["Attributes"]
        return {
            "messages": messages,
            "dead_letter_depth": int(attributes["ApproximateNumberOfMessages"]),
            "patients": chart.patients(),
            "summary": chart.clinic_summary(),
            "allergens": {code: name for code, (name, _) in ALLERGENS.items()},
        }


class Mapping(BaseModel):
    code: str = Field(max_length=16)


@app.post("/api/mappings")
def map_code(mapping: Mapping):
    """Confirm a local code, then redrive the dead-letter queue back to the worker."""
    if mapping.code not in ALLERGENS:
        raise HTTPException(422, "unknown allergen code")
    with LOCK:
        aws.table().put_item(Item={"pk": "MAP", "sk": f"CODE#{mapping.code}"})
        sqs = aws.client("sqs")
        dead = aws.queue_url(aws.DLQ)
        held = []
        for _ in range(20):
            got = sqs.receive_message(QueueUrl=dead, MaxNumberOfMessages=10, VisibilityTimeout=30).get("Messages", [])
            if not got:
                break
            held += got
        replayed = 0
        for message in held:
            key = json.loads(message["Body"])["key"]
            item = aws.table().get_item(Key={"pk": "MSG", "sk": key}).get("Item", {})
            if item.get("unmapped_code") == mapping.code:
                sqs.send_message(QueueUrl=aws.queue_url(aws.QUEUE), MessageBody=message["Body"])
                sqs.delete_message(QueueUrl=dead, ReceiptHandle=message["ReceiptHandle"])
                replayed += 1
            else:
                sqs.change_message_visibility(QueueUrl=dead, ReceiptHandle=message["ReceiptHandle"], VisibilityTimeout=0)
        drain()
    return {"replayed": replayed, **state()}


@app.get("/api/patients/{mrn}")
def patient(mrn: str):
    with LOCK:
        record = chart.chart(mrn)
    if record is None:
        raise HTTPException(404, "no such patient")
    return record


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=300)


@app.post("/api/patients/{mrn}/ask")
def ask(mrn: str, body: Question):
    return chart.ask(patient(mrn), body.question)
