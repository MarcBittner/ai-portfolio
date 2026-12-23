"""Prove a set of checks against every candidate, and review another author's task."""

from . import sim
from .tasks import TASKS


def run(task_id: str, grader: str, files: dict) -> dict:
    try:
        results = TASKS[task_id][grader](files)
    except sim.BadFiles as exc:
        results = [unreadable(str(exc))]
    except (TypeError, AttributeError, ValueError, KeyError):
        results = [unreadable("the files do not have the expected shape")]
    return {"passed": all(r["passed"] for r in results), "results": results}


def unreadable(why: str) -> dict:
    return {"check": "Files can be read", "passed": False, "evidence": why}


def prove(task_id: str, grader: str, check_fn=None) -> dict:
    task = TASKS[task_id]
    check_fn = check_fn or task[grader]
    rows = []
    for c in task["candidates"]:
        results = check_fn(c["files"])
        passed = all(r["passed"] for r in results)
        wanted = c["kind"] in ("reference", "also valid")
        why = next((r for r in results if r["passed"] == passed), results[0])
        rows.append(
            {"name": c["name"], "kind": c["kind"], "passed": passed, "wanted": wanted, "right": passed == wanted,
             "because": f"{why['check']}: {why['evidence']}", "results": results}
        )
    return {"rows": rows, "ready": all(r["right"] for r in rows)}


def _surge_must_be_one(files: dict) -> list[dict]:
    results = TASKS["release-drops"]["hardened"](files)
    surge = sim.get(sim.load(files, "deployment.yaml"), "spec", "strategy", "rollingUpdate", "maxSurge")
    results.append({"check": "maxSurge is exactly 1", "passed": surge == 1, "evidence": f"maxSurge is {surge}"})
    return results


SUBMISSIONS = {
    "s1": {
        "task": "noisy-pager",
        "author": "Author 14",
        "prompt": TASKS["noisy-pager"]["prompt"],
        "checks": TASKS["noisy-pager"]["draft"],
        "note": "One check, keeps the task simple.",
        "answer_words": ["for: 4m", "0.02"],
    },
    "s2": {
        "task": "release-drops",
        "author": "Author 22",
        "prompt": TASKS["release-drops"]["prompt"],
        "checks": _surge_must_be_one,
        "note": "Full checks, plus one to make sure they did it properly.",
        "answer_words": ["maxSurge: 1", "preStop"],
    },
    "s3": {
        "task": "oom-loop",
        "author": "Author 31",
        "prompt": TASKS["oom-loop"]["prompt"] + " Hint: set CACHE_MAX_MB to 256 and the limit to 640Mi.",
        "checks": TASKS["oom-loop"]["hardened"],
        "note": "Added a hint so it is not too hard.",
        "answer_words": ["CACHE_MAX_MB to 256", "640Mi"],
    },
    "s4": {
        "task": "oom-loop",
        "author": "Author 08",
        "prompt": TASKS["oom-loop"]["prompt"],
        "checks": TASKS["oom-loop"]["hardened"],
        "note": "Five checks, three shortcuts tried.",
        "answer_words": ["CACHE_MAX_MB to 256", "640Mi"],
    },
}

JUDGEMENT = {
    "realistic": "Realistic, and about a working day for an experienced engineer",
    "fictional": "Every system is invented, nothing copied from a real employer or published source",
}


def checklist(sub_id: str) -> dict:
    sub = SUBMISSIONS[sub_id]
    proof = prove(sub["task"], "hardened", sub["checks"])

    def item(name, kinds):
        bad = [r["name"] for r in proof["rows"] if r["kind"] in kinds and not r["right"]]
        return {"item": name, "passed": not bad, "evidence": "as expected" if not bad else "wrong on: " + ", ".join(bad)}

    again = prove(sub["task"], "hardened", sub["checks"])
    leaked = [w for w in sub["answer_words"] if w.lower() in sub["prompt"].lower()]
    items = [
        item("The untouched system fails", {"untouched"}),
        item("The reference solution passes", {"reference"}),
        item("A different valid solution also passes", {"also valid"}),
        item("Every shortcut fails", {"shortcut"}),
        {"item": "Two runs give the same result", "passed": again == proof,
         "evidence": "identical" if again == proof else "results differ"},
        {"item": "The prompt does not give the answer away", "passed": not leaked,
         "evidence": "no answer text found" if not leaked else "prompt contains " + ", ".join(leaked)},
    ]
    return {"id": sub_id, "task": sub["task"], "title": TASKS[sub["task"]]["title"], "author": sub["author"],
            "note": sub["note"], "prompt": sub["prompt"], "items": items, "rows": proof["rows"]}


def decide(sub_id: str, verdict: str, ticked: list[str], comment: str) -> str | None:
    """Return why the verdict is refused, or None when it stands."""
    if verdict == "send back":
        return None if comment.strip() else "Write the author a comment before sending a task back."
    failed = [i["item"] for i in checklist(sub_id)["items"] if not i["passed"]]
    if failed:
        return "Cannot accept. Failed: " + "; ".join(failed) + "."
    missing = [text for key, text in JUDGEMENT.items() if key not in ticked]
    if missing:
        return "Cannot accept until you have judged: " + "; ".join(missing) + "."
    return None
