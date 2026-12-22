from ipaddress import IPv4Address
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import engine
from .lab import CASES, DEVICES
from .model import Flow, Policy
from .parsers import PARSERS

STATIC = Path(__file__).parent / "static"
MAX_CONFIG = 20_000

app = FastAPI(title="Firewall config test bench")


class Configs(BaseModel):
    configs: dict[str, str] = Field(default_factory=dict)


class Packet(Configs):
    capture: str = Field("", max_length=500)
    src: str = ""
    dst: str = ""
    proto: Literal["tcp", "udp", "icmp"] = "tcp"
    port: int = Field(0, ge=0, le=65535)


class Device(BaseModel):
    vendor: str
    config: str


def read(vendor: str, config: str) -> Policy:
    if vendor not in PARSERS:
        raise HTTPException(404, f"unknown device type '{vendor}'")
    if len(config) > MAX_CONFIG:
        raise HTTPException(413, f"config is over {MAX_CONFIG} characters")
    return PARSERS[vendor](config)


def run_device(vendor: str, config: str) -> tuple[Policy, list[dict], list[dict]]:
    policy = read(vendor, config)
    results = []
    for name, src, dst, port, expect in CASES:
        decision = engine.decide(policy, Flow(IPv4Address(src), IPv4Address(dst), "tcp", port))
        results.append(
            {
                "name": name,
                "packet": f"{src} to {dst} tcp/{port}",
                "src": src,
                "dst": dst,
                "port": port,
                "expect": expect,
                "decision": decision,
                "status": engine.status(decision, expect),
            }
        )
    return policy, results, engine.rule_order(policy)


def show_rule(rule) -> dict:
    def nets(items: list) -> str:
        return ", ".join("any" if n.prefixlen == 0 else str(n) for n in items)

    def services(items: list) -> str:
        out = []
        for proto, low, high in items:
            ports = "" if (low, high) == (0, 65535) else f"/{low}" if low == high else f"/{low}-{high}"
            out.append("any" if proto == "ip" and not ports else proto + ports)
        return ", ".join(out)

    return {
        "name": rule.name,
        "line": rule.line,
        "action": rule.action,
        "source": nets(rule.src),
        "destination": nets(rule.dst),
        "service": services(rule.services),
        "enabled": rule.enabled,
        "unknown": rule.unknown,
        "notes": rule.notes,
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/lab")
def lab() -> dict:
    return {"devices": [{"vendor": k, "name": n, "config": c} for k, (n, c) in DEVICES.items()]}


@app.post("/api/run")
def run(body: Configs) -> dict:
    out = {}
    for vendor, config in body.configs.items():
        policy, results, findings = run_device(vendor, config)
        out[vendor] = {
            "rules": [show_rule(r) for r in policy.rules],
            "unread": policy.unread,
            "results": results,
            "findings": findings,
        }
    return out


@app.post("/api/trace")
def trace(body: Packet) -> dict:
    try:
        if body.capture.strip():
            flow = engine.read_capture(body.capture)
        else:
            flow = Flow(IPv4Address(body.src.strip()), IPv4Address(body.dst.strip()), body.proto, body.port)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return {
        "packet": {"src": str(flow.src), "dst": str(flow.dst), "proto": flow.proto, "port": flow.port},
        "devices": {v: engine.decide(read(v, c), flow) for v, c in body.configs.items()},
    }


@app.post("/api/note")
def note(body: Device) -> dict:
    policy, results, findings = run_device(body.vendor, body.config)
    return {"note": engine.support_note(DEVICES[body.vendor][0], policy, results, findings)}
