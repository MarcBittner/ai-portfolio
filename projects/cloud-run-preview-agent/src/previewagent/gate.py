"""Policy gate over `terraform show -json` output. For a pipeline: `python -m previewagent.gate plan.json` exits 1."""
import json
import sys

MAX_INSTANCES = 3
MAX_TTL_HOURS = 168
PUBLIC = {"allUsers", "allAuthenticatedUsers"}

# A rule with a fix is safe for the agent to apply itself. A rule without one needs a person.
FIXES = {
    "public-invoker": {"public_access": False},
    "no-expiry": {"ttl_hours": 72},
    "too-many-instances": {"max_instances": 2},
}


def findings(plan: dict) -> list[dict]:
    found = []
    for change in plan.get("resource_changes", []):
        after = change["change"].get("after") or {}
        address, kind = change["address"], change["type"]

        def add(rule, message, address=address):
            found.append({"rule": rule, "address": address, "message": message, "agent_can_fix": rule in FIXES})

        if {"delete"} & set(change["change"]["actions"]):
            add("destroys-resource", "A preview plan must only create or update")
        if kind == "google_cloud_run_v2_service_iam_member" and after.get("member") in PUBLIC:
            add("public-invoker", "Anyone on the internet could call this service")
        if kind == "google_cloud_run_v2_service":
            ttl = (after.get("labels") or {}).get("expires_after_hours")
            if not ttl or int(ttl) > MAX_TTL_HOURS:
                add("no-expiry", "The environment has no expiry, so it would run until someone remembers it")
            for template in after.get("template") or []:
                for scaling in template.get("scaling") or []:
                    if (scaling.get("max_instance_count") or 0) > MAX_INSTANCES:
                        add("too-many-instances", f"A preview may scale to {MAX_INSTANCES} instances at most")
        if kind == "google_sql_database_instance" and after.get("clone"):
            add("production-data", "Copies the production claims database, with patient data, into a preview")
    return found


def main(argv: list[str]) -> int:
    with open(argv[0]) as handle:
        found = findings(json.load(handle))
    for f in found:
        print(f"{f['rule']}: {f['address']}: {f['message']}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
