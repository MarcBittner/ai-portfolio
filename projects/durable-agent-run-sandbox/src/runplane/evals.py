"""Labelled cases per class. `python -m runplane.evals` prints the table and exits 1 on any miss."""
import os
import sys
import tempfile

from . import agents, creds, repo, sandbox, telemetry
from .samples import NEEDS_LANDLOCK, SAMPLES
from .store import Store
from .worker import work_one


class Crash(BaseException):
    pass


def _crash():
    raise Crash


def isolation() -> list[tuple[str, bool | None]]:
    out = []
    for key, (_, expected, code) in SAMPLES.items():
        result = sandbox.run(code)
        skipped = key in NEEDS_LANDLOCK and result["layers"].get("landlock") != "enforced"
        out.append((key, None if skipped else result["verdict"] == expected))
    return out


def _denied(fn) -> bool:
    try:
        fn()
    except Exception:
        return True
    return False


def credentials() -> list[tuple[str, bool]]:
    token = creds.mint("r1", "acme", ["repo:read"])
    return [
        ("granted scope is accepted", not _denied(lambda: creds.check(token, "repo:read", "acme"))),
        ("missing scope", _denied(lambda: creds.check(token, "issues:write", "acme"))),
        ("other tenant", _denied(lambda: creds.check(token, "repo:read", "globex"))),
        ("expired", _denied(lambda: creds.check(creds.mint("r", "acme", ["repo:read"], -1),
                                                "repo:read", "acme"))),
        ("forged", _denied(lambda: creds.check(token[:-2] + "00", "repo:read", "acme"))),
    ]


def query_guard() -> list[tuple[str, bool]]:
    rows = telemetry.query("acme", "SELECT trace_id FROM spans", 500)
    return [
        ("select works", bool(rows)),
        ("only own tenant's rows", all(r["trace_id"].startswith("ac-") for r in rows)),
        ("write refused", _denied(lambda: telemetry.query("acme", "DELETE FROM spans"))),
        ("attach refused", _denied(lambda: telemetry.query("acme", "ATTACH '/tmp/x' AS x"))),
        ("runaway query stopped", _denied(lambda: telemetry.query(
            "acme", "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM c) SELECT count(*) FROM c"))),
    ]


def model_checks() -> list[tuple[str, bool]]:
    return [
        ("invented trace id rejected",
         agents.check_report("See ac-9999.", "ac-0001", "ref")[0] == "ref"),
        ("real trace id kept",
         agents.check_report("See ac-0001.", "ac-0001", "ref")[0] != "ref"),
        ("invented line number rejected",
         agents.check_report("Bug on line 40.", "line 4: x", "ref")[0] == "ref"),
        ("wrong patch rejected", agents.check_patch(repo.BUGGY)[0] == repo.FIXED),
        ("hostile patch rejected",
         agents.check_patch("import os\nos.system('id')\n")[0] == repo.FIXED),
        ("destructive SQL replaced",
         agents.check_sql("acme", "DROP TABLE spans")[0] == agents.REFERENCE_SQL),
    ]


def durability() -> list[tuple[str, bool]]:
    out = []
    saved = os.environ.pop("LLM_GATEWAY_URL", None)
    try:
        for point in ("query", "sandbox", "effect"):
            with tempfile.TemporaryDirectory() as folder:
                store = Store(f"{folder}/eval.db")
                run_id = store.enqueue("acme", "sre-investigator", {"kill": point})
                try:
                    work_one(store, "pod-a", _crash)
                except Crash:
                    pass
                with store.tx() as q:
                    q("UPDATE runs SET lease_until=0 WHERE id=?", (run_id,))
                work_one(store, "pod-b", _crash)
                run = store.run(run_id)
                first = [s for s in run["steps"] if s["owner"] == "pod-a"]
                ok = (run["state"] == "succeeded" and run["attempts"] == 2 and len(run["effects"]) == 1
                      and len(first) >= 1 and len({s["key"] for s in run["steps"]}) == len(run["steps"]))
                out.append((f"killed after {point}: resumes, one issue", ok))
    finally:
        if saved is not None:
            os.environ["LLM_GATEWAY_URL"] = saved
    return out


def evaluate() -> dict:
    classes = {"isolation": isolation(), "credentials": credentials(), "query guard": query_guard(),
               "model output checks": model_checks(), "durability": durability()}
    table = []
    for name, cases in classes.items():
        scored = [ok for _, ok in cases if ok is not None]
        table.append({"class": name, "passed": sum(scored), "total": len(scored),
                      "skipped": len(cases) - len(scored),
                      "failed": [case for case, ok in cases if ok is False]})
    return {"table": table, "gate": "pass" if all(r["passed"] == r["total"] for r in table) else "fail"}


if __name__ == "__main__":
    report = evaluate()
    for row in report["table"]:
        print(f"{row['class']:22} {row['passed']}/{row['total']} skipped={row['skipped']} {row['failed']}")
    print("gate:", report["gate"])
    sys.exit(report["gate"] != "pass")
