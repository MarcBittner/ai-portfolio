"""The change plan: what to do in which order, how to check it and how to go back."""

from .finder import SOURCES, Finding, span
from .judge import Case, Item, Verdict

BLIND = [
    ("Programs and scripts with the old name or address inside", "Get-SmbSession | Select ClientComputerName, ClientUserName"),
    ("Anything that still talks to the server on the last day",
     "Get-NetTCPConnection -State Established | Group RemoteAddress | Sort Count -Descending"),
    ("Scheduled tasks on other machines, run there",
     "Get-ScheduledTask | Where { \"$($_.Actions.Execute) $($_.Actions.Arguments)\" -match 'OLDSERVER' }"),
    ("Certificates for secure directory lookup", "Get-ChildItem Cert:\\LocalMachine\\My"),
]


def _flat(text: str) -> str:
    """One line of Markdown that a value from a file cannot turn into a heading, a link or HTML."""
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return "".join("\\" + c if c in "\\`*_[]<>#|" else c for c in text)


def _code(text: str) -> list[str]:
    lines = [x for x in text.splitlines()]
    # Four spaces make a code block that no text in a file can close.
    return ["", *["    " + x for x in lines], ""]


def _step(n: int, item: Item, case: Case) -> list[str]:
    f = item.finding
    head = f"{n}. **{_flat(f.place)}** ({SOURCES[f.source]})"
    done = f"done on {item.changed:%a %-d %b}" if item.changed else f"by {item.change_by:%a %-d %b} for the planned day"
    out = [f"### {head}", "", f"Without it: {_flat(f.breaks)}", "", f"Change: {done}."]
    if f.new:
        out += ["", f"From `{f.value.replace('`', ' ')}` to `{f.new.replace('`', ' ')}`."]
    if f.wait_why:
        out += ["", f"Then wait {span(f.wait)}: {_flat(f.wait_why)}."]
    out.append("")
    for title, text in (("Do", f.change), ("Check", f.check), ("Go back", f.undo)):
        if text:
            out += [f"{title}:", *_code(text)]
    return out


def write(case: Case, v: Verdict) -> str:
    def pick(test) -> list[Item]:
        return sorted((i for i in v.items if i.state != "kept" and not i.finding.follows and test(i.finding)),
                      key=lambda i: -i.finding.wait)

    def needed(f: Finding) -> bool:
        return f.level != "cleanup"

    answer = {"yes": "yes", "no": "no", "unsure": "not known, because files are missing"}[v.answer]
    out = [
        f"# Switch off {case.old.name}", "",
        f"Old server: {case.old.fqdn}, {case.old.ip}. New server: {case.new.fqdn}, "
        + (f"takes over {case.old.ip}." if case.takes_address else f"{case.new.ip}."), "",
        (f"Planned for {case.off:%A %-d %B %Y}, 18:00. Safe on that day: {answer}. "
        f"First day that holds: {v.earliest:%A %-d %B %Y}."), "",
        "Made from exported files. No command here was run.", "",
    ]
    if v.gaps:
        out += ["Not covered:", "", *[f"- {_flat(g)}" for g in v.gaps], ""]
    parts = [
        ("1. Give each service a new home", lambda f: f.source == "roles" and needed(f)),
        ("2. Change the settings, longest wait first",
         lambda f: f.source in ("dhcp", "zone", "gpo", "firewall") and needed(f) and not f.by_hand),
        ("3. Change devices by hand", lambda f: f.by_hand and needed(f)),
        ("4. Move the operation masters", lambda f: f.source == "fsmo"),
    ]
    n = 1
    for title, test in parts:
        chosen = pick(test)
        if chosen:
            out += [f"## {title}", ""]
            for item in chosen:
                out += _step(n, item, case)
                n += 1
    if case.takes_address:
        out += ["## 5. Swap the address", "",
                (f"Everyone is cut off for as long as this takes. Give {case.old.name} a spare address, then give "
                f"{case.old.ip} to {case.new.name}, then register both in DNS:"),
                *_code("ipconfig /registerdns\nnltest /dsregdns\narp -d *"), "Go back: swap the two addresses again.", ""]
    out += [
        "## Switch-off", "",
        "1. Look for what the files cannot show. Run these on the old server, unless a line says otherwise:", "",
    ]
    for what, command in BLIND:
        out += [f"   {what}:", "", f"       {command.replace('OLDSERVER', case.old.name)}", ""]
    out += [
        "2. Disconnect the network card, but leave the server on. Wait one working day.",
        "3. If something stops, connect the card again. Everything works as before. Find the cause, then start over.",
        "4. If the server is a domain controller, connect it again and demote it: `Uninstall-ADDSDomainController`.",
        "5. Switch it off. Keep it for 30 days before the disk is wiped.", "",
    ]
    left = pick(lambda f: f.level == "cleanup")
    if left:
        out += ["## Clean up afterwards", "", *[f"- {_flat(i.finding.place)}: {_flat(i.finding.value)}" for i in left], ""]
    return "\n".join(out)
