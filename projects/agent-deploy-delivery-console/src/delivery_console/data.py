"""Three fictional customer engagements: call notes, the repository the agents work in, and the customer's cloud."""
from __future__ import annotations

CUSTOMERS: dict[str, dict] = {
    "marlow": {
        "id": "marlow",
        "name": "Marlow Freight",
        "tagline": "Shipment-status API, Python. A clean rollout to the customer's own AWS account.",
        "slug": "marlow-api",
        "notes": [
            {"id": "m1", "date": "2026-11-03", "who": "customer engineering lead",
             "text": "We want the shipment-status API running in our own AWS account. All data must stay in us-east-1."},
            {"id": "m2", "date": "2026-11-03", "who": "customer engineering lead",
             "text": "Never run fewer than two copies in production. Our cost center is CC-4410 and every resource "
                     "needs the owner and env tags."},
            {"id": "m3", "date": "2026-11-05", "who": "customer security",
             "text": "Production changes need sign-off from our platform lead before anything is applied."},
        ],
        "repo": {
            "requirements.txt": "fastapi==0.111.0\nuvicorn==0.30.1\nsqlalchemy==2.0.30\n",
            "Procfile": "web: uvicorn app.main:app --host 0.0.0.0 --port 8000\n",
            "app/main.py": (
                "import os\n\nfrom fastapi import FastAPI\n\napp = FastAPI()\n"
                'DB = os.environ["DATABASE_URL"]\nREGION = os.environ.get("APP_REGION", "local")\n\n\n'
                '@app.get("/healthz")\ndef healthz():\n    return {"ok": True}\n\n\n'
                '@app.get("/shipments/{sid}")\ndef shipment(sid: str):\n    return {"id": sid, "status": "in_transit"}\n'
            ),
        },
    },
    "quill": {
        "id": "quill",
        "name": "Quill Health",
        "tagline": "Patient-intake API, Node, EU data. The agent needs a private package registry and gets stuck.",
        "slug": "quill-intake",
        "notes": [
            {"id": "q1", "date": "2026-11-10", "who": "customer engineering lead",
             "text": "Patient data must stay in the EU, so everything runs in eu-west-1."},
            {"id": "q2", "date": "2026-11-10", "who": "customer engineering lead",
             "text": "Keep at least two copies running. Cost center CC-9027, tags owner and env on everything."},
            {"id": "q3", "date": "2026-11-12", "who": "customer security",
             "text": "Our records client lives on our private npm registry. The token is in our CI secret NPM_TOKEN "
                     "and must never end up in an image layer."},
            {"id": "q4", "date": "2026-11-12", "who": "customer security",
             "text": "Our platform lead approves every production apply."},
        ],
        "repo": {
            "package.json": '{"name":"quill-intake","dependencies":{"express":"4.19.2","@quill-internal/records":"2.3.1"},'
                            '"scripts":{"start":"node server.js"}}\n',
            "package-lock.json": '{"lockfileVersion":3}\n',
            ".npmrc": "@quill-internal:registry=https://npm.quill.example/\n",
            "server.js": (
                'const express = require("express");\nconst app = express();\n'
                "const KEY = process.env.RECORDS_API_KEY;\n"
                'app.get("/health", (req, res) => res.json({ ok: true }));\n'
                'app.get("/intake/:id", (req, res) => res.json({ id: req.params.id, state: "received" }));\n'
                "app.listen(process.env.PORT || 3000);\n"
            ),
        },
    },
    "tidewater": {
        "id": "tidewater",
        "name": "Tidewater Pay",
        "tagline": "Payments API, Python. Everything checks out, the deploy goes live, and the smoke test fails.",
        "slug": "tidewater-payments",
        "notes": [
            {"id": "t1", "date": "2026-11-17", "who": "customer engineering lead",
             "text": "Run it in us-east-1, at least two copies, cost center CC-3318, tags owner and env."},
            {"id": "t2", "date": "2026-11-17", "who": "customer platform team",
             "text": "Our platform team owns the shared load balancer and its target group tg-payments; "
                     "its health check calls /health and we do not change it without a ticket."},
            {"id": "t3", "date": "2026-11-19", "who": "customer security",
             "text": "Production applies need approval from our platform lead."},
        ],
        "repo": {
            "requirements.txt": "fastapi==0.111.0\nuvicorn==0.30.1\nasyncpg==0.29.0\n",
            "Procfile": "web: uvicorn app.main:app --host 0.0.0.0 --port 9000\n",
            "app/main.py": (
                "import os\n\nfrom fastapi import FastAPI\n\napp = FastAPI()\n"
                'DSN = os.environ["PAYMENTS_DSN"]\nLEDGER = os.environ["LEDGER_URL"]\n\n\n'
                '@app.get("/healthz")\ndef healthz():\n    return {"ok": True}\n\n\n'
                '@app.get("/payments/{pid}")\ndef payment(pid: str):\n    return {"id": pid, "state": "settled"}\n'
            ),
        },
    },
}


def get_customer(cid: str) -> dict:
    return CUSTOMERS[cid]


def summary(c: dict) -> dict:
    return {"id": c["id"], "name": c["name"], "tagline": c["tagline"]}
