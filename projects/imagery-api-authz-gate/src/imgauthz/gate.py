"""The CI gate. No model here: the build passes or fails on what the requests actually do.

    python -m imgauthz.gate --pr cached-download            # exit 1
    python -m imgauthz.gate --pr cached-download --fixed    # exit 0
"""
import argparse
import difflib
import inspect
import json
import sys

from imgauthz import pulls, service, threats, world


def build(pr: str | None = None, fixed: bool = False):
    """Routes and threat model as they would be after merging."""
    routes, model = dict(service.ROUTES), dict(threats.THREATS)
    if pr:
        p = pulls.PULLS[pr]
        routes.update(p["change"])
        if fixed:
            routes.update(p["fix"])
            if p.get("fix_adds_threat"):
                model["bulk_download"] = threats.BULK_THREAT
    return routes, model


def send(handler, caller: str, req: dict) -> dict:
    try:
        body = handler(world.fresh_db(), world.CALLERS[caller], json.loads(json.dumps(req)))
    except (service.Refused, service.Missing) as e:
        return {"allowed": False, "status": e.status, "body": str(e)}
    except (KeyError, TypeError, ValueError, IndexError) as e:
        return {"allowed": False, "status": 400, "body": f"bad request ({type(e).__name__})"}
    return {"allowed": True, "status": 200, "body": body}


def run(pr: str | None = None, fixed: bool = False) -> dict:
    routes, model = build(pr, fixed)
    tests = []
    for name, handler in routes.items():
        threat = model.get(name)
        if threat is None:
            tests.append({"route": name, "passed": False, "expect": "threat model entry", "caller": None, "request": None,
                          "response": None, "why": f"new route {name} has no threat model entry, so nothing proves who may call it", "severity": "critical"})
            continue
        for expect in ("must_refuse", "must_allow"):
            for caller, req in threat[expect]:
                res = send(handler, caller, req)
                leaked = [s for s in threat.get("must_not_contain", []) if s in json.dumps(res["body"])]
                passed = res["allowed"] == (expect == "must_allow") and not leaked
                why = "" if passed else threat["risk"] if expect == "must_refuse" or leaked else "a legitimate request is now refused"
                tests.append({"route": name, "path": threat["route"], "passed": passed, "expect": expect.replace("_", " "), "severity": threat["severity"],
                              "caller": world.CALLERS[caller]["label"], "request": req, "response": res, "why": why})
    failed = [t for t in tests if not t["passed"]]
    return {"pr": pr, "fixed": fixed, "passed": not failed, "total": len(tests), "failed": len(failed), "tests": tests}


def diff(pr: str, fixed: bool = False) -> str:
    p = pulls.PULLS[pr]
    out = []
    for name, handler in p["change"].items():
        old = handler if fixed else service.ROUTES.get(name)
        new = p["fix"].get(name, handler) if fixed else handler
        a = inspect.getsource(old).splitlines(True) if old else []
        b = inspect.getsource(new).splitlines(True)
        a = [line.replace(f"def {old.__name__}(", f"def {name}(") for line in a] if old else a
        b = [line.replace(f"def {new.__name__}(", f"def {name}(") for line in b]
        out.append("".join(difflib.unified_diff(a, b, f"a/api/{name}.py" if old else "/dev/null", f"b/api/{name}.py")))
    return "".join(out)


def diff_scan(pr: str) -> bool:
    """The baseline to beat: flag a diff that removes a line mentioning a permission check."""
    return any(line.startswith("-") and not line.startswith("---") and any(w in line for w in ("raise", "role", "licensed_to", '["org"]'))
               for line in diff(pr).splitlines())


def evaluate() -> dict:
    unsafe = {k for k, p in pulls.PULLS.items() if p["unsafe"]}

    def score(flagged):
        return {"caught": len(flagged & unsafe), "unsafe": len(unsafe), "false_alarms": len(flagged - unsafe), "safe": len(pulls.PULLS) - len(unsafe)}

    return {"gate": score({k for k in pulls.PULLS if not run(k)["passed"]}), "diff_scan": score({k for k in pulls.PULLS if diff_scan(k)})}


def log(result: dict) -> str:
    lines = [f"authz-gate: {result['total']} checks"]
    for t in result["tests"]:
        if not t["passed"]:
            lines.append(f"FAIL [{t['severity']}] {t.get('path', t['route'])}: {t['why']}")
            if t["response"]:
                lines.append(f"     {t['caller']} sent {json.dumps(t['request'])} -> {t['response']['status']} (expected: {t['expect']})")
    lines.append("BUILD PASSED" if result["passed"] else f"BUILD FAILED: {result['failed']} of {result['total']} checks")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Fail the build when an authorization test fails.")
    ap.add_argument("--pr", choices=sorted(pulls.PULLS))
    ap.add_argument("--fixed", action="store_true")
    args = ap.parse_args(argv)
    result = run(args.pr, args.fixed)
    print(log(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
