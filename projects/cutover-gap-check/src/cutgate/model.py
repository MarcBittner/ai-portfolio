"""Reading a CloudFormation template that may be incomplete or wrongly shaped."""

MAX_RESOURCES = 200


class BadTemplate(ValueError):
    pass


def props(resource):
    value = resource.get("Properties")
    return value if isinstance(value, dict) else {}


def items(value):
    return value if isinstance(value, list) else []


def resources(template):
    found = template.get("Resources") if isinstance(template, dict) else None
    if not isinstance(found, dict) or not found:
        raise BadTemplate("No Resources section: paste a CloudFormation template in JSON.")
    if len(found) > MAX_RESOURCES:
        raise BadTemplate(f"More than {MAX_RESOURCES} resources.")
    for name, resource in found.items():
        if not name.isalnum() or not isinstance(resource, dict) or not isinstance(resource.get("Type"), str):
            raise BadTemplate(f"Resource {name[:60]!r} needs an alphanumeric name and a Type.")
    return found


def of_type(template, kind):
    return [(n, r) for n, r in resources(template).items() if r["Type"] == kind]


def refers_to(value, name):
    """True when value points at the logical id `name` through Ref, GetAtt or Sub."""
    if isinstance(value, dict):
        if value.get("Ref") == name:
            return True
        att = value.get("Fn::GetAtt")
        if (isinstance(att, list) and att[:1] == [name]) or (isinstance(att, str) and att.split(".")[0] == name):
            return True
        return any(refers_to(v, name) for v in value.values())
    if isinstance(value, list):
        return any(refers_to(v, name) for v in value)
    return isinstance(value, str) and ("${" + name + "}" in value or "${" + name + "." in value)
