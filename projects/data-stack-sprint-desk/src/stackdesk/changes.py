"""Turns the plan into the text an engineer applies: dbt config, connector settings, warehouse SQL and the way back."""
import json
from itertools import count

import yaml

from .inputs import Facts
from .plan import FASTEST_SUSPEND, every_text


class Refused(ValueError):
    pass


def refuse_if_broken(plan: dict) -> None:
    if plan["broken"]:
        raise Refused(f"This plan breaks {', '.join(b['name'] for b in plan['broken'])}. "
                      "Put that back first, or agree with the owner and answer the question on screen.")


def literal(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def plain(text: str) -> str:
    """Names come from the reader's own files; a line break in one must not start a new statement."""
    return " ".join(text.split())


def off(things: list) -> dict:
    tree: dict = {}
    for t in things:
        at = tree
        for part in t.fqn:
            at = at.setdefault(part, {})
        at["+enabled"] = False
    return tree


def numbered(lines: list[str]) -> list[str]:
    n = count(1)
    return [f"## {next(n)}. {x[3:]}" if x.startswith("## ") else x for x in lines]


def change_set(facts: Facts, plan: dict) -> dict:
    refuse_if_broken(plan)
    chosen = [i for i in plan["items"] if i["chosen"]]
    if not chosen:
        raise Refused("Nothing is in the sprint, so there is nothing to change.")
    stopped = [facts.nodes[n] for i in chosen if i["kind"] == "stop" for n in i["nodes"]]
    models, raw = [n for n in stopped if not n.raw], [n for n in stopped if n.raw]
    out = [f"# Change set for the sprint of {plan['today']}", "# Review it. Nothing here has been run.", ""]

    # dbt refuses to parse an exposure that still points at a disabled model.
    gone = {n.id for n in models}
    unused = [e for e in facts.exposures.values() if gone & set(e.parents)]
    kinds = {k: [n for n in models if n.id.startswith(k[:-1] + ".")] for k in ("models", "snapshots", "seeds")}
    config = {k: off(v) for k, v in {**kinds, "exposures": unused}.items() if v}
    block = yaml.safe_dump(config, sort_keys=False) if config else ""
    if block:
        out += ["## Merge into dbt_project.yml", block]
    if raw:
        out += ["## Deselect these tables in the connector",
                *(f"- {n.connector or 'source'}: {n.relation}" for n in raw), ""]
    slows = [i for i in chosen if i["kind"] == "slow-load"]
    if slows:
        out += ["## Set the sync frequency", *(f"- {i['id'].split(':', 1)[1]}: every {every_text(i['to_hours'])} "
                                                  f"(was every {every_text(i['from_hours'])})" for i in slows), ""]
    for i in (i for i in chosen if i["kind"] == "slow-build"):
        names = " ".join(facts.nodes[n].name for n in i["nodes"])
        out += [f"## Move these models to a job that runs every {every_text(i['to_hours'])}",
                f"dbt build --select {names}", "# and leave them out of the job they are in now:",
                f"dbt build --exclude {names}", ""]
    settings = [i for i in chosen if i["kind"] == "setting"]
    if settings:
        out += ["## Warehouse settings", *(f"ALTER WAREHOUSE {json.dumps(plain(i['warehouse']))} SET AUTO_SUSPEND = "
                                             f"{FASTEST_SUSPEND};" for i in settings), ""]
    fixes = [i for i in chosen if i["kind"] == "fix"]
    if fixes:
        out += ["## Fix", *(f"- {i['id'].split(':', 1)[1]}: {plain(i['error']) or 'no error text in the history'}"
                               for i in fixes), ""]
    if stopped:
        # A connector export does not name the database, and an exact match on such a name would never find a reader.
        full = [n.relation for n in stopped if n.relation.count(".") >= 2]
        short = [n.relation for n in stopped if n.relation.count(".") < 2]
        tests = ([f"object_name IN ({', '.join(literal(plain(r)) for r in full)})"] if full else []) + [
            f"ENDSWITH(object_name, {literal('.' + plain(r))})" for r in short]
        out += ["## Keep the tables for 30 days and look for a late reader before dropping them",
                "SELECT user_name, o.value:\"objectName\"::string AS object_name, max(query_start_time) AS last_read",
                "FROM snowflake.account_usage.access_history, LATERAL FLATTEN(base_objects_accessed) o",
                "WHERE query_start_time > dateadd(day, -30, current_timestamp())",
                "  AND (" + "\n    OR ".join(tests) + ")", "GROUP BY 1, 2;", "",
                "## Way back", "Remove the +enabled lines and run:",
                *([f"dbt build --select {' '.join(n.name for n in models)}"] if models else []),
                *([f"Reselect {len(raw)} tables in the connector. They need a full resync."] if raw else []), ""]
    return {"dbt_project": block, "text": "\n".join(numbered(out))}
