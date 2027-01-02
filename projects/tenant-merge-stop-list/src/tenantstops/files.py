"""The change as files, written from the list of stops and from nothing else."""

import json
import re

from tenantstops.finder import Index

VERSIONS = {"azurerm": "5.16.0", "azuread": "3.10.0"}


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def _q(value) -> str:
    return json.dumps(value).replace("${", "$${")


def _block(head: str, pairs: list[tuple[str, str]], inner: str = "") -> str:
    width = max(len(k) for k, _ in pairs)
    body = "".join(f"  {k.ljust(width)} = {v}\n" for k, v in pairs)
    return f"{head} {{\n{body}{inner}}}\n"


class Doc:
    def __init__(self, first: str):
        self.text = first
        self.refs: dict[str, list[tuple[int, int]]] = {}
        self.made: set[str] = set()

    def add(self, block: str, stop: str = "", once: str = "") -> None:
        if once:
            if once in self.made:
                start, end = self.where[once]
                if stop:
                    self.refs.setdefault(stop, []).append((start, end))
                return
            self.made.add(once)
        start = self.text.count("\n") + 2
        self.text += "\n" + block
        end = start + block.count("\n") - 1
        if once:
            self.where[once] = (start, end)
        if stop:
            self.refs.setdefault(stop, []).append((start, end))

    @property
    def where(self) -> dict:
        return self.__dict__.setdefault("_where", {})


def terraform(ex: dict, result: dict) -> Doc:
    ix = Index(ex)
    account = ix.accounts[result["account"]]
    main = ix.accounts[ix.main]
    doc = Doc(f"# What {account['name']} needs in Main after it moves on {result['saturday']}.\n"
              "# Made-up ids. Nothing here has been run against Azure.\n")
    doc.add('terraform {\n  required_version = ">= 1.7"\n  required_providers {\n'
            + "".join(f'    {n} = {{\n      source  = "hashicorp/{n}"\n      version = "{v}"\n    }}\n'
                      for n, v in VERSIONS.items())
            + "  }\n}\n")
    doc.add(f'provider "azurerm" {{\n  features {{}}\n  subscription_id = "{account["subscriptionId"]}"\n}}\n')
    doc.add(_block('provider "azuread"', [("tenant_id", _q(main["tenantId"]))]))

    def assign(stop: dict, principal: str, kind: str, name: str) -> None:
        if stop["role"].startswith("pg_"):
            return
        pairs = [("scope", _q(ix.resources[stop["target_id"]]["id"])), ("role_definition_name", _q(stop["role"])),
                 ("principal_id", principal), ("principal_type", _q(kind))]
        definition = next((d for d in ex["roleDefinitions"] if d["roleName"] == stop["role"]), None)
        if definition:
            scope = definition["assignableScopes"][0]
            actions = ", ".join(_q(a) for a in definition["permissions"][0]["actions"])
            doc.add(_block(f'resource "azurerm_role_definition" "{slug(stop["role"])}"',
                           [("name", _q(stop["role"])), ("scope", _q(scope)),
                            ("assignable_scopes", f"[{_q(scope)}]")],
                           f"\n  permissions {{\n    actions = [{actions}]\n  }}\n"),
                    stop["id"], once=f"role:{stop['role']}")
            pairs[1] = ("role_definition_id",
                        f"azurerm_role_definition.{slug(stop['role'])}.role_definition_resource_id")
        label = slug(f"{name} {stop['role']} {stop['opens']}")
        doc.add(_block(f'resource "azurerm_role_assignment" "{label}"', pairs), stop["id"], once=label)

    for stop in result["stops"]:
        if stop["kind"] == "identity":
            source = ix.mi_home[stop["principal_id"]]
            name = slug(source["name"])
            doc.add(_block(f'resource "azurerm_user_assigned_identity" "{name}"',
                           [("name", _q(f"id-{source['name']}")),
                            ("resource_group_name", _q(source["resourceGroup"])),
                            ("location", _q(source["location"]))]), stop["id"], once=f"mi:{name}")
            assign(stop, f"azurerm_user_assigned_identity.{name}.principal_id", "ServicePrincipal", name)
        elif stop["kind"] == "app":
            name = slug(f"{stop['service_app']} {stop['caller_id'][:4]}")
            if stop["caller_account"] == result["account"]:
                doc.add(_block(f'resource "azuread_application_registration" "{name}"',
                               [("display_name", _q(stop["service_app"]))]), stop["id"], once=f"reg:{name}")
                doc.add(_block(f'resource "azuread_service_principal" "{name}"',
                               [("client_id", f"azuread_application_registration.{name}.client_id")]),
                        stop["id"], once=f"sp:{name}")
                doc.add(f'output "{name}_client_id" {{\n  value = azuread_application_registration.{name}.client_id\n'
                        "}\n", stop["id"], once=f"out:{name}")
            else:
                doc.add("# The old registration, let into Main. It must first be set to multitenant at home.\n"
                        + _block(f'resource "azuread_service_principal" "{name}"',
                                 [("client_id", _q(stop["caller_id"])), ("use_existing", "true")]),
                        stop["id"], once=f"sp:{name}")
            assign(stop, f"azuread_service_principal.{name}.object_id", "ServicePrincipal", name)
        elif stop["kind"] == "release":
            name = slug(f"release {stop['opens']}")
            app = ix.apps[stop["caller_id"]]
            doc.add(_block(f'resource "azuread_application_registration" "{name}"',
                           [("display_name", _q(app["displayName"]))]), stop["id"], once=f"reg:{name}")
            for n, cred in enumerate(app["federatedIdentityCredentials"]):
                doc.add(_block(f'resource "azuread_application_federated_identity_credential" "{name}_{n}"',
                               [("application_id", f"azuread_application_registration.{name}.id"),
                                ("display_name", _q(f"github-{n}")),
                                ("audiences", '["api://AzureADTokenExchange"]'),
                                ("issuer", _q(cred["issuer"])), ("subject", _q(cred["subject"]))]),
                        stop["id"], once=f"fed:{name}{n}")
            doc.add(_block(f'resource "azuread_service_principal" "{name}"',
                           [("client_id", f"azuread_application_registration.{name}.client_id")]),
                    stop["id"], once=f"sp:{name}")
            assign(stop, f"azuread_service_principal.{name}.object_id", "ServicePrincipal", name)
        elif stop["kind"] == "people":
            name = slug(stop["service"])
            doc.add("# The group made again in Main. Who is in it follows the staff accounts.\n"
                    + _block(f'resource "azuread_group" "{name}"',
                             [("display_name", _q(stop["service"])), ("security_enabled", "true")]),
                    stop["id"], once=f"group:{name}")
            assign(stop, f"azuread_group.{name}.object_id", "Group", name)
    return doc


def database(ex: dict, result: dict) -> Doc | None:
    stops = [s for s in result["stops"] if s["role"].startswith("pg_")]
    if not stops:
        return None
    doc = Doc("-- Run as the database's Microsoft administrator, after Microsoft sign-in is on again.\n"
              "-- Put each new object id from Main where it says NEW_OBJECT_ID. Not run by any check here.\n")
    for stop in stops:
        who = stop["caller_label"]
        kind = "service"
        doc.add(f"DROP ROLE IF EXISTS \"{who}\";\n"
                f"SELECT pgaadauth_create_principal_with_oid('{who}', 'NEW_OBJECT_ID', '{kind}', false, false);\n"
                f"GRANT {stop['role']} TO \"{who}\";\n", stop["id"], once=f"{who}:{stop['role']}:{stop['opens']}")
    return doc


def playbook(ex: dict, result: dict) -> Doc | None:
    stop = next((s for s in result["stops"] if s["unlisted"]), None)
    if not stop:
        return None
    ix = Index(ex)
    host = slug(stop.get("machine") or stop["service"])
    doc = Doc("# Gives the scheduled job on the unlisted server its new sign-in.\n"
              "# The secret is passed in at run time and is written down nowhere.\n---\n")
    doc.text = doc.text.rstrip("\n") + "\n"
    task = stop["service_app"]
    doc.add(f"""- name: New sign-in for {task}
  hosts: {host}
  gather_facts: false
  vars:
    main_tenant_id: "{ix.accounts[ix.main]['tenantId']}"
    job_name: "{task}"
  tasks:
    - name: Read the scheduled job
      community.windows.win_scheduled_task_stat:
        path: \\
        name: "{{{{ job_name }}}}"
      register: job

    - name: Stop if the job is not there
      ansible.builtin.assert:
        that: job.task_exists
        fail_msg: "No scheduled job of that name. Find the job before changing anything."

    - name: Set the new tenant and program ids
      ansible.windows.win_environment:
        level: machine
        state: present
        variables:
          AZURE_TENANT_ID: "{{{{ main_tenant_id }}}}"
          AZURE_CLIENT_ID: "{{{{ new_client_id }}}}"

    - name: Set the new secret
      ansible.windows.win_environment:
        level: machine
        state: present
        name: AZURE_CLIENT_SECRET
        value: "{{{{ new_client_secret }}}}"
      no_log: true
""", stop["id"])
    return doc


def workflow(result: dict) -> Doc:
    doc = Doc("# Plan on a pull request; apply only after a reviewer of the environment says yes.\n"
              "# The reviewers are set on the environment in GitHub, not in this file.\n")
    doc.add(f"""name: move-{result['account']}
on:
  pull_request:
    paths: [move/**]
  push:
    branches: [main]
    paths: [move/**]
permissions:
  id-token: write
  contents: read
env:
  ARM_USE_OIDC: "true"
  ARM_CLIENT_ID: ${{{{ vars.MOVE_CLIENT_ID }}}}
  ARM_TENANT_ID: ${{{{ vars.MAIN_TENANT_ID }}}}
jobs:
  plan:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
      - run: terraform -chdir=move init -input=false
      - run: terraform -chdir=move plan -input=false
  apply:
    if: github.event_name == 'push'
    runs-on: ubuntu-latest
    environment: saturday-move
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
      - run: terraform -chdir=move init -input=false
      - run: terraform -chdir=move apply -input=false -auto-approve
""")
    return doc


def build(ex: dict, result: dict) -> dict[str, Doc]:
    docs = {"main.tf": terraform(ex, result), "database.sql": database(ex, result),
            "play.yml": playbook(ex, result), "move-to-main.yml": workflow(result)}
    return {name: doc for name, doc in docs.items() if doc}
