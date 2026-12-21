import re

from .data import SCHEMA


class QueryError(ValueError):
    pass


_CMP = {"==": "=", "=~": "=", "!=": "!=", ">": ">", "<": "<", ">=": ">=", "<=": "<="}
_TOKEN = re.compile(r"""\s*(?:'([^']*)'|"([^"]*)"|(\w+\(\))|(==|=~|!=|>=|<=|>|<|,|\(|\))|([\w.\-]+))""")


def _tok(s: str) -> list[tuple[str, str]]:
    out, i = [], 0
    while i < len(s) and s[i:].strip():
        m = _TOKEN.match(s, i)
        if not m:
            raise QueryError(f"cannot read near: {s[i:i + 20]!r}")
        i = m.end()
        if m.group(1) is not None:
            out.append(("str", m.group(1)))
        elif m.group(2) is not None:
            out.append(("str", m.group(2)))
        elif m.group(3):
            out.append(("fn", m.group(3)))
        elif m.group(4):
            out.append(("op", m.group(4)))
        else:
            out.append(("word", m.group(5)))
    return out


def _col(table: str, name: str) -> str:
    for c in SCHEMA[table]:
        if c.lower() == name.lower():
            return c
    raise QueryError(f"column {name!r} is not in {table}: {', '.join(SCHEMA[table])}")


def _where(table: str, text: str) -> tuple[str, list]:
    toks, pos, parts, params = _tok(text), 0, [], []
    while pos < len(toks):
        if len(toks) - pos < 3:
            raise QueryError("where needs: column operator value")
        col = _col(table, toks[pos][1])
        kind, op = toks[pos + 1]
        pos += 2
        if op.lower() == "in":
            if toks[pos][1] != "(":
                raise QueryError("in needs (a, b)")
            pos += 1
            vals = []
            while toks[pos][1] != ")":
                if toks[pos][1] != ",":
                    vals.append(toks[pos][1])
                pos += 1
            pos += 1
            parts.append(f"{col} IN ({','.join('?' * len(vals))})")
            params += vals
        elif op.lower() in ("contains", "has", "startswith", "endswith"):
            v = toks[pos][1].replace("%", r"\%").replace("_", r"\_")
            pos += 1
            pat = {"startswith": f"{v}%", "endswith": f"%{v}"}.get(op.lower(), f"%{v}%")
            parts.append(f"{col} LIKE ? ESCAPE '\\'")
            params.append(pat)
        elif op in _CMP:
            val = toks[pos][1]
            pos += 1
            if op == "=~":
                parts.append(f"{col} = ? COLLATE NOCASE")
            else:
                parts.append(f"{col} {_CMP[op]} ?")
            params.append(val)
        else:
            raise QueryError(f"operator {op!r} is not supported; use == != =~ > < contains has startswith endswith in")
        if pos < len(toks):
            if toks[pos][1].lower() != "and":
                raise QueryError("only 'and' is supported between conditions")
            pos += 1
    return " AND ".join(parts), params


def to_sql(query: str) -> tuple[str, list]:
    stages = [s.strip() for s in query.strip().split("|")]
    table = stages[0]
    if table not in SCHEMA:
        raise QueryError(f"unknown table {table!r}; tables: {', '.join(SCHEMA)}")
    wheres, params, select, group, order, limit = [], [], "*", None, None, 200
    for st in stages[1:]:
        verb, _, rest = st.partition(" ")
        verb, rest = verb.lower(), rest.strip()
        if verb == "where":
            w, p = _where(table, rest)
            wheres.append(w)
            params += p
        elif verb == "project":
            select = ", ".join(_col(table, c.strip()) for c in rest.split(","))
        elif verb == "summarize":
            m = re.fullmatch(r"count\(\)\s+by\s+([\w, ]+)", rest, re.I)
            if not m:
                raise QueryError("summarize supports: summarize count() by Column[, Column]")
            group = [_col(table, c.strip()) for c in m.group(1).split(",")]
            select = ", ".join(group) + ", COUNT(*) AS Count"
        elif verb in ("sort", "order"):
            m = re.fullmatch(r"by\s+(\w+)(?:\s+(asc|desc))?", rest, re.I)
            if not m:
                raise QueryError("sort supports: sort by Column [asc|desc]")
            c = "Count" if m.group(1).lower() == "count" and group else _col(table, m.group(1))
            order = f"{c} {(m.group(2) or 'desc').upper()}"
        elif verb in ("take", "limit"):
            if not rest.isdigit():
                raise QueryError("take needs a number")
            limit = min(int(rest), 200)
        else:
            raise QueryError(f"stage {verb!r} is not supported; use where, project, summarize, sort, take")
    sql = f"SELECT {select} FROM {table}"
    if wheres:
        sql += " WHERE " + " AND ".join(wheres)
    if group:
        sql += " GROUP BY " + ", ".join(group)
    sql += f" ORDER BY {order}" if order else (" ORDER BY 1" if not group else "")
    return sql + f" LIMIT {limit}", params
