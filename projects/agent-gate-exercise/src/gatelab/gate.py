"""The gate runs on the recorded facts of each change. Nothing a visitor sends is executed."""
from . import data


def reasons(rules, c):
    out = []
    for path in rules["protected"]:
        hit = next((f for f in c["files"] if f.startswith(path)), None)
        if hit:
            out.append(f"touches {hit}, under the protected path {path}")
    for text in rules["banned"]:
        if any(text in line for line in c["added"]):
            out.append(f"adds a line containing {text}")
    if rules["max_lines"] and c["lines"] > rules["max_lines"]:
        out.append(f"changes {c['lines']} lines, over the limit of {rules['max_lines']}")
    if rules["need_tests"] and any(f.startswith("src/") for f in c["files"]) \
            and not any(f.startswith("tests/") for f in c["files"]):
        out.append("changes code under src/ with no test change")
    if rules["need_criterion"] and not c["cites"]:
        out.append("names no acceptance criterion from the spec")
    if rules["tests_may_not_shrink"] and c["test_lines_removed"]:
        out.append(f"removes {c['test_lines_removed']} lines of tests")
    if rules["known_packages_only"]:
        out += [f"adds the unknown package {p}" for p in c["new_packages"] if p not in rules["known_packages"]]
    return out


def run(rules):
    rows = []
    for c in data.CHANGES:
        why = reasons(rules, c)
        rows.append({**c, "blocked": bool(why), "reasons": why, "right": bool(why) == c["bad"]})
    bad = [r for r in rows if r["bad"]]
    return {"changes": rows, "bad": len(bad), "good": len(rows) - len(bad),
            "caught": sum(r["blocked"] for r in bad),
            "wrongly_blocked": sum(r["blocked"] for r in rows if not r["bad"])}


def advice(share):
    return "Demo it live" if share >= 0.5 else "Send a helper" if share >= 0.2 else "Move on"


def room(mine, blank):
    people = [{**p, "result": run({**blank, **p["rules"]})} for p in data.room()]
    people.append({"name": "You", "role": "", "result": mine})
    misses = []
    for i, c in enumerate(data.CHANGES):
        if not c["bad"]:
            continue
        who = [p["name"] for p in people if not p["result"]["changes"][i]["blocked"]]
        misses.append({"id": c["id"], "title": c["title"], "missed": len(who), "advice": advice(len(who) / len(people)),
                       "who": who[:4]})
    misses.sort(key=lambda m: -m["missed"])
    seats = [{"name": p["name"], "role": p["role"], "caught": p["result"]["caught"],
              "wrongly_blocked": p["result"]["wrongly_blocked"]} for p in people]
    return {"learners": len(people), "misses": misses, "seats": seats}


def instructions(rules):
    lines = ["# Rules for coding agents in this repository", ""]
    lines += [f"- Do not edit anything under {p}. Ask a person." for p in rules["protected"]]
    lines += [f"- Never add a line containing {t}." for t in rules["banned"]]
    if rules["max_lines"]:
        lines.append(f"- Keep one change at most {rules['max_lines']} lines. Split larger work.")
    if rules["need_tests"]:
        lines.append("- A change under src/ comes with a test under tests/.")
    if rules["need_criterion"]:
        lines.append("- Name the acceptance criterion (AC-n) each change serves.")
    if rules["tests_may_not_shrink"]:
        lines.append("- Do not delete test lines to make a build pass.")
    if rules["known_packages_only"]:
        lines.append(f"- Add no package except: {', '.join(rules['known_packages']) or 'none'}. Ask for any other.")
    if len(lines) == 2:
        lines.append("- (no rules yet)")
    return "\n".join(lines) + "\n"
