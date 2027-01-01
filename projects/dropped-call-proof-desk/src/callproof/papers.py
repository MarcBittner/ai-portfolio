"""The two texts that leave the desk: the record for whoever owns the fault, and the note for the service desk."""


def masked(number: str) -> str:
    digits = "".join(c for c in number if c.isdigit())
    return f"number ending {digits[-4:]}" if len(digits) >= 4 else "number not shown"


def record_text(call: dict, name: str = "") -> dict:
    v = call["verdict"]
    title = {"carrier": "Ticket to the carrier", "connect": "AWS Support case", "unknown": "Evidence still needed",
             "none": "Closing note"}.get(v["owner"], "Incident record")
    if v["status"] == "likely":
        title = "Evidence still needed"
    lines = [title.upper() + (f": {name}" if name else ""), "", v["title"],
             f"Proof: {v['status'] if v['status'] != 'clean' else 'no fault found'}", "",
             f"Call-ID: {call['call_id']}"]
    if call["contact_id"]:
        lines.append(f"Amazon Connect ContactId: {call['contact_id']}")
    lines += [f"Started: {call['started']}", f"Ended: {call['ended']} (UTC, by the clock of the SBC capture)"
              if call["seen"]["sbc"] else f"Ended: {call['ended']} (UTC, by the clock of the outside capture)"]
    if call["duration"] is not None:
        lines.append(f"Lasted {call['duration']:g} s from the answer")
    lines += [f"From: {masked(call['caller'])}", f"To: {masked(call['dialled'])}",
              "Numbers are cut to four digits. Full numbers on request, by a protected channel.", "", "What the files show"]
    lines += [f"- {line}" for line in v["why"]]
    if call["refusals"]:
        lines += ["", "Firewall log", *[f"  {line}" for line in call["refusals"][:3]]]
    lines += ["", "What we ask" if v["owner"] in ("carrier", "connect") else "What to do"]
    if v["owner"] in ("carrier", "connect") and v["status"] == "proven":
        lines += ["- Trace this call in your network at the times above.",
                  "- Tell us the cause on your side and the time of the repair."]
    else:
        lines.append(f"- {v['fix']}")
    if v["need"]:
        lines += ["", "Files that would settle it", *[f"- {line}" for line in v["need"]]]
        if any("outside the firewall" in line for line in v["need"]):
            far = next((r["src"] if r["in"] else r["dst"] for r in call["ladder"] if r["leg"] == "carrier"), "")
            lines += ["", "On the firewall or a mirror port outside it:",
                      f"  tcpdump -i <outside interface> -s 0 -w outside.pcap 'net {_network(far)}'"]
    return {"title": title, "text": "\n".join(lines) + "\n"}


def _network(address: str) -> str:
    """The carrier may answer from a neighbour address, so ask for its whole /24."""
    return address.split(":")[0].rpartition(".")[0] + ".0/24"


def desk_note(call: dict, ticket: str = "") -> str:
    v = call["verdict"]
    head = f"Internal note for ticket {ticket}\n" if ticket else "Internal note\n"
    if v["status"] == "clean":
        return f"{head}We checked this call and found no fault. {v['title']}.\n"
    if v["status"] == "proven":
        body = f"The cause is known: {v['title'][0].lower() + v['title'][1:] if v['title'].startswith(('Our', 'The')) else v['title']}."
        body += " It is not the caller and not the agent."
        body += (" The repair is outside our company, the record for it is attached." if v["owner"] in ("carrier", "connect")
                 else f" What has to change on our side: {v['fix']}")
        return f"{head}{body}\nUntil this ticket is closed, call people back if a call drops.\n"
    return (f"{head}The cause is not proven yet. Please do not tell the caller that the carrier is to blame.\n"
            f"Still needed: {' '.join(v['need'])}\n")


def change_text(review: dict) -> str:
    lines = ["CHANGE REQUEST: phone system", "", f"Decision: {review['headline']}", "", "Changes"]
    lines += [f"- {c['name']}: {c['before']} -> {c['after']}" for c in review["changes"]] or ["- none"]
    lines += ["", "Six recorded tickets, simulated again with these settings"]
    lines += [f"- {t['ticket']} {t['title']}: {t['result_text']}" for t in review["tickets"]]
    lines += ["", f"Checked for {review['peak_calls']} calls at once"]
    lines += [f"- {r['name']}: {'ok' if r['ok'] else 'NOT OK'}. {r['text']}" for r in review["risks"]]
    lines += ["", "Roll back by setting", *([f"- {c['name']}: {c['before']}" for c in review["changes"]] or ["- nothing"])]
    lines += ["", "Test after the change", "- One call on each changed line, both sides speak for a minute.",
              "- One call held for more than 15 minutes.", "- Firewall log: no refused packet from the carrier."]
    return "\n".join(lines) + "\n"
