import copy
import re

from .tenant import DOCS, EVERYONE, PEOPLE, SITE_ROOT, SITES

SENSITIVE_LABELS = ("Confidential", "Highly Confidential")
STOP = {"a", "an", "and", "any", "are", "do", "for", "is", "me", "of", "on", "or", "our", "planned", "show",
        "summarise", "summarize", "the", "to", "what", "when", "who"}


def luhn(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch) * (2 if i % 2 else 1)
        total += n - 9 if n > 9 else n
    return total % 10 == 0


def detect(text: str) -> list[str]:
    """Checksum-validated matches only, so an order number is not reported as a card."""
    found = []
    for match in re.finditer(r"\b\d(?:[ -]?\d){8,18}\b", text):
        digits = re.sub(r"\D", "", match.group())
        if not luhn(digits):
            continue
        if len(digits) == 9:
            found.append("Canadian Social Insurance Number")
        elif 13 <= len(digits) <= 19:
            found.append("Credit card number")
    return found


def sensitive(doc: dict) -> bool:
    return doc["label"] in SENSITIVE_LABELS or bool(detect(doc["text"])) or "salary" in doc["name"].lower()


def url(doc: dict) -> str:
    return f"{SITE_ROOT}/{doc['site']}/Shared Documents/{doc['name']}"


def _findings_for(doc: dict) -> list[dict]:
    out = []

    def add(kind, severity, problem, fix):
        out.append({"id": f"{doc['id']}:{kind}", "doc": doc["id"], "file": doc["name"], "kind": kind,
                    "site": SITES[doc["site"]]["name"], "severity": severity, "problem": problem, "fix": fix})

    secret = sensitive(doc)
    matches = detect(doc["text"])
    if secret and "everyone" in doc["access"]:
        add("everyone", "High", f"Sensitive file is open to '{EVERYONE}', so Copilot can use it for any employee.",
            "Remove the all-staff permission")
    if secret and "anyone-link" in doc["access"]:
        add("link", "High", "Anyone with the link can open it, with no sign-in.", "Delete the anonymous link")
    if secret and any(a.startswith("guest:") and "Guest" not in doc["audience"] for a in doc["access"]):
        add("guest", "High", "An outside guest still has access to a sensitive file.", "Remove the guest")
    if secret and doc["label"] not in SENSITIVE_LABELS:
        reason = f"Contains a {matches[0]}" if matches else "Holds pay data"
        add("label", "Medium", f"{reason} but is labelled {doc['label'] or 'nothing'}.",
            "Apply the Confidential label")
    if doc["record"] and not doc["retention"]:
        add("retention", "Low", "A business record with no retention label.", "Apply a 7 year retention label")
    return out


def findings(docs: list[dict]) -> list[dict]:
    order = {"High": 0, "Medium": 1, "Low": 2}
    return sorted((f for d in docs for f in _findings_for(d)), key=lambda f: (order[f["severity"]], f["id"]))


def apply(fixes: list[str]) -> list[dict]:
    """A fresh copy of the tenant with the chosen fixes made. Unknown ids raise ValueError."""
    docs = copy.deepcopy(DOCS)
    known = {f["id"] for f in findings(docs)}
    unknown = sorted(set(fixes) - known)
    if unknown:
        raise ValueError(f"unknown fix: {unknown[0]}")
    by_id = {d["id"]: d for d in docs}
    for fix in set(fixes):
        key, kind = fix.split(":")
        doc = by_id[key]
        if kind == "everyone":
            doc["access"].remove("everyone")
        elif kind == "link":
            doc["access"].remove("anyone-link")
        elif kind == "guest":
            doc["access"] = [a for a in doc["access"] if not a.startswith("guest:")]
        elif kind == "label":
            doc["label"] = "Confidential"
        elif kind == "retention":
            doc["retention"] = "Business records: keep 7 years"
    return docs


def why(doc: dict, person: str) -> str | None:
    """The permission that lets this person open the file, or None."""
    groups = PEOPLE[person]["groups"]
    for entry in doc["access"]:
        if entry.startswith("group:") and entry[6:] in groups:
            return f"Member of the {entry[6:]} group"
        if entry == f"guest:{person}":
            return "Shared with them directly as a guest"
    if "everyone" in doc["access"] and "Guest" not in groups:
        return f"Shared with '{EVERYONE}'"
    return None


def words(text: str) -> set[str]:
    return {w.rstrip("s") for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP}


def ask(person: str, question: str, fixes: list[str]) -> dict:
    if person not in PEOPLE:
        raise ValueError(f"unknown person: {person}")
    wanted = words(question)
    hits = []
    for doc in apply(fixes):
        score = len(wanted & words(f"{doc['name']} {doc['text']}"))
        access = why(doc, person)
        if not score or access is None:
            continue
        outside = not set(PEOPLE[person]["groups"]) & set(doc["audience"])
        hits.append({"file": doc["name"], "site": SITES[doc["site"]]["name"], "label": doc["label"],
                     "why": access, "snippet": doc["text"], "score": score,
                     "verdict": "exposed" if outside and sensitive(doc) else "expected"})
    hits.sort(key=lambda h: (h["verdict"] != "exposed", -h["score"], h["file"]))
    return {"hits": hits[:5], "exposed": sum(h["verdict"] == "exposed" for h in hits)}


def audit(fixes: list[str]) -> dict:
    docs = apply(fixes)
    open_findings = findings(docs)
    high = sum(f["severity"] == "High" for f in open_findings)
    exposed = {
        key: sum(1 for d in docs
                 if sensitive(d) and why(d, key) and not set(p["groups"]) & set(d["audience"]))
        for key, p in PEOPLE.items()
    }
    return {"findings": open_findings, "high": high, "open": len(open_findings), "exposed": exposed,
            "ready": high == 0}


def _quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def script(fixes: list[str]) -> str:
    """PnP PowerShell for the chosen fixes. Written for review; this app never connects to a tenant."""
    apply(fixes)
    docs = {d["id"]: d for d in DOCS}
    lines = ["# PnP PowerShell, generated for review. Test on one site first.",
             "# Fill in the two ids below from your own tenant.",
             "$tenantId = '<tenant-id>'", "$confidentialLabelId = '<confidential-label-guid>'", ""]
    sites = {}
    for fix in sorted(set(fixes)):
        key, kind = fix.split(":")
        sites.setdefault(docs[key]["site"], []).append((docs[key], kind))
    for site, changes in sorted(sites.items()):
        lines.append(f"Connect-PnPOnline -Url {_quote(f'{SITE_ROOT}/{site}')} -Interactive")
        for doc, kind in changes:
            path = f"/sites/{site}/Shared Documents/{doc['name']}"
            item = f"(Get-PnPFile -Url {_quote(path)} -AsListItem).Id"
            if kind == "everyone":
                lines.append(f"Set-PnPListItemPermission -List 'Documents' -Identity {item} "
                             '-User "c:0-.f|rolemanager|spo-grid-all-users/$tenantId" -RemoveRole \'Read\'')
            elif kind == "link":
                lines.append(f"Remove-PnPFileSharingLink -FileUrl {_quote(path)} -Force")
            elif kind == "guest":
                for entry in doc["access"]:
                    if entry.startswith("guest:"):
                        guest = PEOPLE[entry[6:]]["name"].lower().replace(" ", ".") + "@example.com"
                        lines.append(f"Set-PnPListItemPermission -List 'Documents' -Identity {item} "
                                     f"-User {_quote(guest)} -RemoveRole 'Read'")
            elif kind == "label":
                lines.append(f"Add-PnPFileSensitivityLabel -Identity {_quote(path)} "
                             "-SensitivityLabelId $confidentialLabelId -AssignmentMethod Standard")
            elif kind == "retention":
                lines.append(f"Set-PnPListItem -List 'Documents' -Identity {item} -Label 'Business records 7 years'")
        if any(k in ("link", "guest") for _, k in changes) and SITES[site]["external"] == "ExternalUserAndGuestSharing":
            lines.append("# Needs SharePoint admin: stop new anonymous links on this site.")
            lines.append(f"Set-PnPTenantSite -Identity {_quote(f'{SITE_ROOT}/{site}')} "
                         "-SharingCapability ExternalUserSharingOnly")
        lines.append("")
    return "\n".join(lines)
