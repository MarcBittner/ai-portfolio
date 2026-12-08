from __future__ import annotations

import re

from rollout_kit import llm
from rollout_kit.data import ALLOWLIST, AS_OF, REPOS
from rollout_kit.scan import REASON

SYSTEM = ("You write for an engineering manager. In two plain sentences summarise this dependency-risk "
          "rollout using only the numbers given. No headings, no lists, no links.")


def stats_line(s: dict) -> str:
    return (f"{s['baseline']['alerts']} raw alerts became {s['tuned']['alerts']} that need a person "
            f"({round(s['noise_cut'] * 100)}% fewer); precision {s['tuned']['precision']}, "
            f"recall {s['tuned']['recall']}.")


def intro(s: dict, visitor: str = "") -> dict:
    fb = "Rollout summary: " + stats_line(s)
    allowed = set(re.findall(r"\d+(?:\.\d+)?", stats_line(s) + str(len(REPOS))))

    def check(t: str) -> bool:
        return not re.search(r"https?://|www\.", t) and all(n in allowed for n in re.findall(r"\d+(?:\.\d+)?", t))
    return llm.chat(SYSTEM, stats_line(s) + f" Repos in scope: {len(REPOS)}.", fb, visitor=visitor,
                    max_tokens=60, check=check)


def build(rules: list[dict], rows: list[dict], s: dict, intro_text: str) -> str:
    L = [f"# Dependency-risk rollout playbook (sample estate, as of {AS_OF})", "", intro_text, "",
         "## 1. Scope", ""]
    for n, r in REPOS.items():
        L.append(f"- `{n}` ({r['file']}, {'shipped to customers' if r['distributed'] else 'internal'})")
    L += ["", "## 2. Policy in force", "", "| rule | action | condition |", "|---|---|---|"]
    for r in rules:
        cond = " and ".join(f"{c['field']} {c['op']} {str(c['value']).lower()}" for c in r["when"])
        tag = " (customer rule)" if r.get("custom") else ""
        L.append(f"| `{r['id']}`{tag} | {r['action']} | {cond} |")
    L += ["", "## 3. Alert routing", "",
          "- page: block-class rule on a non-dev package",
          "- ticket: reachable advisory, fresh maintainer, or a customer rule",
          "- digest: hygiene findings and unreachable advisories (weekly)",
          "- suppressed: dev-only dependencies and recorded exceptions", "",
          f"Result on the sample estate: {s['buckets']['page']} page, {s['buckets']['ticket']} ticket, "
          f"{s['buckets']['digest']} digest, {s['buckets']['suppressed']} suppressed.", "",
          "## 4. Open items from the labelled review", ""]
    L.append("- missed by routing: " + (", ".join(s["missed"]) or "none"))
    L.append("- raised but not needed: " + (", ".join(s["false_attention"]) or "none"))
    L += ["", "## 5. Exceptions on record", ""]
    L += [f"- `{e['pkg']}` / {e['rule']} in `{e['repo']}`, approved by {e['by']}: {e['why']}"
          for e in ALLOWLIST]
    L += ["", "## 6. Needs a person now", ""]
    for r in rows:
        if r["bucket"] in ("page", "ticket"):
            L.append(f"- [{r['bucket']}] `{r['repo']}` / `{r['pkg']}`: {REASON.get(r['rule'], 'customer rule')}")
    L += ["", "## 7. Rollout steps", "",
          "1. Run in report-only mode for one week; send the digest to the repo owners.",
          "2. Turn on tickets for the repos with an owner who has agreed; leave pages off.",
          "3. Turn on pages for block-class rules after the first weekly review of false alarms.",
          "4. Connect the signed webhook to the team channel; verify one delivery and one replay.",
          "5. Review customer rules and exceptions monthly; expire exceptions after 90 days."]
    return "\n".join(L) + "\n"
