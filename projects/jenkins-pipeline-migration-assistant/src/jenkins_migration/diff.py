"""Behaviour diff: what the Jenkinsfile does vs what the generated YAML says it does, aspect by aspect."""

import re

from jenkins_migration import appsec, harness
from jenkins_migration.harness import SCAN_GROUP, rewrite

ORDER = ["lost", "manual", "changed", "added", "preserved"]


def _env_refs(env: dict) -> list[str]:
    return [v["credentials"] for v in env.values() if "credentials" in v]


def _canon_when_j(w: dict) -> str:
    parts = [f"branch={b}" for b in w["branch"]] + [f"!branch={b}" for b in w["negated"]]
    if w["expression"] or w["other"] or w["environment"]:
        parts.append("expr")
    return ",".join(sorted(parts))


def jenkins_atoms(j: dict) -> tuple[dict, list[dict]]:
    atoms: dict[tuple, dict] = {}
    manual: list[dict] = []
    counters: dict[tuple, int] = {}

    def put(group: str, kind: str, val: str, **kw) -> None:
        k = (group, kind)
        counters[k] = counters.get(k, 0) + 1
        atoms[(group, kind, counters[k] - 1)] = {"val": val, **kw}

    img = (j["agent"] or {}).get("value", "") if (j["agent"] or {}).get("kind") == "docker" else ""
    penv = _env_refs(j["env"])
    ptimeout = j["options"].get("timeout")

    def steps(group: str, ss: list[dict], senv: list[str], stimeout: int | None, inherited_from: str, cond: str | None = None) -> None:
        last_sh = False
        for s in ss:
            k = s["kind"]
            if k == "sh" or (k == "junit" and not last_sh):
                cmd = s.get("cmd", "true")
                if s.get("dir"):
                    cmd = f'cd {s["dir"]}\n{cmd}'
                put(group, "cmd", cmd, rew=rewrite(cmd))
                own, eff = s.get("timeout"), s.get("timeout") or stimeout
                put(group, "timeout", f"{eff}m" if eff else "", inherited=bool(eff and not own), origin=inherited_from)
                put(group, "retry", str(s["retry"]) if s.get("retry") else "")
                refs = set(senv)
                sec = sorted({*(f'{c["id"]}_{p}' for c in s.get("creds", []) if c["kind"] in ("usernamePassword", "usernameColonPassword") and len(c["vars"]) == 2 for p in ("username", "password")),
                              *(c["id"] for c in s.get("creds", []) if not (c["kind"] in ("usernamePassword", "usernameColonPassword") and len(c["vars"]) == 2)), *refs})
                put(group, "secrets", ",".join(sec))
                put(group, "image", img)
                last_sh = k == "sh"
            if k == "junit":
                put(group, "junit", s["path"])
            elif k == "archive":
                put(group, "archive", s["path"])
            elif k == "manual" or (k == "notify" and cond not in harness.NOTIFY_EVENT):
                mid = s.get("id", "NOTIFY-INLINE")
                put(group, "cmd", "MANUAL")
                manual.append({"id": mid, "where": group, "text": s.get("text", s.get("via", ""))})
            elif k == "input":
                pass
            elif k == "stash":
                put(group, "stash_" + s["op"], s["name"])

    def stage(st: dict, parent_env: list[str], parent_timeout: int | None, origin: str, top: bool = True) -> None:
        senv = parent_env + _env_refs(st["env"])
        tmo = st.get("timeout") or parent_timeout
        org = f"stage {st['name']}" if st.get("timeout") else origin
        name = st["name"]
        if st["when"]:
            put(name, "when", _canon_when_j(st["when"]))
            if st["when"]["expression"] or st["when"]["other"] or st["when"]["environment"]:
                manual.append({"id": "WHEN-EXPRESSION", "where": name, "text": "when { expression ... } needs a condition written by hand"})
        if st["input"]:
            put(name, "approval", f'{st["input"]["message"]} | {st["input"]["submitter"] or "<+input>"}', submitter=bool(st["input"]["submitter"]))
        for s in st["steps"]:
            if s["kind"] == "input":
                put(name, "approval", f'{s["message"]} | {s["submitter"] or "<+input>"}', submitter=bool(s["submitter"]))
        steps(name, st["steps"], senv, tmo, org)
        if st["parallel"]:
            put(name, "parallel", ",".join(sorted(b["name"] for b in st["parallel"])))
            for b in st["parallel"]:
                stage(b, senv, tmo, org, False)
        for cond, ps in st["post"].items():
            if any(x["kind"] != "notify" or cond not in harness.NOTIFY_EVENT for x in ps):
                g = f"post {cond} ({name})"
                put(g, "poststatus", harness.POST_STATUS.get(cond, "All"))
                steps(g, ps, senv, tmo, org, cond)

    for st in j["stages"]:
        stage(st, penv, ptimeout, "pipeline timeout" if ptimeout else "")
    for cond, ps in j["post"].items():
        if any(x["kind"] != "notify" or cond not in harness.NOTIFY_EVENT for x in ps):
            g = f"post {cond}"
            put(g, "poststatus", harness.POST_STATUS.get(cond, "All"))
            steps(g, ps, penv, ptimeout, "pipeline timeout" if ptimeout else "", cond)
    for n in j["libraries"]:
        manual.append({"id": "SHARED-LIB", "where": "pipeline", "text": f"@Library('{n}') shared library"})
    if j["tools"]:
        manual.append({"id": "TOOL-INSTALL", "where": "pipeline", "text": "tools { } auto-install: choose a build image"})
    return atoms, manual


def _names(j: dict) -> list[str]:
    out: list[str] = []

    def go(st: dict) -> None:
        out.append(st["name"])
        for b in st["parallel"]:
            go(b)
    for st in j["stages"]:
        go(st)
    return out


def compare(j: dict, conv: dict) -> dict:
    h = harness.read_back(conv["yaml"], conv["trigger_yaml"])
    ja, manual = jenkins_atoms(j)
    ha = h["atoms"]
    rows: list[dict] = []

    def row(stage: str, aspect: str, jv: str, hv: str, status: str, note: str = "") -> None:
        r = {"stage": stage, "aspect": aspect, "jenkins": jv, "harness": hv, "status": status, "note": note}
        if r not in rows:
            rows.append(r)

    def short(v: str) -> str:
        return v if len(v) < 90 else v[:87] + "..."

    for (g, kind, i), a in ja.items():
        jv = a["val"]
        hv = ha.get((g, kind, i))
        if kind in ("stash_stash", "stash_unstash"):
            continue
        if hv is None:
            row(g, kind, short(jv), "(missing)", "lost", "present in the Jenkinsfile, absent from the YAML")
        elif kind == "cmd":
            if jv == "MANUAL":
                continue
            elif hv == jv and a["rew"] == jv:
                row(g, kind, short(jv), short(hv), "preserved")
            elif hv == a["rew"]:
                row(g, kind, short(jv), short(hv), "changed", "Jenkins build variables rewritten to Harness expressions")
            else:
                row(g, kind, short(jv), short(hv), "lost", "command text differs")
        elif kind == "secrets":
            if jv == hv and jv:
                row(g, kind, jv, hv, "changed", "recreate each as a Harness secret with this identifier")
            elif jv == hv:
                continue
            else:
                row(g, kind, jv, hv, "lost", "secret references differ")
        elif kind == "timeout":
            if jv == hv and jv and a.get("inherited"):
                row(g, kind, f"{jv} ({a['origin']})", hv, "changed", "a limit on the whole stage or pipeline now applies to each step")
            elif jv == hv and jv:
                row(g, kind, jv, hv, "preserved")
            elif jv != hv:
                row(g, kind, jv, hv, "lost", "timeout differs")
        elif kind == "approval":
            ok = hv.split(" | ")[0] == jv.split(" | ")[0]
            if ok and a.get("submitter"):
                row(g, kind, short(jv), short(hv), "changed", "Jenkins user ids must be mapped to a Harness user group")
            elif ok:
                row(g, kind, short(jv), short(hv), "preserved", "approver group is left for you to pick")
            else:
                row(g, kind, short(jv), short(hv), "lost", "approval message differs")
        elif kind == "when":
            if "expr" in jv:
                row(g, kind, jv, hv, "manual", "a Groovy expression cannot be converted")
            elif jv == hv:
                row(g, kind, jv, hv, "preserved")
            else:
                row(g, kind, jv, hv, "lost", "condition differs")
        elif kind == "image":
            if jv or hv:
                row(g, kind, jv, hv, "preserved" if jv == hv else "lost")
        elif jv == hv:
            if jv or kind in ("parallel", "poststatus"):
                row(g, kind, short(jv), short(hv), "preserved")
        else:
            row(g, kind, short(jv), short(hv), "lost", "differs")
    for (g, kind, i), hv in ha.items():
        if (g, kind, i) not in ja and kind in ("scan",):
            row(g, "scan", "-", hv, "added", "security scan added; it was not in the Jenkinsfile")
    jn = _names(j)
    hn = [n for n in h["group_order"] if not n.startswith("post ") and n != SCAN_GROUP]
    row("pipeline", "stage order", " > ".join(jn), " > ".join(hn), "preserved" if jn == hn else "lost")
    for n in j["parameters"]:
        if n["name"]:
            row("pipeline", "parameter", n["name"], n["name"] if n["name"] in h["variables"] else "(missing)", "preserved" if n["name"] in h["variables"] else "lost")
    for t, ht in zip(j["triggers"], h["triggers"] + [None] * len(j["triggers"]), strict=False):
        if t["kind"] == "cron":
            exp = re.sub(r"\bH\b(?:\(\d+-\d+\))?", "0", t["spec"])
            if ht == "cron:" + exp:
                row("pipeline", "trigger", "cron " + t["spec"], ht, "changed" if exp != t["spec"] else "preserved", "H (hash spread) is replaced by a fixed minute" if exp != t["spec"] else "")
            else:
                row("pipeline", "trigger", "cron " + t["spec"], str(ht), "lost")
        elif t["kind"] == "pollSCM":
            row("pipeline", "trigger", "pollSCM " + t["spec"], str(ht), "changed" if ht == "push" else "lost", "polling becomes a push webhook: add the webhook to the repository")
        else:
            row("pipeline", "trigger", t["kind"] + " " + t["spec"], "(none)", "manual", "no automatic equivalent")
            manual.append({"id": "TRIGGER-" + t["kind"].upper(), "where": "pipeline", "text": t["kind"] + " trigger"})
    notes = [(c, s["via"]) for c, ps in j["post"].items() for s in ps if s["kind"] == "notify" and c in harness.NOTIFY_EVENT]
    notes += [(c, s["via"]) for st in j["stages"] for c, ps in st["post"].items() for s in ps if s["kind"] == "notify" and c in harness.NOTIFY_EVENT]
    for c, via in notes:
        want = f"{harness.NOTIFY_EVENT[c]}:{'Slack' if via == 'slackSend' else 'Email'}"
        row("pipeline", "notification", f"post {c}: {via}", want if want in h["notify"] else "(missing)", "changed" if want in h["notify"] else "lost", "set the Slack webhook or user group")
    ag = j["agent"] or {}
    if ag.get("kind") == "label":
        row("pipeline", "agent", "label " + ag["value"], "Harness Cloud runtime", "changed", "label has no meaning in Harness: choose a build infrastructure for it")
    ci = sorted({x for v in h["ci_of"].values() for x in v})
    if len(ci) > 1:
        row("pipeline", "workspace", "one workspace across stages", f"{len(ci)} CI stages (split at approvals)", "changed", "files made before an approval are not in the workspace after it: upload or cache them")
    mark_h = set(h["manual"])
    for m in manual:
        got = m["id"] in mark_h or any(x.startswith(m["id"]) for x in mark_h) or m["id"].startswith("TRIGGER")
        if not got:
            row(m["where"], "manual", m["text"], "(no marker)", "lost", "unconverted item left no marker in the YAML")
        elif m["id"] not in ("WHEN-EXPRESSION",) and not m["id"].startswith("TRIGGER"):
            row(m["where"], "manual", m["text"], "marked MANUAL:" + m["id"], "manual", "")
    counts = {s: sum(r["status"] == s for r in rows) for s in ORDER}
    rows.sort(key=lambda r: ORDER.index(r["status"]))
    findings = appsec.scan(j)
    verdict = f"NOT EQUIVALENT: {counts['lost']} behaviours lost" if counts["lost"] else (
        f"Converted; {len(manual)} items need a person" if manual else "Converted; every behaviour accounted for")
    return {"rows": rows, "counts": counts, "manual": manual, "findings": findings, "verdict": verdict, "equivalent": counts["lost"] == 0}


def run(text: str, name: str = "converted-pipeline", add_scans: bool = True) -> dict:
    from jenkins_migration import jenkins
    j = jenkins.parse(text)
    conv = harness.convert(j, name, add_scans)
    d = compare(j, conv)
    return {"ok": True, "yaml": conv["yaml"], "trigger_yaml": conv["trigger_yaml"], "scans_added": conv["scans_added"], "stages": len(j["stages"]), **d}
