"""Port one module's primary query to a Node/TypeScript handler on Postgres.
Code builds the SQL and the deterministic handler. A model may write the handler instead;
its draft is kept only if it passes check()."""

from __future__ import annotations

import re

from strangler import cfml, llm, tsql
from strangler.samples import SCHEMA

SYSTEM = ("Write one TypeScript statement: const { rows } = await pool.query(sql, [params]); with node-postgres. "
          "Use exactly the SQL and parameters given, bound by position, never concatenated. Output the statement only.")
_FENCE = re.compile(r"^```\w*\n?|\n?```$", re.M)
_SECRET = {c for t in SCHEMA.values() for c, k in t.items() if k in ("PCI", "PHI")} | {"password", "card"}


class Unportable(Exception):
    pass


def bind_interpolations(sql: str, params: list[str]) -> tuple[str, list[str]]:
    """Turn every #expr# built into the SQL into a bound parameter, numbering placeholders in order."""
    out: list[str] = []

    def sub(m: re.Match) -> str:
        out.append(params[int(m.group(1)) - 1] if m.group(1) else m.group(2).strip())
        return f"${len(out)}"

    return re.sub(r"\$(\d+)|'?#([^#\n]+)#'?", sub, sql), out


def primary(src: str) -> dict:
    for q in cfml.queries(src):
        if re.fullmatch(r"SELECT\s+(@@IDENTITY|SCOPE_IDENTITY\(\))\s+AS\s+\w+", q["sql"], re.I):
            continue
        return q
    raise Unportable("no SQL query in this module")


def _pname(expr: str) -> str:
    return re.sub(r"\W", "_", expr.split(".")[-1])


def build(name: str, src: str) -> dict:
    scan = cfml.scan(src)
    if any(f["kind"] == "stored-proc" for f in scan["findings"]):
        raise Unportable("the rules live in a stored procedure: read it first, then port it by hand")
    q = primary(src)
    sql, params = bind_interpolations(q["sql"], q["params"])
    steps: list[str] = []
    if q["interpolated"]:
        steps.append(f"{len(q['interpolated'])} value(s) built into the SQL are now bound parameters")
    dropped: list[str] = []
    if "PCI" in scan["classes"]:
        try:
            sql, params, dropped = tsql.reduce_pci_scope(sql, params)
        except ValueError as exc:
            raise Unportable(f"card data in a non-INSERT query: {exc}") from exc
        steps.append(f"card columns {', '.join(dropped)} removed; a processor token is bound instead")
        sql += f" RETURNING {next(iter(SCHEMA[q['tables'][0]]))}" if "@@IDENTITY" in src.upper() else ""
    sql, notes = tsql.translate(sql)
    steps += notes
    names = [_pname(p) for p in params]
    verb_get = sql.lstrip().upper().startswith("SELECT")
    route = "/" + re.sub(r"\.\w+$", "", name).replace("_", "-")
    return {"sql": sql, "params": names, "route": route, "method": "get" if verb_get else "post",
            "steps": steps, "dropped": dropped, "pci_scope_reduced": bool(dropped),
            "handler": handler(route, "get" if verb_get else "post", sql, names)}


def statement(sql: str, params: list[str]) -> str:
    return f'const {{ rows }} = await pool.query("{sql}", [{", ".join(params)}]);'


def handler(route: str, method: str, sql: str, params: list[str], stmt: str | None = None) -> str:
    src = "req.query" if method == "get" else "req.body"
    lines = [f'router.{method}("{route}", async (req, res) => {{']
    if params:
        lines.append(f"  const {{ {', '.join(params)} }} = {src};")
    lines += [f"  {stmt or statement(sql, params)}", "  res.json(rows);", "});"]
    return "\n".join(lines)


def check(draft: str, sql: str, params: list[str]) -> str | None:
    code = _FENCE.sub("", draft).strip()
    if "pool.query" not in code:
        return "it does not call pool.query"
    if "${" in code or re.search(r"\+\s*(req|\w+)\b.*\bquery", code):
        return "it builds SQL by string interpolation"
    for ph in re.findall(r"\$\d+", sql):
        if ph not in code:
            return f"it dropped the placeholder {ph}"
    bare = re.sub(r'"[^"\n]*"|`[^`]*`|\'[^\'\n]*\'', '""', code)
    for p in params:
        if not re.search(rf"\b{re.escape(p)}\b", bare):
            return f"it never uses the parameter {p}"
    for sec in _SECRET:
        if sec in params:
            continue
        if re.search(rf"\b{re.escape(sec)}\b", bare, re.I):
            return f"it mentions the sensitive field {sec}"
    if re.search(r"console\.(log|info|debug)|logger\.", code):
        return "it logs request data"
    if len(code.splitlines()) > 3:
        return "it wrote more than the one statement asked for"
    return None


def model_handler(built: dict, visitor: str = "") -> dict:
    base = {"deterministic": built["handler"]}
    prompt = f"SQL: {built['sql']}\nParameters in order: {', '.join(built['params']) or 'none'}"
    try:
        r = llm.chat(SYSTEM, prompt, visitor=visitor, max_tokens=60, timeout=60)
    except llm.GatewayUnavailable as exc:
        return {**base, "code": built["handler"], "source": "deterministic",
                "label": f"Deterministic handler: no model answered ({exc})."}
    tier = f"{r['tier']}: {r['model']}" + (f" ({r['label']})" if r["label"] else "")
    problem = check(r["text"], built["sql"], built["params"])
    if problem:
        return {**base, "code": built["handler"], "source": "rejected", "model": tier, "draft": r["text"],
                "label": f"Model draft rejected because {problem}. Showing the deterministic handler."}
    stmt = " ".join(_FENCE.sub("", r["text"]).split())
    code = handler(built["route"], built["method"], built["sql"], built["params"], stmt)
    return {**base, "code": code, "statement": stmt, "source": "model", "model": tier,
            "label": f"Statement written by {tier}; checked: bound parameters, every parameter used, no sensitive "
                     "fields, no logging. Code wrote the rest of the handler."}
