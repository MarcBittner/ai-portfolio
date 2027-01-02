"""One press: judge the change and say it in words, each finding with its line and its fix."""

import difflib

from . import lines
from .facts import ROLE_BY_ID, UNKNOWN, read, same
from .files import CHANGES
from .rules import door, judge

FINE, CUT = "fine", "cut"
VAULT_BLOCK = r'^resource "azurerm_key_vault" "signin"'


def _vault_line(change, attribute, missing_note):
    found = lines.find(change, "sign-in/vault.tf", VAULT_BLOCK, rf"^\s*{attribute}\b")
    if found["missing"]:
        found["note"] = missing_note
    return found


def _public_evidence(change, live):
    if live:
        return [lines.find(change, "live/answers.json", r'"publicNetworkAccess"', note="As Azure answers today.")]
    found = [
        _vault_line(
            change,
            "public_network_access_enabled",
            "No line in this block says public_network_access_enabled. The provider's default is true: open.",
        )
    ]
    variable = lines.find(change, "sign-in/variables.tf", r'^variable "vault_public_access"', r"^\s*default")
    if variable and "var.vault_public_access" in found[0]["text"]:
        found.append(variable)
    return found


def _diff(file, removed=(), added=()):
    return {"file": file, "diff": [f"-{line}" for line in removed] + [f"+{line}" for line in added]}


def _door_row(change, vault, live):
    written = vault.public_written
    if live:
        reason = "Somebody opened it by hand. Anyone on the internet now reaches the vault's login."
        fix = {"file": "the live vault, after the code is released again", "diff": ['-"publicNetworkAccess": "Enabled"',
               '+"publicNetworkAccess": "Disabled"']}
    else:
        reason = (
            "The change says nothing about public access, and Azure then leaves the vault open to the whole internet."
            if not written
            else "The vault takes connections from any address on the internet."
        )
        removed = [] if not written else ["  public_network_access_enabled = true"]
        fix = _diff("sign-in/vault.tf", removed, ["  public_network_access_enabled = false"])
        fix["diff"].insert(0, ' resource "azurerm_key_vault" "signin" {')
        fix["caution"] = "Close it only after every own service has its private way. Check again after the edit."
    return {
        "state": "way",
        "title": "The vault's public door is open",
        "reason": reason,
        "evidence": _public_evidence(change, live),
        "fix": fix,
    }


def _assignment_evidence(change, assignment):
    kind, name = assignment.source
    if kind == "tf":
        found = lines.find(
            change, "sign-in/roles.tf", rf'^resource "azurerm_role_assignment" "{name}"', r"role_definition_name"
        )
    else:
        found = lines.find(change, "platform/pipeline-rights.bicep", name)
    return [found] if found else []


def _who(facts, principal):
    for service in facts.services.values():
        if same(service["principal"], principal):
            return service["name"].lower()
    return "an identity that is none of the five services"


def _rights_fix(change):
    """From this change's pipeline rights to those of the corrected change, in both files."""
    out = []
    for file in ("platform/pipeline-rights.bicep", "platform/main.bicep"):
        here, there = lines.whole(change, file), lines.whole("closed-properly", file)
        if file.endswith("main.bicep"):
            here = [line for line in here if line.strip().startswith("scope: ")]
            there = [line for line in there if line.strip() == "scope: resourceGroup('rg-signin-prod')"]
        delta = difflib.unified_diff(here, there, n=100, lineterm="")
        changed = [line for line in list(delta)[2:] if not line.startswith("@@")]
        if changed:
            out += [f"@@ {file}", *changed]
    return {"file": "platform/pipeline-rights.bicep", "diff": out}


def _role_row(change, facts, assignment, unsure):
    who = _who(facts, assignment.principal)
    if unsure:
        return {
            "state": "unknown",
            "title": f"What the {who} may hand out cannot be told",
            "reason": "The files do not settle what this permission allows or where it applies.",
            "evidence": _assignment_evidence(change, assignment),
            "fix": {"file": "", "diff": [], "caution": "Write the role, its scope and its condition out in full."},
        }
    evidence = _assignment_evidence(change, assignment)
    if assignment.source[0] == "bicep":
        fix = _rights_fix(change)
    else:
        fix = {"file": "sign-in/roles.tf", "diff": [], "caution": "Take the role out, or limit it with a condition."}
    wide = "on the whole subscription" if str(assignment.scope).count("/") == 2 else "at or above the vault"
    return {
        "state": "way",
        "title": f"The {who} can give anyone access to the keys",
        "reason": "Whoever steals its login can let a stranger use the keys that sign customer logins.",
        "detail": f"It is {assignment.role} {wide}" + (", with a condition." if assignment.condition else ", with no limit."),
        "evidence": evidence,
        "fix": fix,
    }


def _strangers(change, facts, verdict, live):
    rows, unsure = [], []
    if facts.broken:
        return rows, [
            {"state": "unknown", "title": "Nothing can be told", "reason": facts.broken, "evidence": [], "fix": None}
        ]
    if verdict["door"] == "yes":
        rows.append(_door_row(change, facts.vault, live))
    elif verdict["door"] == UNKNOWN:
        unsure.append(
            {
                "state": "unknown",
                "title": "Whether the public door is open",
                "reason": "The plan only learns this setting during the release.",
                "evidence": _public_evidence(change, False),
                "fix": {"file": "sign-in/vault.tf", "diff": [], "caution": "Write the value out in the file."},
            }
        )
    rows += [_role_row(change, facts, a, False) for a in verdict["ways"]]
    unsure += [_role_row(change, facts, a, True) for a in verdict["unsure"]]
    return rows, unsure


def _place_evidence(change, facts, key):
    service = facts.services[key]
    if "resource" in service:
        return lines.find(
            change, "sign-in/web.tf", r'^resource "azurerm_linux_web_app"', r"virtual_network_subnet_id"
        )
    if "pipeline" in service:
        return lines.find(change, "azure-pipelines.yml", r"^pool:", r"vmImage|name:")
    if change == "live" and service.get("azure_id"):
        found = lines.find(change, "live/answers.json", rf'"name": "{service["azure_id"].rsplit("/", 1)[-1]}"')
        inner = lines.find(change, "live/answers.json", r'"virtualNetworkSubnetId"')
        if found and inner:
            inner["note"] = "As Azure answers today: it is in no network of ours."
            return inner
    return lines.find(change, "services.json", rf'"key": "{key}"', r'"subnet_id"')


def _link_evidence(change, subnet):
    wanted = "signInNetworkId" if "vnet-signin" in (subnet or "") else r"hub\.id"
    found = lines.find(change, "platform/main.bicep", r"^resource \w*Link ", None)
    for start in (r"^resource signInLink ", r"^resource hubLink "):
        block = lines.find(change, "platform/main.bicep", start, rf"id: {wanted}")
        if block and not block["missing"]:
            block["note"] = "This line links the network to the private DNS zone."
            return block
    if found:
        found["note"] = "The links in this file do not include this service's network."
    return found


def _way_words(code, service):
    hosted = "pipeline" in service and not service["subnet"]
    return {
        "private": "Reaches the vault over the private way",
        "public": "Comes in through the public door",
        "no_link": "Its network looks the vault up at the public address, and the public door is closed",
        "outside": "It runs on Microsoft's own machines, which have no private way in"
        if hosted
        else "It runs in no network of ours, so it has no private way in",
        "firewall": "The vault's firewall does not let it through, and it has no private way",
        "unreachable": "Its network finds the private address but has no route to it",
        "no_record": "The private name has no address for it to find",
        "place": "The files do not say where it runs",
        "public_unknown": "The plan does not settle whether the public door is open",
        "endpoint": "The plan does not settle where the private endpoint is or whether it is approved",
    }[code]


NEEDS = {
    "sign": "sign with the key",
    "read_secret": "read its secret",
    "create_certificate": "renew certificates",
}


def _way_fix(code, service):
    if code == "no_link":
        added = lines.block("closed-properly", "platform/main.bicep", r"^resource signInLink ")
        return _diff("platform/main.bicep", added=added)
    if code == "outside" and "pipeline" in service:
        fix = _diff("azure-pipelines.yml", ["  vmImage: ubuntu-latest"], ["  name: pool-signin-release"])
        fix["caution"] = "The platform team has to add this agent pool in platform/main.bicep first."
        return fix
    if code == "outside":
        return {"file": "", "diff": [], "caution": "Move it into a network that has the private way, then close."}
    if code == "unreachable":
        return {"file": "", "diff": [], "caution": "Peer the two networks in both directions."}
    return {"file": "sign-in/vault.tf", "diff": [], "caution": "Give the vault a private endpoint with a zone group."}


def _service_row(change, facts, key, found):
    service, (way, code, _) = found["service"], found["way"]
    reasons, evidence, fixes = [], [], []
    place = _place_evidence(change, facts, key)
    if way != "yes":
        reasons.append(_way_words(code, service) + ".")
        evidence.append(place)
        if code in ("no_link", "unreachable"):
            evidence.append(_link_evidence(change, service["subnet"]))
        if code in ("no_link", "outside", "firewall"):
            evidence += _public_evidence(change, False)
        if way == "no":
            fixes.append(_way_fix(code, service))
    for need, (state, assignment) in found["permissions"].items():
        if state == "yes":
            continue
        if need == "assign_roles":
            if state == "no":
                reasons.append(
                    "It may no longer give services their access, which this change does, so the release stops halfway."
                )
                fixes.append(_rights_fix(change))
                rights = lines.find(change, "platform/pipeline-rights.bicep", r"roleDefinitionId")
                if rights:
                    guid = rights["text"].rsplit("'", 2)[-2]
                    rights["note"] = f"This is {ROLE_BY_ID.get(guid, 'another role')}. It cannot assign these roles."
                    evidence.append(rights)
            else:
                reasons.append("Whether it may give services their access cannot be told.")
        else:
            verb = NEEDS[need]
            if state == "no":
                reasons.append(f"It is not allowed to {verb}.")
                fixes.append({"file": "sign-in/roles.tf", "diff": [], "caution": f"Give it a role that can {verb}."})
            else:
                reasons.append(f"Whether it may {verb} cannot be told from these files.")
            if assignment:
                evidence += _assignment_evidence(change, assignment)
            else:
                evidence.append(lines.find(change, "sign-in/roles.tf", r'^resource "azurerm_role_assignment"'))
    state = found["state"]
    if state == FINE:
        reasons = [_way_words(code, service) + " and is allowed to do its job."]
        evidence.append(place)
        if code == "private":
            evidence.append(
                lines.find(change, "sign-in/vault.tf", r'"azurerm_private_endpoint"', r"private_dns_zone_ids")
            )
            evidence.append(_link_evidence(change, service["subnet"]))
        else:
            evidence += _public_evidence(change, False)
        for _, assignment in found["permissions"].values():
            if assignment is not None and hasattr(assignment, "source"):
                evidence += _assignment_evidence(change, assignment)
    return {
        "key": key,
        "name": service["name"],
        "does": service["does"],
        "state": state,
        "reason": " ".join(reasons),
        "evidence": [e for i, e in enumerate(evidence) if e and e not in evidence[:i]],
        "fix": fixes[0] if fixes else None,
        "more_fixes": fixes[1:],
    }


def _services(change, facts, verdict, register):
    if facts.broken:
        return [
            {
                "key": s["key"],
                "name": s["name"],
                "does": s["does"],
                "state": "unknown",
                "reason": facts.broken,
                "evidence": [],
                "fix": None,
                "more_fixes": [],
            }
            for s in register["services"]
        ]
    return [_service_row(change, facts, key, found) for key, found in verdict["services"].items()]


def _order(change, facts):
    """How to release a change that is fine, each step with its file and the way back."""
    public = _vault_line(change, "public_network_access_enabled", "")
    if "var.vault_public_access" not in public["text"]:
        return []

    def step(title, file, opening, inside, back):
        found = lines.find(change, file, opening, inside)
        return {"title": title, "file": file, "line": found["line"] if found else 1, "back": back}

    names = ", ".join(s["name"].lower() for s in facts.services.values())
    yml = "azure-pipelines.yml"
    return [
        step(
            "The platform team releases the DNS link, the release agents and the pipeline's roles.",
            "platform/main.bicep",
            r"^resource signInLink ",
            None,
            "Delete the link and the agents. The public door is still open, so nothing depends on them.",
        ),
        step(
            "Create the private endpoint and its DNS record. The door stays as it is.",
            "sign-in/vault.tf",
            r'"azurerm_private_endpoint"',
            None,
            "Remove the endpoint and release again.",
        ),
        step(
            "Create the roles for the services.",
            "sign-in/roles.tf",
            r'"azurerm_role_assignment"',
            None,
            "Revert the commit and release again.",
        ),
        step("Wait up to 10 minutes: new roles take that long to work.", yml, r"Delay@1", None, "Nothing to undo."),
        step(f"Test each of the five: {names}.", yml, r"stage: Test", None, "Stop here. The door is still open."),
        step("A second person approves.", yml, r"environment: ", None, "Reject. Nothing further is released."),
        {
            "title": "Only now, as a release of its own, close the public door.",
            "file": "sign-in/vault.tf",
            "line": public["line"],
            "back": "Release again with vault_public_access=true.",
        },
    ]


def _differences(code, live, register):
    """Settings the code writes, or the register names, that the live answer holds otherwise."""
    out = []
    for setting, attribute in (
        ("publicNetworkAccess", "public"),
        ("networkAcls.defaultAction", "default_action"),
        ("networkAcls.bypass", "bypass"),
        ("networkAcls.ipRules", "ip_rules"),
        ("enableRbacAuthorization", "rbac"),
        ("sku.name", "sku"),
    ):
        written, found = getattr(code.vault, attribute), getattr(live.vault, attribute)
        if written != found:
            out.append({"what": "The vault", "setting": setting, "code": _say(written), "live": _say(found)})
    for service in register["services"]:
        if not service.get("azure_id"):
            continue
        written = code.services[service["key"]]["subnet"]
        found = live.services[service["key"]]["subnet"]
        if (written or "").lower() != (found or "").lower():
            out.append(
                {
                    "what": service["name"],
                    "setting": "virtualNetworkSubnetId",
                    "code": _say(written),
                    "live": _say(found),
                }
            )
    return out


def _say(value):
    if value is None or value == "" or value == ():
        return "none"
    if value is True or value is False:
        return "yes" if value else "no"
    if isinstance(value, tuple):
        return ", ".join(value)
    return str(value).rsplit("/", 1)[-1]


def _count(n, one, many):
    return f"{n} {one if n == 1 else many}"


def _headline(strangers, unsure, services, broken):
    if broken:
        return "Do not release. The files cannot be read, so nothing counts as fine."
    cut = sum(s["state"] == CUT for s in services)
    unknown = len(unsure) + sum(s["state"] == UNKNOWN for s in services)
    if not strangers and not cut and not unknown:
        return f"Can be released. No way in for strangers, 0 of {len(services)} own services cut off."
    text = (
        f"Do not release. {_count(len(strangers), 'way', 'ways')} in for strangers, "
        f"{cut} of {len(services)} own services cut off."
    )
    return text + (f" {unknown} cannot be told." if unknown else "")


def check(bundle):
    """A varied bundle quotes the committed files of the change it was made from."""
    is_live = bundle["live"] is not None
    change = bundle["change"]
    register = bundle["services"]
    vault_id = register["vault"]
    code = read(bundle)
    result = {"change": change, "label": CHANGES[change][0], "differences": [], "order": []}
    if is_live and not code.broken:
        today = read(bundle, live_vault=True, live_places=True)
        after = read(bundle, live_places=True)
        now, then = judge(today, vault_id), judge(after, vault_id)
        strangers, unsure = _strangers(change, today, now, door(today.vault) == "yes" and door(code.vault) != "yes")
        services = _services(change, after, then, register)
        differences = _differences(code, today, register)
        result["differences"] = differences
        cut = sum(s["state"] == CUT for s in services)
        if differences:
            shut = strangers and not judge(after, vault_id)["ways"] and door(after.vault) == "no"
            if strangers:
                middle = "shuts strangers out" if shut else "does not shut every stranger out"
            else:
                middle = "finds no stranger to shut out"
            tail = f"cuts off {_count(cut, 'service', 'services')}" if cut else "cuts nothing off"
            result["headline"] = (
                f"Opened by hand since the last release. Putting the code back {middle} and {tail}."
                if strangers
                else f"Changed by hand since the last release. Putting the code back {tail}."
            )
        else:
            result["headline"] = "Nothing was changed by hand. " + _headline(strangers, unsure, services, "")
        broken = ""
    else:
        verdict = judge(code, vault_id)
        strangers, unsure = _strangers(change, code, verdict, False)
        services = _services(change, code, verdict, register)
        broken = code.broken
        result["headline"] = _headline(strangers, unsure, services, broken)
    fine = not strangers and not unsure and all(s["state"] == FINE for s in services)
    result["verdict"] = "release" if fine and not result["differences"] else "no"
    result.update(strangers=strangers, strangers_unknown=unsure, services=services)
    if result["verdict"] == "release" and not is_live:
        result["order"] = _order(change, code)
    return result

