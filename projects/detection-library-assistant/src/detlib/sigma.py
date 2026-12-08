"""Sigma subset: parse, validate, evaluate against events, and translate to SPL, KQL and OpenSearch query DSL."""
import fnmatch
import re

import yaml

FIELDS = ["Image", "CommandLine", "ParentImage", "User", "Computer"]
MODS = ["contains", "startswith", "endswith", "all"]
MAX_VALUES, MAX_LEN, MAX_SEL = 10, 120, 4
SPL_FIELD = {"Image": "Image", "CommandLine": "CommandLine", "ParentImage": "ParentImage", "User": "User", "Computer": "Computer"}
KQL_FIELD = {"Image": "FolderPath", "CommandLine": "ProcessCommandLine", "ParentImage": "InitiatingProcessFolderPath", "User": "AccountName",
             "Computer": "DeviceName"}


class SigmaError(ValueError):
    pass


def parse(text: str) -> dict:
    try:
        r = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise SigmaError("not valid YAML") from e
    if not isinstance(r, dict):
        raise SigmaError("a rule must be a YAML mapping")
    return r


def _key(k: str) -> tuple[str, list[str]]:
    f, *mods = str(k).split("|")
    return f, mods


def tokenize(cond: str) -> list[str]:
    return re.findall(r"\(|\)|[A-Za-z0-9_*]+", cond)


def parse_condition(cond: str):
    toks = tokenize(cond)
    pos = 0

    def peek():
        return toks[pos] if pos < len(toks) else None

    def take():
        nonlocal pos
        pos += 1
        return toks[pos - 1]

    def p_or():
        parts = [p_and()]
        while peek() == "or":
            take()
            parts.append(p_and())
        return parts[0] if len(parts) == 1 else ("or", parts)

    def p_and():
        parts = [p_not()]
        while peek() == "and":
            take()
            parts.append(p_not())
        return parts[0] if len(parts) == 1 else ("and", parts)

    def p_not():
        if peek() == "not":
            take()
            return ("not", p_not())
        return p_atom()

    def p_atom():
        t = peek()
        if t is None:
            raise SigmaError("condition ends early")
        take()
        if t == "(":
            e = p_or()
            if peek() != ")":
                raise SigmaError("missing )")
            take()
            return e
        if t in ("1", "all") and peek() == "of":
            take()
            if peek() is None:
                raise SigmaError("'of' needs a selection name or pattern")
            return ("of", t, take())
        if t in ("and", "or", "not", ")", "of"):
            raise SigmaError(f"unexpected {t!r} in condition")
        return ("sel", t)

    try:
        ast = p_or()
    except SigmaError:
        raise
    if pos != len(toks):
        raise SigmaError(f"unexpected {toks[pos]!r} in condition")
    return ast


def _names(ast) -> set[str]:
    k = ast[0]
    if k == "sel":
        return {ast[1]}
    if k == "of":
        return {ast[2]}
    if k == "not":
        return _names(ast[1])
    return set().union(*(_names(a) for a in ast[1]))


def validate(rule: dict) -> list[str]:
    p = []
    for k in ("title", "logsource", "detection"):
        if not rule.get(k):
            p.append(f"missing {k}")
    det = rule.get("detection")
    if not isinstance(det, dict):
        return p + ["detection must be a mapping"]
    sels = {k: v for k, v in det.items() if k != "condition"}
    if not sels or len(sels) > MAX_SEL:
        p.append(f"detection needs 1 to {MAX_SEL} selections")
    for name, sel in sels.items():
        if not isinstance(sel, dict) or not sel:
            p.append(f"selection {name} must be a non-empty mapping")
            continue
        for k, v in sel.items():
            f, mods = _key(k)
            if f not in FIELDS:
                p.append(f"field {f!r} is not in the log source schema ({', '.join(FIELDS)})")
            bad = [m for m in mods if m not in MODS]
            if bad:
                p.append(f"modifier {bad[0]!r} is not supported")
            vals = v if isinstance(v, list) else [v]
            if not vals or len(vals) > MAX_VALUES or not all(isinstance(x, str) and 0 < len(x) <= MAX_LEN for x in vals):
                p.append(f"{f}: 1 to {MAX_VALUES} non-empty strings of at most {MAX_LEN} characters")
    cond = det.get("condition")
    if not isinstance(cond, str):
        return p + ["missing condition"]
    try:
        ast = parse_condition(cond)
        for n in _names(ast):
            if "*" not in n and n not in sels:
                p.append(f"condition uses unknown selection {n!r}")
    except SigmaError as e:
        p.append(str(e))
    return p


def _leaf(f: str, mods: list[str], v: str, ev: dict) -> bool:
    x = str(ev.get(f, "")).lower()
    v = v.lower()
    if "contains" in mods:
        return v in x
    if "startswith" in mods:
        return x.startswith(v)
    if "endswith" in mods:
        return x.endswith(v)
    return x == v


def _sel_match(sel: dict, ev: dict) -> bool:
    for k, v in sel.items():
        f, mods = _key(k)
        vals = v if isinstance(v, list) else [v]
        hits = [_leaf(f, mods, x, ev) for x in vals]
        if not (all(hits) if "all" in mods else any(hits)):
            return False
    return True


def _selection_names(det: dict, pattern: str) -> list[str]:
    return [n for n in det if n != "condition" and fnmatch.fnmatchcase(n, pattern)]


def _eval(ast, det: dict, res: dict) -> bool:
    k = ast[0]
    if k == "sel":
        return res.get(ast[1], False)
    if k == "not":
        return not _eval(ast[1], det, res)
    if k == "and":
        return all(_eval(a, det, res) for a in ast[1])
    if k == "or":
        return any(_eval(a, det, res) for a in ast[1])
    names = _selection_names(det, ast[2])
    hits = [res.get(n, False) for n in names]
    return bool(hits) and (any(hits) if ast[1] == "1" else all(hits))


def matches(rule: dict, ev: dict) -> bool:
    det = rule["detection"]
    res = {n: _sel_match(s, ev) for n, s in det.items() if n != "condition"}
    return _eval(parse_condition(det["condition"]), det, res)


def _spl_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _spl_leaf(f: str, mods: list[str], v: str) -> str:
    pat = f"*{v}*" if "contains" in mods else f"{v}*" if "startswith" in mods else f"*{v}" if "endswith" in mods else v
    return f"{SPL_FIELD[f]}={_spl_str(pat)}"


def _kql_leaf(f: str, mods: list[str], v: str) -> str:
    op = "contains" if "contains" in mods else "startswith" if "startswith" in mods else "endswith" if "endswith" in mods else "=~"
    q = '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return f"{KQL_FIELD[f]} {op} {q}"


def _dsl_leaf(f: str, mods: list[str], v: str) -> dict:
    pat = f"*{v}*" if "contains" in mods else f"{v}*" if "startswith" in mods else f"*{v}" if "endswith" in mods else v
    if "*" in pat:
        return {"wildcard": {f: {"value": pat, "case_insensitive": True}}}
    return {"term": {f: {"value": pat, "case_insensitive": True}}}


def _render_sel(sel: dict, leaf, join_and: str, join_or: str, wrap) -> str:
    parts = []
    for k, v in sel.items():
        f, mods = _key(k)
        vals = v if isinstance(v, list) else [v]
        j = join_and if "all" in mods else join_or
        s = j.join(leaf(f, mods, x) for x in vals)
        parts.append(f"({s})" if len(vals) > 1 else s)
    s = join_and.join(parts)
    return wrap(s) if len(parts) > 1 else s


def _render(ast, det: dict, sel_text: dict, and_: str, or_: str, not_: str) -> str:
    k = ast[0]
    if k == "sel":
        return sel_text[ast[1]]
    if k == "not":
        return f"{not_}({_render(ast[1], det, sel_text, and_, or_, not_)})"
    if k == "of":
        names = _selection_names(det, ast[2])
        j = or_ if ast[1] == "1" else and_
        return "(" + j.join(sel_text[n] for n in names) + ")"
    j = and_ if k == "and" else or_
    return "(" + j.join(_render(a, det, sel_text, and_, or_, not_) for a in ast[1]) + ")"


def to_spl(rule: dict) -> str:
    det = rule["detection"]
    st = {n: "(" + _render_sel(s, _spl_leaf, " ", " OR ", lambda x: x) + ")" for n, s in det.items() if n != "condition"}
    body = _render(parse_condition(det["condition"]), det, st, " ", " OR ", "NOT ")
    return f"index=windows sourcetype=process_creation\n| search {body}\n| table _time, Computer, User, Image, CommandLine"


def to_kql(rule: dict) -> str:
    det = rule["detection"]
    st = {n: "(" + _render_sel(s, _kql_leaf, " and ", " or ", lambda x: x) + ")" for n, s in det.items() if n != "condition"}
    body = _render(parse_condition(det["condition"]), det, st, " and ", " or ", "not ")
    return f"DeviceProcessEvents\n| where {body}\n| project Timestamp, DeviceName, AccountName, FolderPath, ProcessCommandLine"


def _dsl_sel(sel: dict) -> dict:
    must = []
    for k, v in sel.items():
        f, mods = _key(k)
        vals = [_dsl_leaf(f, mods, x) for x in (v if isinstance(v, list) else [v])]
        if len(vals) == 1:
            must.append(vals[0])
        elif "all" in mods:
            must.append({"bool": {"must": vals}})
        else:
            must.append({"bool": {"should": vals, "minimum_should_match": 1}})
    return {"bool": {"must": must}}


def _dsl(ast, det: dict, sels: dict) -> dict:
    k = ast[0]
    if k == "sel":
        return sels[ast[1]]
    if k == "not":
        return {"bool": {"must_not": [_dsl(ast[1], det, sels)]}}
    if k == "of":
        names = _selection_names(det, ast[2])
        subs = [sels[n] for n in names]
        return {"bool": {"must": subs}} if ast[1] == "all" else {"bool": {"should": subs, "minimum_should_match": 1}}
    subs = [_dsl(a, det, sels) for a in ast[1]]
    return {"bool": {"must": subs}} if k == "and" else {"bool": {"should": subs, "minimum_should_match": 1}}


def to_opensearch(rule: dict) -> dict:
    det = rule["detection"]
    sels = {n: _dsl_sel(s) for n, s in det.items() if n != "condition"}
    return {"query": _dsl(parse_condition(det["condition"]), det, sels)}


def run_dsl(q: dict, ev: dict) -> bool:
    """Executes the generated OpenSearch query against one event (a stand-in for sending it to a cluster)."""
    if "wildcard" in q or "term" in q:
        (f, spec), = (q.get("wildcard") or q["term"]).items()
        pat = spec["value"]
        return re.fullmatch(re.escape(pat).replace(r"\*", ".*"), str(ev.get(f, "")), re.I | re.S) is not None
    b = q["bool"]
    if not all(run_dsl(c, ev) for c in b.get("must", [])):
        return False
    if any(run_dsl(c, ev) for c in b.get("must_not", [])):
        return False
    sh = b.get("should", [])
    return not sh or any(run_dsl(c, ev) for c in sh)


def tags(rule: dict) -> list[str]:
    return [t[len("attack."):].upper() for t in rule.get("tags", []) if str(t).lower().startswith("attack.t")]
