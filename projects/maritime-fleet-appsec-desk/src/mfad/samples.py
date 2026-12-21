"""Synthetic sample repository for the whitebox review and the CI scanner model. Nothing here is real code."""

from __future__ import annotations

SOURCE_REPO: dict[str, str] = {
    "services/voyage_plan/api.py": '''"""Voyage planning API (synthetic sample)."""
import os

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse

from .db import authorize_fleet, connect

app = FastAPI()
BASE_DIR = "/srv/voyage-files"
MODEL_QUERY = "SELECT id, fleet, name FROM voyages WHERE active = 1"


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/voyages/search")
def search(request: Request):
    q = request.query_params.get("q", "")
    conn = connect()
    sql = "SELECT id, fleet, name FROM voyages WHERE name LIKE '%" + q + "%'"
    return {"rows": conn.execute(sql).fetchall()}


@app.get("/voyages/{voyage_id}")
def get_voyage(voyage_id: str, request: Request):
    conn = connect()
    row = conn.execute("SELECT id, fleet, name, route FROM voyages WHERE id = ?", (voyage_id,)).fetchone()
    return {"voyage": row}


@app.get("/voyages/export")
def export(request: Request):
    name = request.query_params.get("file", "plan.txt")
    path = os.path.join(BASE_DIR, name)
    return FileResponse(path)


@app.get("/vessels/{vessel_id}")
def get_vessel(vessel_id: str, request: Request):
    authorize_fleet(request.state.caller, vessel_id)
    return {"vessel": vessel_id}


@app.get("/voyages/active")
def active_voyages():
    conn = connect()
    return {"rows": conn.execute(MODEL_QUERY).fetchall()}
''',
    "services/fleet_command/relay.py": '''"""Fleet command relay (synthetic sample)."""
import logging
import subprocess

import jwt
import requests
from fastapi import FastAPI, Request

app = FastAPI()
logger = logging.getLogger(__name__)
SIGNING_KEY = "fleet_live_7bc4e0a1d9f24c83b6aa0d6f1e2c9b40"


def decode_caller(token):
    return jwt.decode(token, options={"verify_signature": False, "algorithms": ["none"]})


@app.post("/commands/notify")
def notify_ops(request: Request):
    url = request.json().get("callback_url")
    resp = requests.post(url, json={"event": "command-queued"}, timeout=5)
    return {"status": resp.status_code}


@app.post("/agents/restart")
def restart_agent(request: Request):
    host = request.query_params.get("host", "")
    cmd = f"ssh edge@{host} 'systemctl restart fleet-agent'"
    result = subprocess.run(cmd, shell=True, capture_output=True)
    return {"code": result.returncode}


@app.get("/commands/clock")
def clock():
    return {"time": subprocess.run(["date", "-u"], capture_output=True, text=True).stdout}


@app.get("/commands/relay")
def relay_status(request: Request):
    headers = request.headers
    logger.info("relay headers: %s", headers.get("Authorization"))
    return {"ok": True, "fleet": decode_caller(headers.get("Authorization", "")).get("fleet")}
''',
    "services/telemetry_ingest/ingest.py": '''"""Telemetry ingest (synthetic sample)."""
import pickle

from fastapi import FastAPI, Request

app = FastAPI()
MAX_BATCH = 500


@app.post("/telemetry/import")
async def import_batch(request: Request):
    body = await request.body()
    batch = pickle.loads(body)
    return {"accepted": len(batch)}


@app.get("/health")
def health():
    return {"ok": True}
''',
    "edge_agent/sync.py": '''"""Vessel edge agent sync loop (synthetic sample)."""
import json

import requests

UPLINK_URL = "https://uplink.fleet.example/telemetry"
BATCH_LIMIT = 200


def send_batch(batch):
    payload = json.dumps(batch[:BATCH_LIMIT])
    return requests.post(UPLINK_URL, data=payload, timeout=10, verify=False)


def load_spool(path):
    with open(path) as handle:
        return json.load(handle)
''',
}

FIXTURE_SOURCE = '''from subprocess import run


def fixture_helper():
    return run(["echo", "fixture"])
'''

DOCS_SETUP = '''# Fleet services setup

Export the device token before running the edge agent locally:

    FLEET_TOKEN=your_token_here ./run_local.sh
'''

SETTINGS_SOURCE = '''"""Runtime settings (synthetic sample)."""
UPLINK_URL = "https://uplink.fleet.example/telemetry"
DEVICE_TOKEN = "fleet_test_4d8a92c07be14f6aa5d0c3b9e7f21a68"
RETRY_LIMIT = 3
'''

REQUIREMENTS = '''fastapi==0.115.0
uvicorn==0.30.6
ais-parser==1.2.0
--extra-index-url https://pypi.internal.example/simple
pytest-helper==0.9.0
'''


def line_of(file: str, needle: str) -> int:
    matches = SOURCE_REPO[file].splitlines()
    for i, line in enumerate(matches, 1):
        if needle in line:
            return i
    raise KeyError(f"{needle!r} not in {file}")


def line_in(text: str, needle: str) -> int:
    for i, line in enumerate(text.splitlines(), 1):
        if needle in line:
            return i
    raise KeyError(f"{needle!r} not in text")
