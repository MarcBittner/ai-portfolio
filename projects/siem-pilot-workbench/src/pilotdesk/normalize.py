import ipaddress
import json

from pilotdesk import model
from pilotdesk.data import LABELS, REQUIRED, net_of

SYNONYMS = {
    "ts": ["timestamp", "eventtime", "published", "time", "_time"],
    "host": ["computername", "hostname", "host", "device"],
    "user": ["username", "actor_alternateid", "actor", "useridentity", "account"],
    "process": ["imagefilename", "processname", "image", "process"],
    "cmdline": ["commandline", "cmdline", "command"],
    "parent": ["parentbasefilename", "parentprocess", "parentimage", "parent"],
    "src_ip": ["client_ipaddress", "sourceipaddress", "srcip", "src_ip", "ip"],
    "action": ["eventtype", "eventname", "action", "operation"],
    "outcome": ["outcome_result", "errorcode", "result", "outcome", "status"],
    "target": ["targetuser", "target", "resource"],
}

ACTION_MAP = {"user.session.start": "login"}


def sample_record(raw_rows: list[dict]) -> dict:
    return {k: v for k, v in raw_rows[0].items() if not k.startswith("_")}


def deterministic_mapping(source: str, sample: dict) -> dict:
    by_lower = {k.lower(): k for k in sample}
    out = {}
    for field in REQUIRED[source]:
        for syn in SYNONYMS[field]:
            if syn in by_lower and by_lower[syn] not in out.values():
                out[field] = by_lower[syn]
                break
    return out


def validate_mapping(source: str, mapping: dict, sample: dict) -> list[str]:
    problems = []
    for field in REQUIRED[source]:
        raw = mapping.get(field)
        if raw is None:
            problems.append(f"{field}: not mapped")
        elif raw not in sample:
            problems.append(f"{field}: raw field '{raw}' does not exist in this source")
    extra = [f for f in mapping if f not in REQUIRED[source]]
    if extra:
        problems.append("unknown schema fields: " + ", ".join(sorted(map(str, extra))))
    raws = [v for v in mapping.values() if isinstance(v, str)]
    if len(raws) != len(set(raws)):
        problems.append("two schema fields point at the same raw field")
    if not problems:
        if not isinstance(sample[mapping["ts"]], (int, float)):
            problems.append("ts: raw value is not an epoch number")
        if "src_ip" in mapping:
            try:
                ipaddress.ip_address(str(sample[mapping["src_ip"]]))
            except ValueError:
                problems.append("src_ip: raw value is not an IP address")
    return problems


def propose(source: str, sample: dict, use_model: bool, visitor: str = "") -> dict:
    """Mapping proposal: model first, deterministic synonym table when the model's mapping is refused."""
    det = deterministic_mapping(source, sample)
    res = {"source": source, "label": LABELS[source], "sample": sample, "required": REQUIRED[source]}
    if use_model:
        system = ("You map raw security log fields to a normalized schema. Reply with one JSON object only: "
                  '{"<schema field>": "<raw field name>"}. Use only raw field names present in the record.')
        prompt = f"Schema fields: {', '.join(REQUIRED[source])}\nRaw record: {json.dumps(sample)}"
        ans = model.chat(system, prompt, visitor, 160)
        if "error" in ans:
            res.update(by="deterministic", note=ans["error"], mapping=det)
            return res
        m = model.parse_json(ans["text"])
        problems = validate_mapping(source, m, sample) if m is not None else ["reply was not a JSON object"]
        res.update(tier=ans["tier"], tier_label=ans["label"], model_mapping=m)
        if not problems:
            res.update(by="model", mapping=m)
            return res
        res.update(by="deterministic", note="model mapping refused: " + "; ".join(problems[:3]), mapping=det)
        return res
    res.update(by="deterministic", mapping=det)
    return res


def normalize(source: str, raw_rows: list[dict], mapping: dict) -> list[dict]:
    out = []
    for r in raw_rows:
        ev = {f: "" for f in ("host", "src_ip", "action", "outcome", "process", "cmdline", "parent", "target", "user")}
        for field, rawk in mapping.items():
            ev[field] = r[rawk]
        ev["ts"] = int(r[mapping["ts"]])
        ev["source"] = source
        if source == "edr":
            ev["action"] = "process_start"
        if source == "idp":
            ev["action"] = ACTION_MAP.get(str(ev["action"]), str(ev["action"]))
            ev["outcome"] = str(ev["outcome"]).lower()
        if source == "cloud":
            ev["outcome"] = "success" if not ev["outcome"] else "failure"
        ev["net"] = net_of(str(ev["src_ip"])) if ev["src_ip"] else ""
        ev["_incident"] = r["_key"]["incident"]
        ev["_decoy"] = r["_key"]["decoy"]
        out.append(ev)
    return out
