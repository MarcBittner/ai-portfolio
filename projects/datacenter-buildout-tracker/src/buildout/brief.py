"""Weekly status brief: code writes the numbers, the model writes the summary and next actions,
and its text is rejected if it cites a number or site the code did not compute."""

from __future__ import annotations

import copy
import re

from buildout import llm
from buildout.model import power, site_ready, slack_days
from buildout.planner import State, apply_op, plan

SYSTEM = ("You are a data-centre build-out program lead writing a status note. Use only the "
          "facts given. Name every site that is late. Do not invent numbers or site names.")


def after_plan(st: State) -> State:
    work = copy.deepcopy(st)
    for c in plan(st):
        for op in c.ops:
            apply_op(work, op)
    return work


def site_rows(st: State) -> list[dict]:
    return [{"site": s.id, "city": s.city, "need_by": s.need_by.isoformat(),
             "ready": site_ready(s, st.pos).isoformat(), "slack_days": slack_days(s, st.pos),
             "power_util": power(s, st.racks)["util"], "carriers": s.carriers}
            for s in st.sites]


def facts(st: State) -> dict:
    return {"now": site_rows(st), "after": site_rows(after_plan(st)),
            "findings": len(st.findings()), "changes": len(plan(st))}


def prompt_text(f: dict) -> str:
    now = "; ".join(f"{r['site']} rack-ready {r['ready']} vs needed {r['need_by']} "
                    f"({r['slack_days']} days slack), power {r['power_util']:.0%} of limit"
                    for r in f["now"])
    after = "; ".join(f"{r['site']} {r['slack_days']} days slack, power {r['power_util']:.0%}"
                      for r in f["after"])
    return (f"Build-out status. {now}. {f['findings']} problems found, {f['changes']} changes "
            f"proposed. After all changes: {after}. Write 2 sentences of summary. Then 3 "
            f"one-line next actions starting with '- ': optics order, power, second carrier.")


def offline_text(f: dict) -> str:
    late = [r for r in f["now"] if r["slack_days"] < 0]
    head = (f"{late[0]['site']} is {-late[0]['slack_days']} days late against its need-by "
            f"{late[0]['need_by']}; " if late else "No site is late; ")
    return (head + f"{f['findings']} problems were found and {f['changes']} changes are "
            "proposed, each behind approval.\n"
            "- Re-source the late optics order to the second vendor.\n"
            "- Hold the lowest-priority rack at the site that cannot lose a feed.\n"
            "- Order the second carrier cross-connect now: it has a 30-day lead.")


_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def grounded(text: str, prompt: str, sites: list[str],
             late: tuple[str, ...] = ()) -> tuple[bool, str]:
    body = re.sub(r"(?m)^\s*\d+[.)]\s*", "", text).lower()
    allowed = {x.replace(",", "") for x in _NUM.findall(prompt)}
    for x in _NUM.findall(body):
        n = x.replace(",", "")
        if n not in allowed and n.lstrip("0") not in allowed:
            return False, f"cites {x}, which the tracker did not compute"
    for w in re.findall(r"\b[a-z]{3}\d\b", body):
        if w not in sites:
            return False, f"names unknown site {w}"
    if re.search(r"on schedule|ahead of schedule|no risk", body):
        return False, "claims the build is on schedule, the tracker computed late sites"
    for site in late:
        if site not in body:
            return False, f"does not mention {site}, which the tracker computed as late"
    if len(body) < 60:
        return False, "answer too short"
    return True, "ok"


def draft(st: State, visitor: str = "") -> dict:
    f = facts(st)
    prompt = prompt_text(f)
    prose = offline_text(f)
    source = {"kind": "deterministic", "tier": "offline", "model": "", "label":
              "deterministic template: no model answered" if not llm.configured()
              else "deterministic template: gateway offline tier or unreachable"}
    got = llm.complete(SYSTEM, prompt, visitor, max_tokens=120)
    if got and got.tier == "limit":
        source = {**source, "tier": "limit",
                  "label": "free model quota reached for this visitor (gateway cap): "
                           "template shown"}
    elif got:
        late = tuple(r["site"] for r in f["now"] if r["slack_days"] < 0)
        ok, why = grounded(got.text, prompt, [s.id for s in st.sites], late)
        if ok:
            prose = got.text
            source = {"kind": "llm", "tier": got.tier, "model": got.model,
                      "label": got.label or ("free hosted model" if got.tier != "cache"
                                             else "cached answer")}
        else:
            source = {"kind": "deterministic", "tier": got.tier, "model": got.model, "label":
                      f"model answer rejected by the grounding check ({why}); template shown"}
    return {"sites": f["now"], "after": f["after"], "prose": prose, "source": source,
            "grounding_prompt": prompt}
