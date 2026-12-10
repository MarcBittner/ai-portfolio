"""Pairs of Lambda handlers (as reported, and fixed) run against in-memory stand-ins for AWS."""
import json
import pickle
import sqlite3
from urllib.parse import urlparse


class Cloud:
    def __init__(self):
        self.logs: list[str] = []
        self.receipts = {"r-100": {"owner": "user-ana", "total": "42.10", "card_last4": "4417"},
                         "r-200": {"owner": "user-ben", "total": "18.75", "card_last4": "9032"}}
        self.objects = {"statements/store-7/may.csv": "store-7 sales", "statements/store-9/may.csv": "store-9 sales"}
        self.urls = {"https://hooks.partner.example/ping": "pong",
                     "http://169.254.169.254/latest/meta-data/iam/security-credentials/": "role-credentials"}
        self.db = sqlite3.connect(":memory:")
        self.db.executescript("create table offers(name text, hidden int);"
                              "insert into offers values('coffee 5%',0),('fuel 10c',0),('unannounced partner deal',1);")

    def get_receipt(self, rid):
        return self.receipts.get(rid)

    def get_object(self, key):
        return self.objects.get(key)

    def fetch(self, url):
        return self.urls.get(url, "")

    def log(self, line):
        self.logs.append(line)


def reply(code, body):
    return {"statusCode": code, "body": json.dumps(body)}


def get_receipt(event, cloud):
    rid = event["pathParameters"]["id"]
    receipt = cloud.get_receipt(rid)
    if not receipt:
        return reply(404, "not found")
    return reply(200, receipt)


def get_receipt_fixed(event, cloud):
    rid = event["pathParameters"]["id"]
    caller = event["requestContext"]["authorizer"]["claims"]["sub"]
    receipt = cloud.get_receipt(rid)
    if not receipt or receipt["owner"] != caller:
        return reply(404, "not found")
    return reply(200, receipt)


def search_offers(event, cloud):
    q = event["queryStringParameters"]["q"]
    sql = f"select name from offers where hidden = 0 and name like '%{q}%'"
    return reply(200, [r[0] for r in cloud.db.execute(sql)])


def search_offers_fixed(event, cloud):
    q = event["queryStringParameters"]["q"]
    sql = "select name from offers where hidden = 0 and name like ?"
    return reply(200, [r[0] for r in cloud.db.execute(sql, (f"%{q}%",))])


def download_statement(event, cloud):
    key = event["queryStringParameters"]["key"]
    body = cloud.get_object(key)
    return reply(200, body) if body else reply(404, "not found")


def download_statement_fixed(event, cloud):
    store = event["requestContext"]["authorizer"]["claims"]["store_id"]
    name = event["queryStringParameters"]["key"].rsplit("/", 1)[-1]
    body = cloud.get_object(f"statements/{store}/{name}")
    return reply(200, body) if body else reply(404, "not found")


def test_webhook(event, cloud):
    url = json.loads(event["body"])["url"]
    return reply(200, cloud.fetch(url))


ALLOWED_HOSTS = {"hooks.partner.example"}


def test_webhook_fixed(event, cloud):
    url = json.loads(event["body"])["url"]
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
        return reply(400, "host not allowed")
    return reply(200, cloud.fetch(url))


def start_payout(event, cloud):
    cloud.log(f"payout request {json.dumps(event)}")
    return reply(202, "queued")


def start_payout_fixed(event, cloud):
    cloud.log(f"payout request id={event['requestContext']['requestId']}")
    return reply(202, "queued")


def load_report_cache(event, cloud):
    state = pickle.loads(bytes.fromhex(event["cache_hex"]))
    return reply(200, state["rows"])


def load_report_cache_fixed(event, cloud):
    state = json.loads(bytes.fromhex(event["cache_hex"]))
    return reply(200, state["rows"])
