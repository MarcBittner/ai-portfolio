"""Reads a query as tokens and writes the answers learners are likely to type instead."""
import re
from dataclasses import dataclass

TOKEN = re.compile(r"""--[^\n]*|/\*.*?\*/|'(?:[^']|'')*'|"(?:[^"]|"")*"|\d+(?:\.\d+)?|[A-Za-z_]\w*|<>|!=|>=|<=|==|\|\||\s+|.""",
                   re.DOTALL)
CLAUSES = ("SELECT", "FROM", "WHERE", "GROUP", "HAVING", "ORDER", "LIMIT", "UNION", "WINDOW")
FLIP = {">=": ">", ">": ">=", "<=": "<", "<": "<="}


@dataclass(frozen=True)
class Answer:
    label: str
    sql: str
    source: str = "rule"
    slip: bool = False


@dataclass(frozen=True)
class Limit:
    """A comparison with a number: what is counted, how, and the number."""
    what: str
    op: str
    number: str


def tokens(sql: str) -> list[str]:
    return TOKEN.findall(sql.strip().rstrip(";").rstrip())


def code(ts: list[str]) -> list[int]:
    return [i for i, t in enumerate(ts) if t.strip() and not t.startswith(("--", "/*"))]


def flat(sql: str) -> str:
    ts = tokens(sql)
    return " ".join(ts[i] if ts[i][0] in "'\"" else ts[i].lower() for i in code(ts))


def depths(ts: list[str]) -> list[int]:
    out, d = [], 0
    for t in ts:
        if t == ")":
            d -= 1
        out.append(d)
        if t == "(":
            d += 1
    return out


def clauses(ts: list[str], word: str) -> list[tuple[int, int]]:
    """(index of the keyword, index after the last token) of each clause that starts with the word."""
    ds, out = depths(ts), []
    for i, t in enumerate(ts):
        if t.upper() != word:
            continue
        end = i + 1
        while end < len(ts) and ds[end] >= ds[i] and not (ds[end] == ds[i] and ts[end].upper() in CLAUSES):
            end += 1
        while end > i + 1 and not ts[end - 1].strip():
            end -= 1
        out.append((i, end))
    return out


def conditions(ts: list[str], start: int, end: int) -> list[tuple[int, int]]:
    """Parts of a WHERE clause joined by AND on its own level."""
    ds, parts, begin, between = depths(ts), [], start + 1, False
    for i in range(start + 1, end):
        word = ts[i].upper()
        if ds[i] != ds[start]:
            continue
        if word == "OR":
            return [(start + 1, end)]
        if word == "BETWEEN":
            between = True
        elif word == "AND":
            if between:
                between = False
            else:
                parts.append((begin, i))
                begin = i + 1
    return [*parts, (begin, end)]


def text(ts: list[str]) -> str:
    return " ".join("".join(ts).split())


def limits(sql: str) -> list[Limit]:
    ts = tokens(sql)
    at = code(ts)
    out = []
    for n, i in enumerate(at):
        if ts[i] in FLIP and n + 1 < len(at) and ts[at[n + 1]][0].isdigit() and n:
            begin = n - 1
            if ts[at[begin]] == ")":
                d = 1
                while begin and d:
                    begin -= 1
                    d += {")": 1, "(": -1}.get(ts[at[begin]], 0)
                if begin and re.match(r"[A-Za-z_]", ts[at[begin - 1]]) and ts[at[begin - 1]].upper() not in ("AND", "OR"):
                    begin -= 1
            elif begin >= 2 and ts[at[begin - 1]] == ".":
                begin -= 2
            out.append(Limit(text(ts[at[begin]:i]), ts[i], ts[at[n + 1]]))
    return out


FEATURES = {
    "GROUP BY": (r"\bgroup by\b", "GROUP BY makes one row for each value of a column."),
    "HAVING": (r"\bhaving\b", "HAVING filters after the rows are grouped, WHERE filters before."),
    "COUNT(DISTINCT)": (r"\bcount \( distinct\b", "COUNT(DISTINCT column) counts each different value once."),
    "JOIN": (r"\bjoin\b", "JOIN puts rows of two tables side by side where a column matches."),
    "WITH": (r"^with\b", "WITH gives a query a name, so the next query can read from it."),
    "subquery": (r"\( select\b", "A query in brackets can be used like a table or a list of values."),
    "window function": (r"\bover \(", "A window function such as LAG(time) OVER (...) looks at the row before this one."),
    "CASE": (r"\bcase\b", "CASE WHEN ... THEN ... ELSE ... END picks a value by a condition."),
    "time function": (r"\b(strftime|unixepoch|julianday|datetime) \(",
                      "unixepoch(time) turns a time into seconds, so two times can be subtracted."),
    "UNION": (r"\bunion\b", "UNION puts the rows of two queries under each other."),
    "LIKE": (r"\b(like|glob)\b", "LIKE 'abc%' finds text that starts with abc."),
    "ORDER BY": (r"\border by\b", "ORDER BY column DESC puts the highest value first."),
    "DISTINCT": (r"\bselect distinct\b", "SELECT DISTINCT leaves out repeated rows."),
}


def features(sql: str) -> list[str]:
    f = re.sub(r"'[^']*'", "''", flat(sql))
    return [name for name, (rx, _) in FEATURES.items() if re.search(rx, f)]


def _counts(ts: list[str]) -> list[tuple[int, int, str]]:
    """(first token, end, counted column or *) of each COUNT."""
    at, out = code(ts), []
    for n, i in enumerate(at):
        word = [ts[j].upper() for j in at[n:n + 7]]
        if word[:4] == ["COUNT", "(", "*", ")"]:
            out.append((i, at[n + 3] + 1, "*"))
        elif word[:3] == ["COUNT", "(", "DISTINCT"]:
            close = next((m for m in range(n + 3, len(at)) if ts[at[m]] == ")"), None)
            if close and "(" not in [ts[j] for j in at[n + 3:close]]:
                out.append((i, at[close] + 1, text(ts[at[n + 3]:at[close]])))
    return out


def _swap(ts: list[str], spans: list[tuple[int, int, str]]) -> str:
    out, last = [], 0
    for a, b, new in spans:
        out += [*ts[last:a], new]
        last = b
    return "".join(out + ts[last:]).strip()


def _short(s: str) -> str:
    return s if len(s) <= 60 else s[:57] + "..."


def slips(sql: str, columns: list[str], values: dict[str, list[str]], shown: tuple = ((), ())) -> list[Answer]:
    """Answers with one common mistake. `values` holds the few values of a column, `shown` the result on the lesson log."""
    ts = tokens(sql)
    at = code(ts)
    out: list[Answer] = []

    def add(label: str, new: str) -> None:
        out.append(Answer(label, new, slip=True))

    names, rows = shown
    if rows and len(rows) <= 5:
        lit = lambda v: v if re.fullmatch(r"-?\d+(\.\d+)?", v) else "'" + v.replace("'", "''") + "'"
        add("Types the result seen on screen, without a query", "\nUNION ALL ".join(
            "SELECT " + ", ".join(f'{lit(v)} AS "{c}"' for v, c in zip(r, names)) for r in rows))
    counts = _counts(ts)
    distinct = [c for c in counts if c[2] != "*"]
    if distinct:
        add(f"Counts every row, not each {distinct[0][2]} once", _swap(ts, [(a, b, "COUNT(*)") for a, b, _ in distinct]))
    if len(counts) > len(distinct):
        for c in columns:
            add(f"Counts each {c} once, not every row",
                _swap(ts, [(a, b, f"COUNT(DISTINCT {c})") for a, b, what in counts if what == "*"]))
    for a, b in clauses(ts, "WHERE"):
        parts = conditions(ts, a, b)
        for n, (p, q) in enumerate(parts):
            keep = [text(ts[x:y]) for m, (x, y) in enumerate(parts) if m != n]
            add(f"Leaves out {_short(text(ts[p:q]))}", _swap(ts, [(a, b, "WHERE " + " AND ".join(keep) if keep else "")]))
        if len(parts) > 1:
            add("Writes OR where AND belongs", _swap(ts, [(a, b, "WHERE " + " OR ".join(text(ts[x:y]) for x, y in parts))]))
    for a, b in clauses(ts, "HAVING"):
        add(f"Leaves out {_short(text(ts[a:b]))}", _swap(ts, [(a, b, "")]))
    for n, i in enumerate(at):
        t, after = ts[i], ts[at[n + 1]] if n + 1 < len(at) else ""
        if t in FLIP and after[:1].isdigit():
            add(f"Writes {FLIP[t]} {after} where the answer has {t} {after}", _swap(ts, [(i, i + 1, FLIP[t])]))
            if after.isdigit() and int(after) > 1:
                for new in (int(after) // 2, int(after) * 2):
                    add(f"Uses {new} where the answer has {after}", _swap(ts, [(at[n + 1], at[n + 1] + 1, str(new))]))
        if t in ("=", "==") and after.startswith("'") and n:
            for other in values.get(ts[at[n - 1]].lower(), []):
                if other != after[1:-1]:
                    add(f"Looks for '{other}' where the answer has {after}",
                        _swap(ts, [(at[n + 1], at[n + 1] + 1, f"'{other}'")]))
        if t.upper() in ("MIN", "MAX") and after == "(":
            new = "MAX" if t.upper() == "MIN" else "MIN"
            add(f"Uses {new} where the answer has {t.upper()}", _swap(ts, [(i, i + 1, new)]))
        if t.upper() == "SELECT" and after.upper() == "DISTINCT":
            add("Leaves out DISTINCT", _swap(ts, [(at[n + 1], at[n + 1] + 1, "")]))
        if t.upper() == "BY" and n and ts[at[n - 1]].upper() == "GROUP" and after in columns:
            for c in columns:
                if c != after:
                    add(f"Groups by {c}, not by {after}", _swap(ts, [(at[n + 1], at[n + 1] + 1, c)]))
        if t.upper() == "LIMIT" and after.isdigit():
            add(f"Leaves out LIMIT {after}", _swap(ts, [(i, at[n + 1] + 1, "")]))
    return unique(out)


def rewrites(sql: str, names: tuple[str, ...], key: str) -> list[Answer]:
    """Answers that mean the same and are written another way. `names` are the columns of the result."""
    ts = tokens(sql)
    at, ds = code(ts), depths(ts)
    out = [Answer("Writes everything in small letters", "".join(t if t[0] in "'\"" else t.lower() for t in ts))]
    for n, i in enumerate(at[:-1]):
        name = ts[at[n + 1]]
        if ts[i].upper() == "AS" and ds[i] == 0 and name in names:
            new = f"my_{name}"
            out.append(Answer(f"Calls the column {new}, not {name}", "".join(new if t == name else t for t in ts)))
        if ts[i] in (">=", "<=") and name.isdigit():
            near = int(name) + (-1 if ts[i] == ">=" else 1)
            out.append(Answer(f"Writes {FLIP[ts[i]]} {near}, which is the same as {ts[i]} {name}",
                              _swap(ts, [(i, at[n + 1] + 1, f"{FLIP[ts[i]]} {near}")])))
        if ts[i] == "=" and name.startswith("'"):
            out.append(Answer(f"Writes IN ({name}) for = {name}", _swap(ts, [(i, at[n + 1] + 1, f"IN ({name})")])))
    for a, b in clauses(ts, "ORDER"):
        if ds[a] == 0:
            out.append(Answer("Does not sort the result", _swap(ts, [(a, b, "")])))
    if len(names) > 1 and re.fullmatch(r"\w+", key):
        out.append(Answer(f"Returns only {key}", f"SELECT {key} FROM (\n{''.join(ts).strip()}\n)"))
    having = [(a, b) for a, b in clauses(ts, "HAVING") if ds[a] == 0]
    if len(having) == 1:
        (a, b), = having
        inside = text(ts[a + 1:b])
        for n, i in enumerate(at[:-1]):
            if ts[i].upper() == "AS" and ds[i] == 0:
                begin = max((j for j in at[:n] if ds[j] == 0 and (ts[j] == "," or ts[j].upper() == "SELECT")), default=0)
                counted = text(ts[begin + 1:i])
                name = ts[at[n + 1]]
                if inside.lower().startswith(counted.lower()) and (a < i or b <= len(ts)):
                    body = _swap(ts, [(a, b, "")])
                    out.append(Answer("Filters in an outer query, without HAVING",
                                      f"SELECT * FROM (\n{body}\n)\nWHERE {name}{inside[len(counted):]}"))
    return unique(out)


def unique(answers: list[Answer], taken: tuple[str, ...] = ()) -> list[Answer]:
    seen, out = {flat(t) for t in taken}, []
    for a in answers:
        f = flat(a.sql)
        if f and f not in seen:
            seen.add(f)
            out.append(a)
    return out
