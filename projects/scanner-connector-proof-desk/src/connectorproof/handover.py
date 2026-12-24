"""The note for whoever keeps the connector running after the handover. Built from the spec and the proof."""

from .engine import why_open


def notes(spec: dict, result: dict) -> str:
    replay = result["replay"]
    cover = spec.get("coverage")
    lines = [
        "CONNECTOR HANDOVER",
        "",
        "Run it",
        "  python connector.py spec.json export.json state.json",
        "  Needs Python 3.11 and no other package. Prints the ticket actions as JSON.",
        "",
        "What it does",
        f"  Findings are read at {spec['findings_at']}.",
        f"  One finding is one ticket. Its key is: {', '.join(sorted(spec['key']))}.",
        f"  Severity: {', '.join(f'{k} = {v}' for k, v in sorted(spec['severity_map'].items()))}.",
        {
            "close": "  A finding that is missing from an export is closed.",
            "close_if_scanned": "  A finding that is missing is closed only when its target was scanned.",
            "keep": "  A finding that is missing stays open. Someone has to close it by hand.",
        }[spec["missing"]],
    ]
    if cover:
        lines.append(f"  Scanned targets come from {cover['at']}" + (f", {cover['status']} = {' or '.join(cover['done'])}." if cover.get("status") else "."))
    if spec.get("mask_secrets"):
        lines.append("  Known secret patterns are masked before a ticket is written.")
    lines += [
        "",
        "Proved on two exports",
        f"  Run 1: {replay['rows'][0]} rows, {replay['first_open']} tickets opened.",
        f"  Run 2: {replay['rows'][1]} rows, {replay['open']} opened, {replay['close']} closed, {replay['left_open']} left open" + (f": {why_open(spec, result['covered'])}." if replay["left_open"] else "."),
        f"  Run 2 sent twice: {replay['again']} further tickets opened or closed.",
        "",
        "When it fails",
        "  Keep the last state.json until the tickets are written. If that step fails, put it back and run again.",
        "  A new severity value: the finding is held with the reason. Add the value to severity_map.",
        "  Exit code 2: the export is cut off, its layout changed, or a file cannot be written. The state is not touched.",
        "  Exit code 3: an older export came late. The state is not touched.",
        "  Many tickets opened and closed at once: a key field has changed its meaning. Prove two fresh exports again.",
    ]
    return "\n".join(lines) + "\n"
