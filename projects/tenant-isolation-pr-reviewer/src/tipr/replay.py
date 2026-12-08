"""Exploit replay for TENANT findings: run the PR's filter against a seeded two-org store, patch, run again."""
import re

from tipr.review import TENANT_KEYS, db_calls, parse_diff

STORE = {
    "notebook": [{"id": "nb_101", "orgId": "org_a", "title": "Q3 revenue"},
                 {"id": "nb_202", "orgId": "org_b", "title": "Churn by account (confidential)"}],
    "project": [{"id": "pr_11", "orgId": "org_a", "name": "Growth"}, {"id": "pr_22", "orgId": "org_b", "name": "Pricing experiments"}],
    "connection": [{"id": "cn_1", "orgId": "org_a", "host": "db.a.internal"}, {"id": "cn_2", "orgId": "org_b", "host": "db.b.internal"}],
    "run": [{"id": "rn_1", "orgId": "org_a", "notebookId": "nb_101", "rows": 120},
            {"id": "rn_2", "orgId": "org_b", "notebookId": "nb_202", "rows": 9800}],
    "secret": [{"id": "sc_1", "orgId": "org_a", "name": "WAREHOUSE_KEY"}, {"id": "sc_2", "orgId": "org_b", "name": "STRIPE_KEY"}],
    "dataApp": [{"id": "da_1", "orgId": "org_a"}, {"id": "da_2", "orgId": "org_b"}],
    "member": [{"id": "mb_1", "orgId": "org_a"}, {"id": "mb_2", "orgId": "org_b"}],
    "export": [{"id": "ex_1", "orgId": "org_a", "notebookId": "nb_101"}, {"id": "ex_2", "orgId": "org_b", "notebookId": "nb_202"}],
}
CALLER = "org_a"
FOREIGN = "org_b"


def _keys(where: str) -> list[tuple[str, str]]:
    out = []
    for part in re.split(r",\s*(?![^()]*\))", where.strip()):
        if ":" in part:
            k, v = part.split(":", 1)
            out.append((k.strip(), v.strip()))
        elif part.strip():
            out.append((part.strip(), part.strip()))
    return out


def run_filter(table: str, where: str | None, target: dict) -> list[dict]:
    """Rows a caller in CALLER's org gets when asking for `target`, a row of the other org.
    A filter key whose value is not ctx.* is caller-controlled and set to match the target."""
    keys = _keys(where) if where else []
    hits = []
    for row in STORE[table]:
        ok = True
        for k, v in keys:
            if k in TENANT_KEYS and "ctx." in v:
                ok &= row.get("orgId") == CALLER
            elif "ctx." in v:
                ok &= True
            else:
                ok &= row.get(k) == target.get(k)
        if ok:
            hits.append(row)
    return hits


def patch_where(where: str | None) -> str:
    return "orgId: ctx.orgId" if not where or not where.strip() else "orgId: ctx.orgId, " + where.strip()


def replay(diff: str) -> list[dict]:
    out = []
    for f in parse_diff(diff):
        for line, table, op, where in db_calls(f):
            if table not in STORE or (where is not None and any(k in where for k in TENANT_KEYS)):
                continue
            target = next(r for r in STORE[table] if r["orgId"] == FOREIGN)
            before = run_filter(table, where, target)
            fixed_where = patch_where(where)
            after = run_filter(table, fixed_where, target)
            leaked = [r for r in before if r["orgId"] != CALLER]
            verb = "modifies or deletes" if op.startswith(("update", "delete")) else "returns"
            old = line.text.strip()
            new = old.replace(f"where: {{{where}}}", f"where: {{ {fixed_where} }}") if where is not None else old
            out.append({
                "file": f.path, "line": line.no, "table": table, "op": op,
                "attacker": f"caller in {CALLER}, requesting {table} {target['id']} owned by {FOREIGN}",
                "before": {"exploited": bool(leaked), "text": f"{op} {verb} {len(leaked)} row(s) from {FOREIGN}: {leaked[0]}" if leaked else "no cross-tenant row"},
                "after": {"exploited": any(r["orgId"] != CALLER for r in after), "text": "denied: no row matches" if not after else f"still returns {after}"},
                "patch": {"old": old, "new": new if new != old else f"(add `orgId: ctx.orgId` to the filter of {table}.{op})"},
                "regression_test": regression_test(table, op, target),
            })
    return out


def regression_test(table: str, op: str, target: dict) -> str:
    verb = "mutation" if op.startswith(("update", "delete")) else "query"
    return (f"it('{table} {op} does not cross tenants', async () => {{\n"
            f"  const res = await asOrg('{CALLER}').execute(`{verb} {{ {table}(id: \"{target['id']}\") {{ id }} }}`)\n"
            f"  expect(res.data?.{table} ?? null).toBeNull()\n"
            f"  expect(await asOrg('{FOREIGN}').db.{table}.findUnique({{ where: {{ id: \"{target['id']}\" }} }})).not.toBeNull()\n"
            f"}})")
