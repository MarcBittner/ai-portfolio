"""Loads the services and their plans and asks Open Policy Agent, once, about all of them."""
import json
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

ROOT = Path(os.environ.get("GOLIVE_ROOT", Path(__file__).resolve().parents[2]))
POLICY = ROOT / "policy"
RULES = {
    1: "No stored file can be read by strangers.",
    2: "Every database can be brought back after a mistake.",
    3: "Only a service's own repository can release it.",
}
CLOUDS = {"aws": "Amazon", "google": "Google"}


def read_plan(path):
    """A plan that cannot be read is passed on as null, which the rules never call fine."""
    try:
        plan = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    return plan if isinstance(plan, dict) else None


@lru_cache(maxsize=1)
def services():
    return json.loads((ROOT / "data" / "services.json").read_text())


@lru_cache(maxsize=1)
def answers():
    return {(a["service"], a["rule"]): a["expected"] for a in json.loads((ROOT / "data" / "answers.json").read_text())}


@lru_cache(maxsize=1)
def exam():
    """Cases somebody else wrote: a plan, a record and the answer they expect."""
    cases = []
    for folder in sorted((ROOT / "data" / "exam").glob("case*")):
        about = json.loads((folder / "case.json").read_text())
        service = about["service"]
        cases.append({
            "id": folder.name, "rule": about["rule"], "cloud": about["cloud"], "expected": about["expected"],
            "why": about["why"], "holds": "the files" if about["rule"] == 1 else "the data",
            "repo": service["repo"], "account": service["account"], "plan": read_plan(folder / "plan.json"),
        })
    return cases


def opa():
    found = shutil.which(os.environ.get("OPA", "opa"))
    if not found:
        raise RuntimeError("The opa program was not found. Set OPA to its path.")
    return found


def judge(rule, cases):
    """cases: service records, each with its plan under "plan". Returns {id: result} from one opa run."""
    done = subprocess.run(
        [opa(), "eval", "--format", "json", "--data", str(POLICY), "--ignore", "*_test.rego", "--stdin-input",
         "data.golive.results"],
        input=json.dumps({"rule": rule, "services": cases}), capture_output=True, text=True, timeout=30, check=False,
    )
    if done.returncode:
        raise RuntimeError(f"opa eval failed: {done.stderr or done.stdout}"[:500])
    return json.loads(done.stdout)["result"][0]["expressions"][0]["value"]


def with_plan(service, folder="."):
    return {**service, "plan": read_plan(ROOT / "services" / service["id"] / folder / "plan.json")}
