"""Writes the change: moved blocks, kept inputs, the way back, and the method of procedure."""

from __future__ import annotations

import io
import json
import zipfile


def moved_block(moves: list[dict], reverse: bool = False) -> str:
    if not moves:
        return ""
    pairs = [(m["to"], m["from"]) if reverse else (m["from"], m["to"]) for m in moves]
    body = "\n".join(f"    moved {{\n      from = {_heredoc(a)}\n      to   = {_heredoc(b)}\n    }}" for a, b in pairs)
    return (
        'generate "moved" {\n  path      = "moved.tf"\n  if_exists = "overwrite"\n  contents  = <<-EOF\n'
        f"{body}\n  EOF\n}}\n"
    )


def _heredoc(address: str) -> str:
    return address.replace("${", "$${").replace("%{", "%%{")


def inputs_patch(pins: dict) -> str:
    return "".join(f"{name} = {json.dumps(value)}\n" for name, value in sorted(pins.items()))


def fix_text(unit: dict) -> str:
    parts = [moved_block(unit["moves"])]
    if unit["pins"]:
        parts.append("# Add to inputs. Keeps the live value until it gets a change of its own.\n"
                     + inputs_patch(unit["pins"]))
    return "\n".join(p for p in parts if p)


def _line(c: dict | None) -> str:
    return f"{c['add']} to add, {c['change']} to change, {c['destroy']} to destroy" if c else "not re-planned yet"


def procedure(result: dict) -> str:
    units = result["units"]
    held = [u for u in units.values() if u["status"] != "cleared"]
    out = ["# Method of procedure: shared module release", ""]
    if held:
        out += [f"**NOT CLEARED. {len(held)} of {len(units)} units may not be applied yet.**", ""]
        out += [f"- `{u['path']}`: {' '.join(u['reasons']) or 'no accepted re-plan'}" for u in held] + [""]
    else:
        out += [f"All {len(units)} units are cleared.", ""]
    out += ["## Before", "", "1. Freeze other applies on these units.",
            "2. Note the current state version of each unit (`terragrunt state pull > before.tfstate`).",
            "3. In the pull request with the version bump, append each `moved.hcl` to the `terragrunt.hcl` in its folder,",
            "   and set the values of each `inputs.patch.hcl` in its `inputs`.", ""]
    for number, wave in enumerate(result["waves"], 1):
        out += [f"## Wave {number}", ""]
        for path in wave:
            u = units[path]
            out += [f"### `{path}`", "", f"- First plan: {_line(u['counts'])}",
                    f"- Expected now: **{_line(u['replanCounts'] or (u['counts'] if u['status'] == 'cleared' else None))}**"]
            if u["moves"]:
                out.append(f"- Moves {len(u['moves'])} addresses in state. No API call is made for a move.")
            out += [f"- Picked by a person: `{m['from']}` is `{m['to']}`" for m in u["moves"] if m["how"] == "chosen"]
            out += [f"- Kept at the live value: `{k} = {json.dumps(v)}`" for k, v in u["pins"].items()]
            out += [f"- Deleted on purpose: `{g['address']}`" for g in u["gone"] if g["accepted"]]
            out += [f"- Replaced on purpose: `{f['live']}` ({f['attribute']})" for f in u["forced"] if f["accepted"]]
            out += ["", "```sh", f"cd {path}", "terragrunt plan -out=release.tfplan",
                    "# Stop if the last line is not the expected one above.", "terragrunt apply release.tfplan", "```", ""]
        if number < len(result["waves"]):
            out += ["Do not plan the next wave before this one is applied: it reads these outputs.", ""]
    out += ["## Way back", "",
            "Before a wave is applied: revert the pull request. Nothing has changed.",
            "After a wave is applied: set the module version back, swap the moved block for `moved.rollback.hcl`, plan again,",
            "and apply only when the plan shows no deletion. Go back in the opposite order of the waves.", ""]
    if any(row["accepted"] for u in units.values() for row in [*u["gone"], *u["forced"]]):
        out += ["This does not bring back what is deleted or replaced on purpose. Take a snapshot or a copy first.", ""]
    return "\n".join(out)


def bundle(result: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("METHOD_OF_PROCEDURE.md", procedure(result))
        for u in result["units"].values():
            if u["moves"]:
                z.writestr(f"{u['path']}/moved.hcl", moved_block(u["moves"]))
                z.writestr(f"{u['path']}/moved.rollback.hcl", moved_block(u["moves"], reverse=True))
            if u["pins"]:
                z.writestr(f"{u['path']}/inputs.patch.hcl", inputs_patch(u["pins"]))
    return buffer.getvalue()
