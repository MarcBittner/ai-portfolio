"""A small filter language over the four tables, compiled to SQL with bound values."""

import re

FIELDS = {
    "name": ("hr.name", str),
    "department": ("hr.department", str),
    "country": ("hr.country", str),
    "status": ("hr.status", str),
    "tenure_days": ("hr.tenure_days", int),
    "salary": ("payroll.salary", int),
    "payroll": ("CASE WHEN payroll.employee_id IS NULL THEN 'no' ELSE 'yes' END", str),
    "device": ("COALESCE(devices.device, 'none')", str),
    "email": ("apps.email", str),
    "crm": ("apps.crm", str),
}
OPERATORS = {"=", "!=", "<", ">", "<=", ">=", "contains"}
TOKEN = re.compile(r'\s*("[^"]*"|\'[^\']*\'|!=|<=|>=|=|<|>|[A-Za-z_][A-Za-z0-9_]*|\d+|\S)')
SELECT = (
    "SELECT hr.employee_id, hr.name, hr.department, hr.country, hr.status,\n"
    "       COALESCE(devices.device, 'none') AS device, payroll.salary, apps.crm\n"
    "FROM hr\n"
    "LEFT JOIN payroll USING (employee_id)\n"
    "LEFT JOIN devices USING (employee_id)\n"
    "LEFT JOIN apps USING (employee_id)"
)


class QueryError(ValueError):
    pass


def parse(text):
    """Returns [(joiner, field, operator, value)]; 'and' binds tighter than 'or', as in SQL."""
    if len(text) > 300:
        raise QueryError("filter: at most 300 characters")
    tokens = TOKEN.findall(text.strip())
    terms, joiner = [], None
    while tokens:
        if len(terms) >= 12:
            raise QueryError("filter: at most 12 conditions")
        if len(tokens) < 3:
            raise QueryError(f"filter: incomplete condition near '{' '.join(tokens)}'")
        field, operator, raw = tokens[0].lower(), tokens[1].lower(), tokens[2]
        del tokens[:3]
        if field not in FIELDS:
            raise QueryError(f"filter: unknown field '{field}'. Fields: {', '.join(FIELDS)}")
        if operator not in OPERATORS:
            raise QueryError(f"{field}: unknown operator '{operator}'. Use = != < > <= >= contains")
        kind = FIELDS[field][1]
        quoted = len(raw) > 1 and raw[0] in "\"'" and raw[-1] == raw[0]
        value = raw[1:-1] if quoted else raw
        if not quoted and not re.fullmatch(r"\w+", value):
            raise QueryError(f"{field}: put the value in quotes")
        if kind is int:
            if not value.isdecimal() or len(value) > 9 or operator == "contains":
                raise QueryError(f"{field}: needs a whole number and one of = != < > <= >=")
            value = int(value)
        elif operator not in ("=", "!=", "contains"):
            raise QueryError(f"{field}: is text, use = != or contains")
        terms.append((joiner, field, operator, value))
        if tokens:
            joiner = tokens.pop(0).lower()
            if joiner not in ("and", "or") or not tokens:
                raise QueryError(f"filter: join conditions with 'and' or 'or', got '{joiner}'")
    return terms


def compile_sql(text, employee_id=None):
    parts, values = [], []
    for joiner, field, operator, value in parse(text):
        column = FIELDS[field][0]
        if operator == "contains":
            condition = f"instr(lower({column}), lower(?)) > 0"
        elif FIELDS[field][1] is str:
            condition = f"lower({column}) {operator} lower(?)"
        else:
            condition = f"{column} {operator} ?"
        parts.append(f"{joiner.upper()} {condition}" if joiner else condition)
        values.append(value)
    where = " ".join(parts)
    if employee_id:
        where = f"({where or '1'}) AND hr.employee_id = ?"
        values.append(employee_id)
    sql = SELECT + (f"\nWHERE {where}" if where else "") + "\nORDER BY hr.employee_id"
    return sql, values


def run(db, text, employee_id=None):
    sql, values = compile_sql(text, employee_id)
    cursor = db.execute(sql, values)
    names = [c[0] for c in cursor.description]
    return sql, values, [dict(zip(names, row)) for row in cursor.fetchall()]
