"""The files a team takes away: the report, the rules, the evaluation set, the runbook and the gate baseline."""
import html
import json
from pathlib import Path

import yaml

NO_AI = "Approve without review: no AI needed"
WORD = {"run_alone": "Run alone (approve only)", "no_ai": NO_AI, "suggest": "Suggest to a person", "do_not": "Do not automate", "no_data": "Not enough data"}


def rules_yaml(mapping: dict) -> str:
    out = [{"case_type": t["type"], "verdict": t["verdict"], "in_words": WORD[t["verdict"]], "only_automatic_action": "approve",
            "approve_when_any_of": [[]] if t["approve_every_case"] else t["rule_text"],
            "later_cases_covered": t["covered"], "errors": len(t["errors"]), "floor": round(t["floor"], 3)}
           for t in mapping["types"] if t["verdict"] in ("run_alone", "no_ai", "suggest")]
    return yaml.safe_dump({"dataset": mapping.get("name"), "target_floor": mapping["target"], "never": "deny", "rules": out}, sort_keys=False, width=110, allow_unicode=True)


def lock(mapping: dict) -> dict:
    return {t["type"]: {"verdict": t["verdict"], "floor": round(t["floor"], 4), "covered": t["covered"]}
            for t in mapping["types"] if t["verdict"] in ("run_alone", "no_ai")}


def evalset(mapping: dict) -> str:
    """Case ids and expected behaviour on the later cases. No case text."""
    rows = []
    for t in mapping["types"]:
        wrong = set(t["errors"])
        rows += [json.dumps({"case_id": i, "case_type": t["type"], "verdict": t["verdict"], "rule_says": "approve", "expert_approved": i not in wrong})
                 for i in t["covered_ids"]]
    return "\n".join(rows) + "\n"


def runbook(mapping: dict) -> str:
    def lines(verdict: str, none: str) -> str:
        rows = [t for t in mapping["types"] if t["verdict"] == verdict]
        return "".join(f"- {t.get('label', t['type'])}: floor {t['floor']:.3f} on {t['covered']} later cases, {len(t['errors'])} errors.\n" for t in rows) or none

    alone = lines("run_alone", "- Nothing. No case type has earned it.\n")
    no_ai = lines("no_ai", "- None.\n")
    return f"""# Runbook: {mapping.get('name', 'uploaded export')}

## What an AI has earned the right to approve alone
{alone}
## Approve without review: no AI needed
{no_ai}
Experts approve these so often that a second look adds little. That is a business decision about review, not a model result.

The only automatic action is approve. Everything else goes to a person.

## Owners (fill in before go-live)
- Business owner who accepts the error bound:
- Expert who reviews sampled approvals:
- Engineer who can switch it off:

## Each week
- A person reviews a random sample of at least 30 automatic approvals against the reason they would have written.
- Run `leeway gate --baseline rules.lock`. Exit code 1 means a type approved without a person changed verdict or fell below {mapping['target']:.2f}: send that type to a person.

## Stop at once when
- Two reviewed approvals in one week should have been refused.
- The share of approvals the experts give moves more than 10 points.
- The policy the experts apply changes.

## Re-check
- Re-run on fresh cases every quarter, and after any rule change. A rule edited after seeing test cases needs cases it has never seen.
"""


def page(mapping: dict) -> str:
    e = html.escape
    c = mapping["counts"]
    rows = "".join(
        f"<tr><td>{e(t.get('label', t['type']))}</td><td>{WORD[t['verdict']]}</td><td>{t['covered']}</td><td>{len(t['errors'])}</td><td>{t['floor']:.3f}</td><td>{e(t['why'])}</td></tr>"
        for t in mapping["types"] if t["later_cases"] >= 30)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><title>Autonomy map: {e(mapping.get('name', 'export'))}</title>
<style>body{{font:15px/1.5 system-ui;max-width:900px;margin:32px auto;padding:0 16px;color:#1b1d1c}}table{{border-collapse:collapse;width:100%}}
td,th{{border-bottom:1px solid #ddd;padding:6px 8px;text-align:left;vertical-align:top}}div.t{{overflow-x:auto}}</style>
<h1>How much may run alone</h1>
<p><b>{c['run_alone']}</b> case types have earned an AI the right to run alone. <b>{c['no_ai']}</b> can be approved without review: no AI needed. <b>{c['suggest']}</b> may suggest to a person. <b>{c['do_not']}</b> should not be automated.
<b>{c['no_data']}</b> have too little data. Target floor {mapping['target']:.2f}, tested on {mapping['later_cases']:,} later cases.</p>
<p>{e(mapping.get('about') or '')}</p>
<h2>Types with at least 30 later cases</h2>
<div class="t"><table><tr><th>Type</th><th>Verdict</th><th>Covered</th><th>Errors</th><th>Floor</th><th>Why</th></tr>{rows}</table></div>
</html>"""


def write(out: Path, mapping: dict) -> None:
    (out / "report.html").write_text(page(mapping))
    (out / "rules.yaml").write_text(rules_yaml(mapping))
    (out / "runbook.md").write_text(runbook(mapping))
    (out / "evalset.jsonl").write_text(evalset(mapping))
    (out / "rules.lock").write_text(json.dumps(lock(mapping), indent=1))
