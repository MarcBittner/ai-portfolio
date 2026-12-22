"""Run `terraform plan` for every request the demo can make. `--check` fails if a committed plan is out of date."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from previewagent import catalog

PLANS = ROOT / "src" / "previewagent" / "plans"


def terraform(*args: str) -> str:
    return subprocess.run(["terraform", f"-chdir={ROOT / 'terraform'}", *args],
                          check=True, capture_output=True, text=True).stdout


def plan(number: int, settings: dict, work: Path) -> str:
    variables = work / "vars.tfvars.json"
    variables.write_text(json.dumps(catalog.tfvars(number, settings)))
    out = work / "plan.bin"
    terraform("plan", "-input=false", "-refresh=false", "-state=" + str(work / "none"),
              f"-var-file={variables}", f"-out={out}")
    changes = json.loads(terraform("show", "-json", str(out)))["resource_changes"]
    kept = [{"address": c["address"], "type": c["type"],
             "change": {"actions": c["change"]["actions"], "after": c["change"]["after"]}} for c in changes]
    return json.dumps({"resource_changes": kept}, sort_keys=True, separators=(",", ":")) + "\n"


def main() -> int:
    check = "--check" in sys.argv
    requests = list(catalog.every_request())
    if check:
        requests = [(n, catalog.PULL_REQUESTS[n]["asks"]) for n in catalog.PULL_REQUESTS]
    PLANS.mkdir(exist_ok=True)
    stale = []
    with tempfile.TemporaryDirectory() as work:
        for number, settings in requests:
            path = PLANS / (catalog.plan_key(number, settings) + ".json")
            text = plan(number, settings, Path(work))
            if not check:
                path.write_text(text)
            elif not path.exists() or path.read_text() != text:
                stale.append(path.name)
            print(path.name, flush=True)
    if stale:
        print("out of date: " + ", ".join(stale))
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
