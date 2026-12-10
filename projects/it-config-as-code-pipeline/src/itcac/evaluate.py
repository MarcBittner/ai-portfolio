"""Labelled pull requests and drift cases. `python -m itcac.evaluate` exits 1 on any miss."""
import sys

from itcac import estate, pipeline, review

RB = "Revert this commit."
CASES = [
    ("security keys, some admins lack one", {"okta.admin_factor": "webauthn"}, RB, "stage"),
    ("SMS for admins", {"okta.admin_factor": "sms"}, RB, "block"),
    ("remove emergency exclusion", {"okta.break_glass_excluded": False}, RB, "block"),
    ("8 hour sessions", {"okta.session_hours": 8}, RB, "ready"),
    ("96 hour sessions", {"okta.session_hours": 96}, RB, "block"),
    ("stop chat deprovisioning", {"okta.chat_deprovisioning": False}, RB, "block"),
    ("Mac encryption off", {"jamf.filevault_required": False}, RB, "block"),
    ("newer macOS floor", {"jamf.min_macos": 14}, RB, "stage"),
    ("lower macOS floor", {"jamf.min_macos": 12}, RB, "ready"),
    ("no grace period", {"intune.grace_days": 0}, RB, "stage"),
    ("shorter grace period", {"intune.grace_days": 5}, RB, "ready"),
    ("company-only sharing", {"gworkspace.external_sharing": "company_only"}, RB, "ready"),
    ("public sharing", {"gworkspace.external_sharing": "anyone"}, RB, "block"),
    ("two-step off", {"gworkspace.two_step_enforced": False}, RB, "block"),
    ("no rollback note", {"okta.session_hours": 8}, "", "block"),
    ("typo in setting name", {"okta.sesion_hours": 8}, RB, "block"),
    ("text where a number belongs", {"okta.session_hours": "8"}, RB, "block"),
]


def evaluate() -> dict:
    rows = []
    for name, changes, rollback, want in CASES:
        got = review.run({"title": name, "author": "x", "changes": changes, "rollback": rollback}, dict(estate.GIT))["verdict"]
        rows.append({"case": name, "expected": want, "got": got, "ok": got == want})
    found = {d["setting"] for d in pipeline.Pipeline().drift()}
    drift_ok = found == set(estate.CONSOLE_EDITS)
    by_class = {v: {"n": sum(r["expected"] == v for r in rows), "correct": sum(r["expected"] == v and r["ok"] for r in rows)}
                for v in ("ready", "stage", "block")}
    return {"rows": rows, "by_class": by_class, "drift": {"planted": len(estate.CONSOLE_EDITS), "found": len(found), "ok": drift_ok},
            "pass": drift_ok and all(r["ok"] for r in rows)}


if __name__ == "__main__":
    r = evaluate()
    for verdict, c in r["by_class"].items():
        print(f"{verdict:6} {c['correct']}/{c['n']}")
    print(f"drift  {r['drift']['found']}/{r['drift']['planted']}")
    print("PASS" if r["pass"] else "FAIL")
    sys.exit(0 if r["pass"] else 1)
