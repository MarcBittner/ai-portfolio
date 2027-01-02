"""Makes the small variations that the hand-written cases describe. It knows nothing about the answers."""

import json

from .files import load

SUB = "/subscriptions/11111111-2222-3333-4444-555555555555"
SIGNIN = f"{SUB}/resourceGroups/rg-signin-prod"
HUBRG = f"{SUB}/resourceGroups/rg-hub-prod"
SPOKE = f"{SIGNIN}/providers/Microsoft.Network/virtualNetworks/vnet-signin-prod"
HUB = f"{HUBRG}/providers/Microsoft.Network/virtualNetworks/vnet-hub-prod"
_GUIDS = "4633458b-17de-408a-b874-0445c86b69e6, 12338af0-0e69-4776-bea7-57ae8d297424"


def _condition(guids):
    parts = []
    for verb, source in (("write", "@Request"), ("delete", "@Resource")):
        parts.append(
            f"((!(ActionMatches{{'Microsoft.Authorization/roleAssignments/{verb}'}})) OR ({source}"
            f"[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {{{guids}}}))"
        )
    return " AND ".join(parts)


# Longest names first, so that $HUB does not eat $HUBRG.
_PLACES = [
    ("$SPOKE_UPPER", SPOKE.upper()),
    ("$COND_OWNER", _condition(_GUIDS + ", a4417e6f-fecd-4de8-b567-7b0420556985, 8e3af657-a8ff-443c-a75c-2fe8c4bcb635")),
    ("$COND2", _condition(_GUIDS)),
    ("$SIGNIN", SIGNIN),
    ("$HUBRG", HUBRG),
    ("$SPOKE", SPOKE),
    ("$HUB", HUB),
    ("$SUB", SUB),
]


def _expand(value):
    text = json.dumps(value)
    for name, real in _PLACES:
        text = text.replace(name, json.dumps(real)[1:-1])
    return json.loads(text)


def _set(target, path, value):
    *head, last = path.split(".")
    for part in head:
        target = target[int(part)] if isinstance(target, list) else target.setdefault(part, {})
    target[int(last) if isinstance(target, list) else last] = value


def _change(bundle, address):
    return next(r for r in bundle["tf"]["resource_changes"] if r["address"] == address)


def _predicted(bundle, selector):
    found = [
        r
        for r in bundle["bicep"]["predictedResources"]
        if r["name"].endswith(selector) or r.get("properties", {}).get("roleDefinitionId", "").endswith(selector)
    ]
    if not found:
        raise KeyError(selector)
    return found


def apply(bundle, edit):
    kind, *args = _expand(edit)
    if kind == "tf":
        for path, value in args[1].items():
            _set(_change(bundle, args[0])["change"]["after"], path, value)
    elif kind == "tf-unknown":
        change = _change(bundle, args[0])["change"]
        change["after"].pop(args[1], None)
        change["after_unknown"][args[1]] = True
    elif kind == "tf-delete":
        _change(bundle, args[0])["change"].update(actions=["delete"], after=None, after_unknown={})
    elif kind == "tf-add":
        bundle["tf"]["resource_changes"].append(
            {
                "address": f"{args[0]}.{args[1]}",
                "type": args[0],
                "name": args[1],
                "change": {"actions": ["create"], "after": args[2], "after_unknown": {}},
            }
        )
    elif kind == "bicep":
        for resource in _predicted(bundle, args[0]):
            for path, value in args[1].items():
                _set(resource, path, value)
    elif kind == "bicep-drop":
        gone = _predicted(bundle, args[0])
        bundle["bicep"]["predictedResources"] = [r for r in bundle["bicep"]["predictedResources"] if r not in gone]
    elif kind == "bicep-add":
        bundle["bicep"]["predictedResources"].append(args[0])
    elif kind == "svc":
        next(s for s in bundle["services"]["services"] if s["key"] == args[0]).update(args[1])
    elif kind == "yml":
        assert args[0] in bundle["yml"], args[0]
        bundle["yml"] = bundle["yml"].replace(args[0], args[1])
    elif kind == "live":
        resource = next(r for r in bundle["live"]["value"] if r["name"] == args[0])
        for path, value in args[1].items():
            _set(resource, path, value)
    elif kind == "break":
        empty = {"plan_format_version": "1.2", "resource_changes": []} if args[0] == "tf" else {"predicted": 1}
        bundle[args[0]] = empty if args[1] == "empty" or args[0] == "bicep" else None
    else:
        raise ValueError(kind)


def variant(case):
    bundle = load(case["base"])
    for edit in case["edits"]:
        apply(bundle, edit)
    return bundle
