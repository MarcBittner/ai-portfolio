"""Run the 24 usual tests and the six promise tests against damaged copies of the gateway.

    python tools/run_faults.py faults.json [--write]

A damaged version counts as noticed when any test fails, under today's settings or under a change
with its condition, the settings where the whole gateway passes everything. Both sides get the same three.
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROBE = """
import anyio, json
from promisecheck.changes import CHANGES
from promisecheck.check import check
from promisecheck.settings import TODAY

async def main():
    usual, broken = [], []
    for name, settings in [("today", TODAY), ("answers", CHANGES["answers"]["condition"]),
                           ("hand over", CHANGES["hand_over"]["condition"])]:
        result = await check(settings)
        usual += [f"{name}: {t}" for t in result["usual"]["failed"]]
        broken += [f"{name}: promise {p['number']}" for p in result["promises"] if not p["holds"]]
    print(json.dumps({"usual": usual, "check": broken}))

anyio.run(main)
"""


def probe(source):
    done = subprocess.run([sys.executable, "-c", PROBE], env={"PYTHONPATH": str(source)}, capture_output=True,
                          text=True, timeout=120)
    if done.returncode:
        return {"usual": ["did not start"], "check": ["did not start"]}
    return json.loads(done.stdout.splitlines()[-1])


def main():
    faults = json.loads(Path(sys.argv[1]).read_text())
    clean = probe(ROOT / "src")
    assert clean == {"usual": [], "check": []}, clean
    rows = []
    for number, fault in enumerate(faults, 1):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / "src" / "promisecheck", Path(tmp) / "promisecheck")
            path = Path(tmp) / "promisecheck" / fault["file"]
            text = path.read_text()
            assert text.count(fault["old"]) == 1, fault["name"]
            path.write_text(text.replace(fault["old"], fault["new"]))
            found = probe(tmp)
        rows.append({"name": fault["name"], "promise": fault["promise"], "usual": bool(found["usual"]),
                     "check": bool(found["check"]), "why": found})
        print(number, fault["name"], "| usual", bool(found["usual"]), "| check", bool(found["check"]))
    result = {"versions": len(rows), "usual_noticed": sum(r["usual"] for r in rows),
              "check_noticed": sum(r["check"] for r in rows),
              "missed_by_check": [r["name"] for r in rows if not r["check"]]}
    print(json.dumps(result))
    if "--write" in sys.argv:
        out = ROOT / "src" / "promisecheck" / "data" / "faults_result.json"
        out.write_text(json.dumps({**result, "date": "2027-01-02"}, indent=1) + "\n")


if __name__ == "__main__":
    main()
