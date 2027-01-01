"""Rights and secrets, read from the plans and the manifests."""

import json
import re

import yaml

BASIC_ROLES = {"roles/owner", "roles/editor", "roles/viewer"}
# "every object in one named bucket" stays allowed; a name that is itself a star does not.
BROAD_RESOURCE = re.compile(r"^\*$|:\*|:::\*")
SECRET_KEYS = {"password", "password_wo", "master_password", "secret_string", "secret_binary", "secret_data",
               "private_key", "client_secret"}
SECRET_NAME = re.compile(r"PASSWORD|SECRET|TOKEN|PRIVATE_KEY|API_KEY")


def _as_list(value):
    return value if isinstance(value, list) else [value]


def rights(cloud: str, resources: list) -> list:
    """The service's own access rights: what it may do, and on what."""
    found = []
    for resource in resources:
        if not resource["name"].startswith("access"):
            continue
        values = resource["values"]
        if cloud == "aws" and resource["type"] == "aws_iam_role_policy":
            for statement in json.loads(values["policy"])["Statement"]:
                for target in _as_list(statement["Resource"]):
                    found.append({"may": _as_list(statement["Action"]), "on": target})
        elif cloud == "gcp" and resource["type"].endswith("_iam_member"):
            target = next(
                (values[k] for k in ("bucket", "secret_id", "topic", "subscription", "service_account_id")
                 if values.get(k)),
                f"project {values.get('project')}",
            )
            found.append({"may": [values["role"]], "on": target})
    return found


def wildcards(cloud: str, resources: list) -> list:
    refused = []
    for right in rights(cloud, resources):
        if cloud == "aws":
            broad = any("*" in action for action in right["may"]) or BROAD_RESOURCE.search(right["on"])
        else:
            broad = any(role in BASIC_ROLES or "*" in role for role in right["may"])
        if broad:
            refused.append({"cloud": cloud, **right})
    return refused


def secret_values(resources: list) -> list:
    found = []

    def walk(address, value):
        if isinstance(value, dict):
            for key, inner in value.items():
                if key in SECRET_KEYS and isinstance(inner, str) and inner:
                    found.append(f"{address}: {key}")
                walk(address, inner)
        elif isinstance(value, list):
            for inner in value:
                walk(address, inner)

    for resource in resources:
        walk(resource["address"], resource["values"])
    return found


def secrets_in_manifest(text: str) -> list:
    found = []

    def walk(value):
        if isinstance(value, dict):
            name = value.get("name")
            if isinstance(name, str) and SECRET_NAME.search(name) and value.get("value"):
                found.append(name)
            for inner in value.values():
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    for document in yaml.safe_load_all(text):
        if not document:
            continue
        if document.get("kind") == "Secret" and (document.get("data") or document.get("stringData")):
            found.append("Secret with a value")
        walk(document)
    return found
