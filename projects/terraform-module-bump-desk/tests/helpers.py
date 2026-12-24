"""Small plan files written by hand, in the shape `terraform show -json` prints."""


def change(address, actions, before=None, after=None, unknown=None, **extra):
    module, _, rest = address.rpartition("module.")
    bare = address
    module_address = None
    if module or address.startswith("module."):
        head, _, tail = rest.partition(".")
        module_address, bare = f"{module}module.{head}", tail
    kind, _, name = bare.partition(".")
    name, _, index = name.partition("[")
    out = {
        "address": address, "mode": "managed", "type": kind, "name": name, "provider_name": "aws",
        "change": {"actions": actions, "before": before, "after": after, "after_unknown": unknown or {}},
    }
    if module_address:
        out["module_address"] = module_address
    if index:
        index = index.rstrip("]")
        out["index"] = index.strip('"') if index.startswith('"') else int(index)
    out["change"].update(extra.pop("change", {}))
    return out | extra


def gone(address, **before):
    return change(address, ["delete"], before=before)


def new(address, unknown=(), **after):
    return change(address, ["create"], after=after, unknown=dict.fromkeys(unknown, True))


def plan(*changes, resources=(), variables=None, outputs=None, modules=None):
    return {
        "format_version": "1.2", "terraform_version": "1.9.8", "resource_changes": list(changes),
        "variables": {k: {"value": v} for k, v in (variables or {}).items()},
        "configuration": {"root_module": {
            "resources": [
                {"address": a, "expressions": {k: {"references": v} for k, v in e.items()}} for a, e in resources
            ],
            "outputs": {k: {"expression": {"references": v}} for k, v in (outputs or {}).items()},
            "module_calls": modules or {},
        }},
    }
