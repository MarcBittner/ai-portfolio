"""Runs the dbt project's model and test files without dbt, so the app stays small. CI checks it against dbt itself."""

import re
from pathlib import Path

import yaml

REF = re.compile(r"\{\{\s*ref\('(\w+)'\)\s*\}\}")
SOURCE = re.compile(r"\{\{\s*source\('(\w+)',\s*'(\w+)'\)\s*\}\}")


class Project:
    def __init__(self, root: Path):
        self.sql = {p.stem: p.read_text() for p in sorted(root.glob("models/*/*.sql"))}
        self.layer = {p.stem: p.parent.name for p in root.glob("models/*/*.sql")}
        self.singular = {p.stem: p.read_text() for p in sorted(root.glob("tests/*.sql"))}
        self.schema = yaml.safe_load((root / "models" / "schema.yml").read_text())["models"]
        self.upstream = {
            name: REF.findall(sql) + [f"{s}.{t}" for s, t in SOURCE.findall(sql)] for name, sql in self.sql.items()
        }
        self.order: list[str] = []
        for name in self.sql:
            self._visit(name)

    def _visit(self, name: str) -> None:
        if name in self.order or name not in self.sql:
            return
        for parent in self.upstream[name]:
            self._visit(parent)
        self.order.append(name)

    def compile(self, sql: str) -> str:
        sql = REF.sub(lambda m: f"build.{m[1]}", sql)
        return SOURCE.sub(lambda m: f"{m[1]}.{m[2]}", sql)

    def build(self, wh) -> None:
        wh.execute("drop schema if exists build cascade")
        wh.execute("create schema build")
        for name in self.order:
            wh.execute(f"create table build.{name} as {self.compile(self.sql[name])}")

    def checks(self) -> list[dict]:
        out = []
        for model in self.schema:
            for column in model["columns"]:
                for test in column.get("data_tests", []):
                    kind, args = (test, {}) if isinstance(test, str) else next(iter(test.items()))
                    out.append({"model": model["name"], "column": column["name"], "kind": kind,
                                "args": args.get("arguments", {})})
        return out

    def _failing_sql(self, check: dict) -> str:
        table, col, kind = f"build.{check['model']}", check["column"], check["kind"]
        if kind == "not_null":
            return f"select * from {table} where {col} is null"
        if kind == "unique":
            return f"select {col} from {table} group by {col} having count(*) > 1"
        if kind == "non_negative":
            return f"select * from {table} where {col} < 0"
        if kind == "accepted_values":
            values = ", ".join(f"'{v}'" for v in check["args"]["values"])
            return f"select * from {table} where {col} not in ({values})"
        parent = REF.search("{{ " + check["args"]["to"] + " }}")[1]
        field = check["args"]["field"]
        return (f"select c.* from {table} c left join build.{parent} p on c.{col} = p.{field}"
                f" where c.{col} is not null and p.{field} is null")

    def test(self, wh) -> list[dict]:
        results = []
        for check in self.checks():
            rows = wh.execute(self._failing_sql(check))
            names = [d[0] for d in rows.description]
            bad = [dict(zip(names, r)) for r in rows.fetchall()]
            results.append({"test": f"{check['kind']} {check['model']}.{check['column']}",
                            "model": check["model"], "failures": len(bad), "rows": bad[:5]})
        for name, sql in self.singular.items():
            bad = wh.execute(self.compile(sql)).fetchall()
            names = [d[0] for d in wh.description]
            results.append({"test": name, "model": name, "failures": len(bad),
                            "rows": [dict(zip(names, r)) for r in bad[:5]]})
        return results
