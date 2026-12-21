from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from igld import __version__, gate, graphql, pipeline, sim

STATIC = Path(__file__).parent / "static"
app = FastAPI(title="integration-go-live-desk", version=__version__)


class GateIn(BaseModel):
    customer: str = "distributor"
    scenario: str = "duplicates"
    policy: str = "hardened"
    idp: str = "okta-saml-ok"


class RunIn(BaseModel):
    scenario: str = "clean"
    policy: str = "hardened"


class GqlIn(BaseModel):
    query: str


def _known(value: str, allowed, what: str):
    if value not in allowed:
        raise HTTPException(404, f"unknown {what}")


@app.get("/health")
def health():
    return {"status": "ok", "version": __version__}


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.get("/api/catalog")
def catalog():
    return {"customers": {k: {"name": v["name"], "systems": v["systems"], "go_live": v["go_live"]} for k, v in sim.CUSTOMERS.items()},
            "systems": sim.SYSTEMS, "scenarios": sim.SCENARIOS, "policies": pipeline.POLICIES,
            "idp": {k: v["label"] for k, v in sim.IDP_CASES.items()}}


@app.get("/api/handoff/{customer}")
def handoff(customer: str):
    _known(customer, sim.CUSTOMERS, "customer")
    return gate.plan(customer)


@app.post("/api/run")
def run(body: RunIn):
    _known(body.scenario, sim.SCENARIOS, "scenario")
    _known(body.policy, pipeline.POLICIES, "policy")
    return pipeline.run(body.scenario, body.policy)


@app.post("/api/gate")
def go_live(body: GateIn):
    _known(body.customer, sim.CUSTOMERS, "customer")
    _known(body.scenario, sim.SCENARIOS, "scenario")
    _known(body.policy, pipeline.POLICIES, "policy")
    _known(body.idp, sim.IDP_CASES, "identity case")
    return gate.decide(body.customer, body.scenario, body.policy, body.idp)


@app.post("/api/graphql")
def gql(body: GqlIn):
    return graphql.execute(body.query)


@app.post("/api/webhook")
def webhook(event: dict, x_signature: str = Header(default="")):
    """Live receiver: accepts an event only when the HMAC over id|order|seq|type matches."""
    try:
        want = sim.sign(f"{event['id']}|{event['order']}|{event['seq']}|{event['type']}")
    except KeyError as e:
        raise HTTPException(422, f"missing field {e.args[0]}") from e
    if not pipeline.hmac.compare_digest(x_signature, want):
        raise HTTPException(401, "signature mismatch")
    return {"accepted": event["id"]}


@app.get("/api/webhook/sample")
def sample():
    e = next(x for x in sim.events("clean") if x["type"] == "order.created")
    return {"event": {k: e[k] for k in ("id", "order", "seq", "type", "payload")}, "signature": e["sig"]}
