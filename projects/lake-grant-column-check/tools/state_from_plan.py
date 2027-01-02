"""Writes a Terraform state from a first plan of today's files, so that later plans see them as already there."""

import json

ACCOUNT = "111122223333"
EMPTY = {"string": None, "bool": False, "number": 0}


def filled(value, unknown, block):
    """Gives every field AWS would fill in a made-up or empty value."""
    for key, part in (unknown or {}).items():
        if key in block.get("block_types", {}):
            inner = block["block_types"][key]["block"]
            if part is True:
                value[key] = []
            elif isinstance(part, list):
                for item, mark in zip(value.get(key) or [], part):
                    if isinstance(mark, dict):
                        filled(item, mark, inner)
        elif part is True:
            kind = block["attributes"][key].get("type")
            if key == "catalog_id":
                value[key] = ACCOUNT
            elif kind == "string":
                value[key] = f"made-up-{key}"
            elif isinstance(kind, str):
                value[key] = EMPTY[kind]
            else:
                value[key] = {} if kind[0] == "map" else []
    return value


def main():
    with open("today.json") as f:
        plan = json.load(f)
    with open("schema.json") as f:
        schemas = json.load(f)["provider_schemas"]["registry.terraform.io/hashicorp/aws"]["resource_schemas"]
    resources = []
    for change in plan["resource_changes"]:
        schema = schemas[change["type"]]
        attributes = filled(change["change"]["after"], change["change"]["after_unknown"], schema["block"])
        resources.append({
            "mode": "managed", "type": change["type"], "name": change["name"],
            "provider": 'provider["registry.terraform.io/hashicorp/aws"]',
            "instances": [{"schema_version": schema.get("version", 0), "attributes": attributes,
                           "sensitive_attributes": []}],
        })
    with open("state.json", "w") as f:
        json.dump({"version": 4, "terraform_version": plan["terraform_version"], "serial": 1,
                   "lineage": "00000000-0000-0000-0000-000000000001", "outputs": {}, "resources": resources}, f)


if __name__ == "__main__":
    main()
