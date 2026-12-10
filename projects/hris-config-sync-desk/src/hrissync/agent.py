"""Model-facing parts: explain a held record and propose a config fix; draft a connector config from sample payloads.

The model only proposes. Every proposal is parsed into a fixed shape and checked by code before anyone can apply it.
"""

import copy
import difflib
import json
import re

from . import llm, mapping

SCRIPTED = "scripted (no model answered)"


def _ask(system: str, prompt: str, max_tokens: int, use_model: bool, visitor: str) -> tuple[str | None, str]:
    if not use_model:
        return None, SCRIPTED + ": model switched off"
    try:
        r = llm.chat(system, prompt, max_tokens=max_tokens, visitor=visitor)
        return r.text, r.source
    except llm.Unavailable as e:
        return None, f"{SCRIPTED}: {e}"


def _similar(a: str, b: str) -> float:
    def norm(s):
        return re.sub(r"[^a-z]", "", s.split(".")[-1].lower())

    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


EXPLAIN_SYSTEM = (
    "You help an integration engineer. A sync held an employee record. Reply in exactly two lines.\n"
    "Line 1: FIELD=<the candidate field that replaced the missing field, or NONE>\n"
    "Line 2: one plain sentence for a customer success manager: what happened and whether bad data was written.\n"
    "Example:\nFIELD=pay.amount_v2\nThe vendor renamed the pay field, so these raises were held and nothing wrong was saved."
)


def explain_held(held: dict, cfg: dict, use_model: bool = True, visitor: str = "") -> dict:
    errors = held["errors"]
    missing = None
    for e in errors:
        m = re.match(r"(\w+): source field (\S+) is missing", e)
        if m:
            missing = (m.group(1), m.group(2))
            break
    flat = mapping.flatten(held["record"])
    candidates = [p for p in held["unmapped"] if p in flat]
    lines = [f"Missing field: {missing[1]}" if missing else f"Errors: {'; '.join(errors)}"]
    lines.append("Candidates with an example value:" if candidates else "Candidates: none")
    lines += [f"{c} = {json.dumps(flat[c], default=str)}" for c in candidates]
    prompt = "\n".join(lines)
    text, source = _ask(EXPLAIN_SYSTEM, prompt, 70, use_model, visitor)
    picked, sentence, model_pick = None, "", False
    if text:
        m = re.search(r"FIELD\s*=\s*([A-Za-z0-9_.]+)", text)
        if m and m.group(1) in candidates:
            picked, model_pick = m.group(1), True
        rest = [ln.strip() for ln in text.strip().splitlines() if ln.strip() and "FIELD" not in ln.upper()]
        sentence = re.sub(r"^line 2:\s*", "", rest[0], flags=re.I) if rest else ""
    if missing and not picked and candidates:
        best = max(candidates, key=lambda c: _similar(c, missing[1]))
        if _similar(best, missing[1]) >= 0.5:
            picked = best
            if text:
                source += "; the model named no candidate, so a scripted name match picked it"
    if not sentence:
        sentence = _plain(held, missing, picked)
    out = {"explanation": sentence, "source": source, "model_pick": model_pick, "reply": text, "fix": None}
    if missing and picked:
        target, old = missing
        new_cfg = copy.deepcopy(cfg)
        for spec in new_cfg["fields"]:
            if spec["target"] == target:
                spec["source"] = [*mapping.sources(spec), picked]
        out["fix"] = {"summary": f"{target}: read {old}, and {picked} when {old} is absent", "config": new_cfg}
    return out


def _plain(held: dict, missing, picked) -> str:
    who = held["employee_id"]
    if missing and picked:
        return (
            f"The vendor started sending {missing[1]} as {picked} for some employees, so {who}'s pay was not "
            "updated; nothing wrong was written."
        )
    return f"{who} was not synced because: {'; '.join(held['errors'])}. Nothing was written for this record."


DRAFT_SYSTEM = (
    "You map a vendor's JSON fields to an employee model. One line per mapping, nothing else, in this form:\n"
    "target <- source.path | transform\n"
    "Example: start_date <- person.hired | date:%d.%m.%Y\n"
    "Transforms: copy, trim, lower, upper, date:<strptime format>, dollars_to_cents, enum, name_first, name_last.\n"
    "Only use targets and source paths from the lists. Skip a target if no field fits."
)
_HEAD = re.compile(r"^\s*[-*]?\s*`?([a-z_]+)`?\s*(?:<-|<=|->|:|=)\s*`?([A-Za-z0-9_.]+)`?\s*(.*)$")
_DATE = re.compile(r"date\W*(%[^\"'`)\s]+)")


def _draft_prompt(samples: list[dict], feedback: list[str], targets: list[str] | None = None) -> str:
    flat = mapping.flatten(samples[0])
    lines = [f"Targets: {', '.join(targets or mapping.FIELDS)}", "Source paths with an example value:"]
    lines += [f"{p} = {json.dumps(v)}" for p, v in flat.items()]
    if feedback:
        lines.append("These mappings failed a check. Reply only with corrected lines for these targets:")
        lines += feedback[:8]
    return "\n".join(lines)


def _pick_transform(tail: str) -> tuple[str | None, str]:
    parts = [p.strip().strip("`") for p in tail.split("|")[1:] if p.strip()]
    allowed = []
    for p in parts:
        d = _DATE.search(p)
        if d:
            allowed.append("date:" + d.group(1))
        elif mapping.valid_transform(p):
            allowed.append(p)
        else:
            head = re.match(r"([a-z_]+)\b", p)
            if head and mapping.valid_transform(head.group(1)):
                allowed.append(head.group(1))
    if not parts:
        return None, ""
    if not allowed:
        return parts[0], ""
    note = "" if len(parts) == 1 and allowed[0] == parts[0] else f"read {' | '.join(parts)[:40]!r} as {allowed[-1]}"
    return allowed[-1], note


def parse_draft(text: str) -> tuple[list[dict], list[str]]:
    """Lenient about layout, strict about meaning: every parsed mapping still goes through check_draft."""
    fields, problems = [], []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("```"):
            continue
        m = _HEAD.match(line)
        if not m or m.group(1) not in mapping.FIELDS:
            if line.strip("` ") not in mapping.FIELDS:
                problems.append(f"ignored: {line[:80]}")
            continue
        target, src, tail = m.group(1), m.group(2), m.group(3).strip()
        if src.lower() in ("null", "none"):
            continue
        if tail and not tail.startswith("|"):
            problems.append(f"ignored (not a plain field path): {line[:80]}")
            continue
        tr, note = _pick_transform(tail)
        if tr is None:
            tr, note = None, "no transform given"
        fields.append({"target": target, "source": src, "transform": tr, "note": note})
    return fields, problems


def _fill_defaults(fields: list[dict], samples: list[dict]) -> None:
    for f in fields:
        if f["transform"] is None and f["target"] in mapping.FIELDS:
            v = mapping.get_path(samples[0], f["source"])
            f["transform"] = _guess_transform(f["target"], "" if v is mapping._MISSING else v)
            f["note"] = f"no transform given; code filled in {f['transform']}"


def check_draft(fields: list[dict], samples: list[dict], require: bool = True) -> list[dict]:
    checks, seen = [], set()
    for f in fields:
        t, s, tr = f["target"], f["source"], f["transform"]
        problem = None
        if t not in mapping.FIELDS:
            problem = f"{t} is not a field of the employee model"
        elif t in seen:
            problem = f"{t} is mapped twice"
        elif not mapping.valid_transform(tr):
            problem = f"{tr} is not an allowed transform"
        else:
            for rec in samples:
                raw = mapping.get_path(rec, s)
                if raw is mapping._MISSING:
                    problem = f"{s} is not in sample {samples.index(rec) + 1}"
                    break
                try:
                    v = mapping.transform(tr, raw, t)
                    bad = mapping.check_value(t, v)
                except mapping.MapError as e:
                    bad = str(e)
                if bad:
                    problem = f"{t} from {s} via {tr}: {bad}"
                    break
        seen.add(t)
        ok_text = "passes on every sample" + (f" ({f['note']})" if f.get("note") else "")
        checks.append({"mapping": f"{t} <- {s} | {tr}", "ok": problem is None, "detail": problem or ok_text})
    if not require:
        return checks
    good = {f["target"] for f, c in zip(fields, checks, strict=True) if c["ok"]}
    for req in mapping.REQUIRED_TO_CREATE:
        if req not in good:
            checks.append({"mapping": req, "ok": False, "detail": f"required field {req} has no passing mapping"})
    return checks


def scripted_draft(samples: list[dict]) -> list[dict]:
    """Name and value-shape matching. Used when no model answers, and labelled as such."""
    hints = {
        "employee_id": ["employeenumber", "employeeid", "empno", "id"],
        "first_name": ["givenname", "firstname", "first"],
        "last_name": ["familyname", "lastname", "surname", "last"],
        "email": ["emailaddress", "email", "workemail"],
        "department": ["department", "dept"],
        "title": ["title", "jobtitle"],
        "manager_id": ["managerid", "manager"],
        "employment_type": ["employmenttype", "type"],
        "start_date": ["starton", "startdate", "hiredate"],
        "status": ["status"],
        "annual_salary_cents": ["amount", "salary", "basepay"],
        "pay_frequency": ["paycycle", "frequency"],
    }
    flat = mapping.flatten(samples[0])
    out = []
    for target, names in hints.items():
        for path, value in flat.items():
            leaf = re.sub(r"[^a-z]", "", path.split(".")[-1].lower())
            if leaf in names:
                out.append({"target": target, "source": path, "transform": _guess_transform(target, value)})
                break
    return out


def _guess_transform(target: str, value) -> str:
    kind = mapping.FIELDS[target]
    if kind == "email":
        return "lower"
    if kind == "enum":
        return "enum"
    if kind == "cents":
        return "dollars_to_cents"
    if kind == "date":
        s = str(value)
        if re.fullmatch(r"\d{2}/\d{2}/\d{4}", s):
            return "date:%m/%d/%Y"
        return "date:%Y-%m-%d"
    return "trim"


def draft_connector(samples: list[dict], use_model: bool = True, visitor: str = "", max_rounds: int = 2) -> dict:
    """Round 1 drafts every target. Later rounds re-ask only for targets that failed; passing lines are kept."""
    attempts, feedback, kept, retry_targets = [], [], {}, None
    for _ in range(max_rounds):
        text, source = _ask(DRAFT_SYSTEM, _draft_prompt(samples, feedback, retry_targets), 200, use_model, visitor)
        if text is None:
            fields, problems = scripted_draft(samples), []
        else:
            fields, problems = parse_draft(text)
            _fill_defaults(fields, samples)
            if retry_targets is not None:
                fields = [f for f in fields if f["target"] in retry_targets and f["target"] not in kept]
        checks = check_draft(fields, samples, require=False)
        for f, c in zip(fields, checks, strict=True):
            if c["ok"] and f["target"] not in kept:
                kept[f["target"]] = f
        checks += [
            {"mapping": r, "ok": False, "detail": f"required field {r} has no passing mapping"}
            for r in mapping.REQUIRED_TO_CREATE
            if r not in kept and r not in {f["target"] for f in fields}
        ]
        notes = [{"mapping": "(reply)", "ok": True, "detail": p} for p in problems]
        attempts.append({"source": source, "reply": text, "fields": fields, "checks": checks, "notes": notes})
        failed = [c for c in checks if not c["ok"] and c["mapping"].split(" ")[0] not in kept]
        if not failed or text is None:
            break
        retry_targets = sorted({c["mapping"].split(" ")[0] for c in failed})
        feedback = [f"{c['mapping']}: {c['detail']}" for c in failed]
    final = sorted(kept.values(), key=lambda f: list(mapping.FIELDS).index(f["target"]))
    final_checks = check_draft(final, samples)
    cfg = {
        "name": "ats",
        "label": "ATS hires feed (drafted, API key)",
        "vendor": "ats",
        "auth": "api_key",
        "key": "employee_id",
        "can_create": True,
        "owns": [f["target"] for f in final if f["target"] != "employee_id"],
        "retry": {"max_attempts": 3, "backoff_s": [1, 2]},
        "fields": [{k: f[k] for k in ("target", "source", "transform")} for f in final],
    }
    preview = [mapping.map_record(cfg, rec)[0] for rec in samples]
    return {
        "attempts": attempts,
        "config": cfg,
        "preview": preview,
        "final_checks": final_checks,
        "ready": all(c["ok"] for c in final_checks),
    }
