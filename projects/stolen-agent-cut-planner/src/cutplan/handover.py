"""The files to hand over: one note per owner, the changed files, the old ones, and a record."""
import io
import json
import re
import zipfile

from .load import World

ORDER = """## Order of work

1. Add only what is new in `after/`: roles, accounts, namespaces, and each new name in the trust of an existing role.
   Take nothing away yet.
2. Create each moved job in its new namespace, with the secrets and settings it reads. Pause the old job.
   Then start each once by hand. Have one person use the approval role.
3. Only then cut the old permissions and the old names in the trusts, and delete the old jobs.
4. To go back, apply the files in `before/` and delete the moved jobs.
"""


def files(world: World, got: dict, ask: dict, stamp: str) -> dict[str, str]:
    new = got["_new"]
    out = {"after/iam-roles.json": new.iam_text(), "after/cluster.yaml": new.cluster_text(),
           "before/iam-roles.json": world.iam_text(), "before/cluster.yaml": world.cluster_text()}
    closed = [j["name"] for j in got["jewels"] if j["before"] and not j["after"]]
    still = [j["name"] for j in got["jewels"] if j["after"]]
    head = [f"Assumed stolen: {', '.join(ask['stolen'])}.", f"Closed by the whole plan: {', '.join(closed) or 'nothing'}.",
            f"Still reachable after it: {', '.join(still) or 'nothing on the list'}.",
            f"The log covers {got['log']['days']} days. The plan keeps what was used in the last {ask['window']}."]
    stopped = [f"- {r['workload']} loses {r['action']} on {r['resource']}, last used {r['last']}" for r in got["stopped"]]
    names: set[str] = set()
    for owner in dict.fromkeys(c["owner"] for c in got["changes"]):
        lines = [f"# Access changes for {owner}", "", *head, ""]
        for c in (c for c in got["changes"] if c["owner"] == owner):
            lines += [f"## {c['name']} ({c['days']:g} days)", "",
                      f"Today: {c['text']}", "", c["what"], "", f"Evidence: {c['evidence']}", ""]
            if c["without"]:
                lines += [f"Without this change an attacker still reaches: {', '.join(c['without'])}.", ""]
            if "approve" in c["how"] and " / rule " in c["name"]:
                lines += ["No file is written for the approval part.",
                          "Let your approval tool create a binding that ends by itself.", ""]
            elif "approve" in c["how"]:
                lines += ["The new role trusts a role called `access-approvals`. Put the role of your approval tool there.", ""]
        if stopped:
            lines += ["## This plan stops something", "", *stopped, ""]
        base = name = re.sub(r"[^a-z0-9]+", "-", owner.lower()).strip("-")[:60] or "owner"
        while name in names:
            name = f"{base}-{len(names) + 1}"
        names.add(name)
        out[f"handover/{name}.md"] = "\n".join(lines) + "\n" + ORDER
    keep = {k: v for k, v in got.items() if not k.startswith("_") and k not in ("diffs", "workloads")}
    out["change-record.json"] = json.dumps({"made": stamp, "asked": ask, **keep}, indent=1) + "\n"
    return out


def bundle(parts: dict[str, str]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in parts.items():
            z.writestr(name, text)
    return buf.getvalue()
