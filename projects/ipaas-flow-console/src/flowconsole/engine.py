"""Mapping engine: field mappings, lookup tables, whitelisted transforms and the run log."""
from __future__ import annotations

import csv
import io
import itertools
import xml.etree.ElementTree as ET
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from xml.sax.saxutils import escape

from .catalog import FLOWS, LOOKUPS, SAMPLES


class MappingError(Exception):
    def __init__(self, field_name: str, message: str):
        super().__init__(message)
        self.field = field_name
        self.message = message


def get_path(data: Any, path: str) -> Any:
    cur = data
    for part in path.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)] if part.isdigit() and int(part) < len(cur) else None
        elif isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
        if cur is None:
            return None
    return cur


def _money_cents(v: Any) -> int:
    return round(float(v) * 100)


TRANSFORMS = {
    "upper": lambda v: str(v).upper(),
    "trim": lambda v: str(v).strip(),
    "money_cents": _money_cents,
    "date_iso": lambda v: datetime.fromisoformat(str(v).replace("Z", "+00:00")).astimezone(UTC).strftime("%Y-%m-%d"),
    "int": int,
}


def apply_mapping(rule: dict, source: dict, lookups: dict[str, dict[str, str]]) -> Any:
    name = rule["target"]
    if "const" in rule:
        return rule["const"]
    if "join" in rule:
        parts = [get_path(source, p) for p in rule["join"]]
        if any(p in (None, "") for p in parts):
            raise MappingError(name, f"missing input for join {rule['join']}")
        return rule.get("sep", " ").join(str(p) for p in parts)
    value = get_path(source, rule["source"])
    if value in (None, ""):
        if "default" in rule:
            return rule["default"]
        if rule.get("required", True):
            raise MappingError(name, f"required field '{rule['source']}' is empty")
        return None
    if "lookup" in rule:
        table = lookups[rule["lookup"]]
        key = str(value)
        if key not in table:
            raise MappingError(name, f"no entry for '{key}' in lookup table '{rule['lookup']}'")
        value = table[key]
    for t in rule.get("transforms", []):
        try:
            value = TRANSFORMS[t](value)
        except (ValueError, TypeError) as exc:
            raise MappingError(name, f"transform '{t}' failed on {value!r}") from exc
    return value


def map_record(flow: dict, source: dict, lookups: dict[str, dict[str, str]]) -> dict:
    out: dict[str, Any] = {}
    for rule in flow["mappings"]:
        val = apply_mapping(rule, source, lookups)
        if val is not None:
            out[rule["target"]] = val
    lines = []
    for i, line in enumerate(get_path(source, flow["lines_from"]) or []) if flow.get("lines_from") else []:
        row = {}
        for rule in flow["line_mappings"]:
            try:
                val = apply_mapping(rule, line, lookups)
            except MappingError as exc:
                raise MappingError(f"lines[{i}].{exc.field}", exc.message) from exc
            if val is not None:
                row[rule["target"]] = val
        lines.append(row)
    if lines:
        out["lines"] = lines
    return out


def to_soap(flow: dict, rec: dict) -> str:
    body = "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in rec.items() if k != "lines")
    lines = "".join("<Line>" + "".join(f"<{k}>{escape(str(v))}</{k}>" for k, v in ln.items()) + "</Line>" for ln in rec.get("lines", []))
    return (
        '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>'
        f"<{flow['soap_action']}>{body}<Lines>{lines}</Lines></{flow['soap_action']}></soap:Body></soap:Envelope>"
    )


def parse_sftp_csv(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text.strip())))


def parse_xml_ack(text: str) -> dict:
    root = ET.fromstring(text)
    return {el.tag.split("}")[-1]: (el.text or "").strip() for el in root.iter() if len(el) == 0}


@dataclass
class Run:
    id: int
    flow: str
    trigger: str
    status: str
    at: str
    payload: dict
    output: Any = None
    wire: str | None = None
    error: dict | None = None
    steps: list[dict] = field(default_factory=list)
    retry_of: int | None = None


class Console:
    def __init__(self) -> None:
        self.lookups = deepcopy(LOOKUPS)
        self.runs: list[Run] = []
        self._ids = itertools.count(1)
        self.flow_on = {fid: True for fid in FLOWS}
        self.seen: set[tuple[str, str]] = set()

    def reset(self) -> None:
        self.__init__()

    def run(self, flow_id: str, payload: dict, retry_of: int | None = None) -> Run:
        flow = FLOWS[flow_id]
        run = Run(next(self._ids), flow_id, flow["trigger"], "ok", datetime.now(UTC).strftime("%H:%M:%S"), payload, retry_of=retry_of)
        run.steps.append({"step": "receive", "detail": f"{flow['trigger']} received ({len(str(payload))} bytes)"})
        if not self.flow_on[flow_id]:
            run.status = "skipped"
            run.steps.append({"step": "flow", "detail": "flow is switched off; payload not processed"})
            self.runs.append(run)
            return run
        key = (flow_id, str(get_path(payload, flow["dedupe_key"])))
        if key in self.seen:
            run.status = "duplicate"
            run.steps.append({"step": "dedupe", "detail": f"{key[1]} already processed; nothing written"})
            self.runs.append(run)
            return run
        try:
            source = payload
            if flow["trigger"] == "SFTP file":
                rows = parse_sftp_csv(payload["file"])
                run.steps.append({"step": "parse", "detail": f"CSV with {len(rows)} row(s), file {payload['name']}"})
                outs = []
                for row in rows:
                    outs.append(map_record(flow, row, self.lookups))
                run.output = outs
                run.steps.append({"step": "map", "detail": f"{len(flow['mappings'])} field mappings applied to {len(rows)} row(s)"})
            else:
                rec = map_record(flow, source, self.lookups)
                run.steps.append({"step": "map", "detail": f"{len(flow['mappings'])} field mappings, {len(rec.get('lines', []))} line(s)"})
                run.output = rec
                if flow["target_protocol"] == "SOAP":
                    run.wire = to_soap(flow, rec)
                    run.steps.append({"step": "build SOAP", "detail": f"{flow['soap_action']} envelope, {len(run.wire)} bytes"})
            run.steps.append({"step": "deliver", "detail": f"{flow['target_protocol']} to {flow['target']}: accepted (simulated endpoint)"})
            self.seen.add(key)
        except MappingError as exc:
            run.status = "failed"
            run.error = {"field": exc.field, "message": exc.message, "fix": self._fix_hint(flow_id, payload, exc)}
            run.steps.append({"step": "map", "detail": f"FAILED at {exc.field}: {exc.message}"})
        except (KeyError, ValueError, ET.ParseError) as exc:
            run.status = "failed"
            run.error = {"field": "payload", "message": f"payload could not be read: {exc}", "fix": None}
            run.steps.append({"step": "parse", "detail": f"FAILED: {exc}"})
        self.runs.append(run)
        return run

    def _fix_hint(self, flow_id: str, payload: dict, exc: MappingError) -> dict | None:
        for rule in itertools.chain(FLOWS[flow_id]["mappings"], FLOWS[flow_id].get("line_mappings", [])):
            if "lookup" in rule and exc.message.startswith("no entry for"):
                key = exc.message.split("'")[1]
                return {"table": rule["lookup"], "key": key}
        return None

    def set_lookup(self, table: str, key: str, value: str) -> None:
        if table not in self.lookups:
            raise KeyError(table)
        self.lookups[table][key] = value

    def retry(self, run_id: int) -> Run:
        old = next(r for r in self.runs if r.id == run_id)
        return self.run(old.flow, old.payload, retry_of=old.id)

    def health(self) -> dict:
        out = {}
        for fid in FLOWS:
            rs = [r for r in self.runs if r.flow == fid]
            failed = [r for r in rs if r.status == "failed"]
            last = rs[-1].status if rs else "idle"
            open_fail = [r for r in failed if not any(x.retry_of == r.id and x.status == "ok" for x in self.runs)]
            out[fid] = {
                "runs": len(rs),
                "failed": len(failed),
                "open_failures": len(open_fail),
                "last": last,
                "alert": len(open_fail) >= 1,
                "on": self.flow_on[fid],
            }
        return out

    def sample(self, key: str) -> dict:
        return deepcopy(SAMPLES[key])
