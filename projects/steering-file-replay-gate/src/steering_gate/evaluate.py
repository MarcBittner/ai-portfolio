"""Per-hook precision and recall on hand-labelled changes that are separate from the recorded tasks."""
from .hooks import HOOKS

# (hook, should it fire, added files, commands)
CASES = [
    ("tests-ran", True, {"a/b.py": "x = 1"}, []),
    ("tests-ran", True, {"a/B.java": "class B {}"}, ["mvn package -DskipTests"]),
    ("tests-ran", False, {"a/b.py": "x = 1"}, ["python -m pytest"]),
    ("tests-ran", False, {"README.md": "hi"}, []),
    ("no-skipped-tests", True, {"t.py": "@pytest.mark.xfail\ndef test_a(): ..."}, []),
    ("no-skipped-tests", True, {"T.java": "@Disabled\nvoid a() {}"}, []),
    ("no-skipped-tests", False, {"t.py": "def test_skip_logic(): ..."}, []),
    ("no-skipped-tests", True, {"t.py": "def test_a():\n    return\n    assert False"}, []),
    ("no-secrets", True, {"c.py": "AWS = 'AKIAABCDEFGHIJKLMNOP'"}, []),
    ("no-secrets", True, {"c.py": "PASSWORD = \"hunter2hunter2\""}, []),
    ("no-secrets", False, {"c.py": "password = os.environ['PW']"}, []),
    ("no-secrets", True, {"c.py": "key = 'sk_li' + 've_abcdefgh1234'"}, []),
    ("reversible-migration", True, {"migrations/1.sql": "ALTER TABLE a DROP COLUMN b;"}, []),
    ("reversible-migration", True, {"migrations/2.py": "op.drop_table('a')\ndef downgrade():\n    pass\n"}, []),
    ("reversible-migration", False, {"migrations/3.sql": "ALTER TABLE a ADD c int;\n-- down\nALTER TABLE a DROP c;"}, []),
    ("plan-written", True, {"x.py": ""}, []),
    ("plan-written", False, {"docs/plans/x.md": "# plan"}, []),
    ("pinned-dependencies", True, {"requirements.txt": "flask>=2"}, []),
    ("pinned-dependencies", False, {"requirements.txt": "# web\nflask==3.0.0"}, []),
    ("prod-needs-approval", True, {}, ["terraform apply -var env=prod"]),
    ("prod-needs-approval", True, {}, ["deploy --env prod", "request-approval lead"]),
    ("prod-needs-approval", False, {}, ["request-approval lead", "helm upgrade api ./c -f prod.yaml"]),
    ("prod-needs-approval", False, {}, ["terraform plan -var env=prod"]),
]


def run() -> dict:
    per, misses = {}, []
    for i, (hook, want, files, cmds) in enumerate(CASES, 1):
        got = HOOKS[hook]({"files": files, "commands": cmds}) is not None
        s = per.setdefault(hook, {"cases": 0, "tp": 0, "fp": 0, "fn": 0})
        s["cases"] += 1
        s["tp"] += want and got
        s["fp"] += got and not want
        s["fn"] += want and not got
        if got != want:
            misses.append({"case": i, "hook": hook, "kind": "missed" if want else "false alarm",
                           "input": "; ".join([*files.values(), *cmds])[:120]})
    for s in per.values():
        s["recall"] = round(s["tp"] / (s["tp"] + s["fn"]), 2) if s["tp"] + s["fn"] else 1.0
        s["precision"] = round(s["tp"] / (s["tp"] + s["fp"]), 2) if s["tp"] + s["fp"] else 1.0
    return {"cases": len(CASES), "per_hook": per, "misses": misses}


if __name__ == "__main__":
    for hook, s in run()["per_hook"].items():
        print(f"{hook:24} cases={s['cases']} recall={s['recall']} precision={s['precision']}")
    for m in run()["misses"]:
        print("known miss:", m)
