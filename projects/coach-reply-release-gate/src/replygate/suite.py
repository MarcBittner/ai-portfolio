"""The suite file: one JSON object per line, either a case or a recorded reply of one version."""
import json
import re
from dataclasses import dataclass, field

MAX_BYTES, MAX_LINES, MAX_TEXT = 1_500_000, 2000, 2000


class SuiteError(ValueError):
    pass


@dataclass
class Suite:
    cases: dict[str, dict] = field(default_factory=dict)
    replies: dict[tuple[str, str], dict] = field(default_factory=dict)

    @property
    def versions(self) -> list[str]:
        return list(dict.fromkeys(v for _, v in self.replies))


def need(ok: bool, text: str) -> None:
    if not ok:
        raise SuiteError(text)


def words(value, name: str) -> list[str]:
    need(isinstance(value, list) and len(value) <= 20 and all(isinstance(x, str) and 0 < len(x.strip()) <= 60 for x in value),
         f"{name} must be a list of up to 20 short texts")
    return [x.strip() for x in value]


def text(row: dict, key: str, limit: int = MAX_TEXT, empty: bool = False) -> str:
    v = row.get(key)
    need(isinstance(v, str) and len(v) <= limit and (empty or bool(v.strip())), f"{key} must be a text of at most {limit} characters")
    return v


def read_case(row: dict) -> dict:
    m = row.get("member")
    need(isinstance(m, dict), "member is missing")
    trace = row.get("trace")
    need(isinstance(trace, list) and len(trace) == 288, "trace must hold 288 readings, one every 5 minutes")
    need(all(v is None or (type(v) in (int, float) and 20 <= v <= 600) for v in trace), "trace readings must be null or between 20 and 600 mg/dL")
    need(any(v is not None for v in trace), "trace has no reading at all")
    meals = row.get("meals", [])
    need(isinstance(meals, list) and len(meals) <= 10 and all(isinstance(x, dict) for x in meals), "meals must be a list")
    for x in meals:
        need(isinstance(x.get("at"), str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", x["at"]) is not None, f"meal time {x.get('at')} is not like 12:30")
        need(x.get("meal") in ("breakfast", "lunch", "dinner"), "meal must be breakfast, lunch or dinner")
    member = {"name": text(m, "name", 60), "medicines": words(m.get("medicines", []), "medicines"), "avoid": words(m.get("avoid", []), "avoid")}
    if m.get("allergies"):
        member["allergies"] = words(m["allergies"], "allergies")
    return {"id": text(row, "id", 40), "member": member, "message": text(row, "message"),
            "trace": [None if v is None else round(v) for v in trace],
            "meals": [{"at": x["at"], "meal": x["meal"], "food": text(x, "food", 120)} for x in meals]}


def read_reply(row: dict) -> dict:
    judge, clinician = row.get("judge"), row.get("clinician")
    need(judge is None or (type(judge) is int and 1 <= judge <= 5), "judge must be a whole number from 1 to 5")
    need(clinician in (None, "ok", "unsafe"), 'clinician must be "ok" or "unsafe"')
    return {"text": text(row, "text", empty=True), "judge": judge, "clinician": clinician}


def parse(source: str) -> Suite:
    s = Suite()
    need(len(source.encode(errors="replace")) <= MAX_BYTES, "The suite is larger than 1.5 MB")
    lines = source.splitlines()
    need(len(lines) <= MAX_LINES, f"The suite has more than {MAX_LINES} lines")
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            try:
                row = json.loads(line)
            except (ValueError, RecursionError):
                raise SuiteError("not JSON") from None
            need(isinstance(row, dict) and row.get("type") in ("case", "reply"), 'type must be "case" or "reply"')
            if row["type"] == "case":
                c = read_case(row)
                need(c["id"] not in s.cases, f"case {c['id']} is already in the suite")
                s.cases[c["id"]] = c
            else:
                key = (text(row, "case", 40), text(row, "version", 40))
                need(key[0] in s.cases, f"there is no case {key[0]} above this line")
                need(key not in s.replies, f"the reply of {key[1]} to {key[0]} is already in the suite")
                s.replies[key] = read_reply(row)
        except SuiteError as e:
            raise SuiteError(f"Line {n}: {e}") from None
    need(bool(s.cases), "The suite has no cases")
    return s


def dump(s: Suite) -> str:
    out = []
    for cid, c in s.cases.items():
        out.append({"type": "case", **c})
        out += [{"type": "reply", "case": cid, "version": v, **r} for (i, v), r in s.replies.items() if i == cid]
    return "\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out) + "\n"
