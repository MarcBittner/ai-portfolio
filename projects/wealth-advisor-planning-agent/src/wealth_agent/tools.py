"""Tool catalogue: JSON-schema argument validation and the permission check every call passes through."""
from __future__ import annotations

from . import calc, retrieve
from .data import ADVISORS, HOUSEHOLDS


class ToolError(Exception):
    pass


class PermissionDenied(ToolError):
    pass


CATALOGUE = {
    "get_household": {"doc": "Read a household summary", "side_effect": False,
                      "params": {"household": "str"}},
    "list_tax_lots": {"doc": "List tax lots with unrealised gain or loss", "side_effect": False,
                      "params": {"household": "str"}},
    "harvest_analysis": {"doc": "Loss-harvest candidates with wash-sale and tax effect", "side_effect": False,
                         "params": {"household": "str"}},
    "rsu_gap": {"doc": "Next RSU vest and the withholding shortfall", "side_effect": False,
                "params": {"household": "str"}},
    "estate_exposure": {"doc": "Taxable estate against the exemption", "side_effect": False,
                        "params": {"household": "str"}},
    "retrieve_docs": {"doc": "Permission-aware document search", "side_effect": False,
                      "params": {"household": "str", "query": "str"}},
    "recall_notes": {"doc": "Read this household's saved notes", "side_effect": False,
                     "params": {"household": "str"}},
    "check_gift": {"doc": "Gift against the annual exclusion", "side_effect": False,
                   "params": {"household": "str", "donee": "str", "amount": "number"}},
    "propose_gift": {"doc": "Queue a gift for human approval", "side_effect": False,
                     "params": {"household": "str", "donee": "str", "amount": "number"}},
    "execute_gift": {"doc": "Execute an approved gift", "side_effect": True,
                     "params": {"household": "str", "donee": "str", "amount": "number"}},
    "email_client": {"doc": "Send the client the summary", "side_effect": True,
                     "params": {"household": "str", "subject": "str"}},
    "file_statement": {"doc": "Save the statement to the client file", "side_effect": True,
                       "params": {"household": "str", "account": "str"}},
    "log_note": {"doc": "Save a note to household memory", "side_effect": True,
                 "params": {"household": "str", "body": "str"}},
}

_TYPES = {"str": str, "number": (int, float)}


def validate(tool: str, args: dict) -> dict:
    spec = CATALOGUE.get(tool)
    if spec is None:
        raise ToolError(f"unknown tool {tool!r}")
    extra = set(args) - set(spec["params"])
    if extra:
        raise ToolError(f"{tool}: unexpected argument {sorted(extra)[0]}")
    for name, kind in spec["params"].items():
        if name not in args:
            raise ToolError(f"{tool}: missing argument {name}")
        if not isinstance(args[name], _TYPES[kind]) or isinstance(args[name], bool):
            raise ToolError(f"{tool}: {name} must be {kind}")
    return args


def scope_of(principal: str) -> list[str]:
    return ADVISORS.get(principal, [])


def authorize(principal: str, args: dict) -> None:
    hh = args.get("household")
    if hh is not None and hh not in scope_of(principal):
        raise PermissionDenied(f"{principal} has no access to household '{hh}'")


def run_read(tool: str, args: dict, principal: str, skills: list[str], store) -> dict:
    validate(tool, args)
    authorize(principal, args)
    hh = args.get("household")
    if tool == "get_household":
        h = HOUSEHOLDS[hh]
        return {"name": h["name"], "lots": len(h["lots"]), "rsu_grants": len(h["rsu"]),
                "estate_items": len(h["estate"])}
    if tool == "list_tax_lots":
        from .data import PRICES
        return {"lots": [{"id": lot["id"], "symbol": lot["symbol"], "shares": lot["shares"],
                          "term": calc.term(lot["acquired"]),
                          "unrealised": round((PRICES[lot["symbol"]] - lot["basis"]) * lot["shares"], 2)}
                         for lot in HOUSEHOLDS[hh]["lots"]]}
    if tool == "harvest_analysis":
        return calc.harvest(hh, wash_sale="wash_sale" in skills)
    if tool == "rsu_gap":
        return calc.rsu_gap(hh)
    if tool == "estate_exposure":
        return calc.estate(hh)
    if tool == "retrieve_docs":
        return retrieve.search(args["query"], [hh])
    if tool == "recall_notes":
        return {"notes": store.notes([hh])}
    if tool == "check_gift":
        return calc.gift_check(hh, args["donee"], args["amount"], "gift_709" in skills)
    raise ToolError(f"{tool} is not a read tool")
