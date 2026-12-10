import json
import pickle

from findfix import handlers as h


def _claims(**c):
    return {"requestContext": {"requestId": "req-1", "authorizer": {"claims": c}}}


SERVICES = {
    "receipts-api": {"team": "Consumer app", "reach": "internet", "data": "payment", "iam": ["dynamodb:GetItem on receipts"]},
    "offers-api": {"team": "Offers", "reach": "internet", "data": "business", "iam": ["snowflake read role"]},
    "merchant-portal": {"team": "Merchant web", "reach": "internet", "data": "business", "iam": ["s3:* on *"]},
    "partner-hooks": {"team": "Integrations", "reach": "internet", "data": "business", "iam": ["secretsmanager:GetSecretValue on *"]},
    "payouts-worker": {"team": "Payments", "reach": "authenticated", "data": "payment", "iam": ["sqs:SendMessage on payouts"]},
    "nightly-reports": {"team": "Data", "reach": "internal", "data": "none", "iam": ["s3:GetObject on report-cache"]},
}

# attack/legit are events; leak is text that appears in the output only when the attack worked
FINDINGS = [
    {"id": "F-01", "title": "Any signed-in user can read any receipt", "kind": "missing-owner-check", "service": "receipts-api",
     "sources": ["annual pentest (said Medium)", "code review comment"], "scanner": "medium",
     "defect": "The handler looks up the receipt by the id in the URL and never compares its owner with the caller.",
     "fix": "Read the caller from the authorizer claims and return 404 unless the receipt belongs to them.",
     "before": h.get_receipt, "after": h.get_receipt_fixed,
     "attack": {"pathParameters": {"id": "r-200"}, **_claims(sub="user-ana")}, "attack_says": "user-ana asks for user-ben's receipt r-200",
     "legit": {"pathParameters": {"id": "r-100"}, **_claims(sub="user-ana")}, "legit_has": "4417", "leak": "9032"},
    {"id": "F-02", "title": "SQL injection in offer search", "kind": "sql-string-building", "service": "offers-api",
     "sources": ["code scanning (said High)"], "scanner": "high",
     "defect": "The search text is pasted into the SQL string, so a quote ends the string and the rest runs as SQL.",
     "fix": "Pass the search text as a bound parameter.",
     "before": h.search_offers, "after": h.search_offers_fixed,
     "attack": {"queryStringParameters": {"q": "' or 1=1 --"}}, "attack_says": "search text is  ' or 1=1 --",
     "legit": {"queryStringParameters": {"q": "coffee"}}, "legit_has": "coffee", "leak": "unannounced"},
    {"id": "F-03", "title": "Merchant can download another store's statement", "kind": "caller-chosen-object-key", "service": "merchant-portal",
     "sources": ["code scanning (said Medium)"], "scanner": "medium",
     "defect": "The S3 key comes straight from the query string, and the role allows s3:* on every bucket.",
     "fix": "Build the key from the caller's store id plus the file name only. Narrow the role to s3:GetObject on statements/*.",
     "before": h.download_statement, "after": h.download_statement_fixed,
     "attack": {"queryStringParameters": {"key": "statements/store-9/may.csv"}, **_claims(store_id="store-7")}, "attack_says": "store-7 asks for store-9's file",
     "legit": {"queryStringParameters": {"key": "statements/store-7/may.csv"}, **_claims(store_id="store-7")}, "legit_has": "store-7 sales", "leak": "store-9 sales"},
    {"id": "F-04", "title": "Webhook tester fetches any URL (SSRF)", "kind": "unrestricted-fetch", "service": "partner-hooks",
     "sources": ["code scanning (said Medium)", "annual pentest (said High)"], "scanner": "high",
     "defect": "The function fetches whatever URL the caller sends, including addresses only the function can reach.",
     "fix": "Require https and an allow-listed host before fetching.",
     "before": h.test_webhook, "after": h.test_webhook_fixed,
     "attack": {"body": json.dumps({"url": "http://169.254.169.254/latest/meta-data/iam/security-credentials/"})}, "attack_says": "url points at the cloud metadata address",
     "legit": {"body": json.dumps({"url": "https://hooks.partner.example/ping"})}, "legit_has": "pong", "leak": "role-credentials"},
    {"id": "F-05", "title": "Payout handler logs the whole request, token included", "kind": "whole-event-logged", "service": "payouts-worker",
     "sources": ["code review comment"], "scanner": "low",
     "defect": "The whole event is written to the logs, so the Authorization header is stored in plain text.",
     "fix": "Log the request id only.",
     "before": h.start_payout, "after": h.start_payout_fixed,
     "attack": {"headers": {"Authorization": "Bearer tok-SECRET"}, **_claims(sub="user-ana")}, "attack_says": "a normal request that carries a bearer token",
     "legit": {**_claims(sub="user-ana")}, "legit_has": "queued", "leak": "tok-SECRET"},
    {"id": "F-06", "title": "pickle.loads in the nightly report job", "kind": "unsafe-deserialization", "service": "nightly-reports",
     "sources": ["code scanning (said Critical)"], "scanner": "critical",
     "defect": "pickle runs code while loading. Today only the job itself writes this cache, so no outsider can reach it.",
     "fix": "Store the cache as JSON.",
     "before": h.load_report_cache, "after": h.load_report_cache_fixed,
     "attack": {"cache_hex": pickle.dumps({"rows": "loaded-by-pickle"}).hex()}, "attack_says": "a pickle file is placed in the cache",
     "legit": {"cache_hex": json.dumps({"rows": 12}).encode().hex()}, "legit_before": {"cache_hex": pickle.dumps({"rows": 12}).hex()},
     "legit_has": "12", "leak": "loaded-by-pickle"},
]

CHECK_SAMPLE = '''def handler(event, cloud):
    user = event["queryStringParameters"]["user"]
    rows = cloud.db.execute("select * from points where user = '" + user + "'")
    print(event)
    return {"statusCode": 200, "body": str(list(rows))}
'''
